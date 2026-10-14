"""Live planning and chat-template token counting, independent of benchmark identities."""

import json
import time
import urllib.error
import urllib.request
from collections.abc import Mapping
from copy import deepcopy
from http.client import HTTPMessage
from typing import IO, Literal

from smc.application.plan_repository_task import PlanningAnswer, PlanningFailure
from smc.domain.claim_support import ClaimSupportAssessment
from smc.domain.read_only_plan import ReadOnlyPlanProposal


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: HTTPMessage,
        newurl: str,
    ) -> None:
        return None


class VllmPlanningModel:
    def __init__(
        self,
        base_url: str,
        model: str,
        timeout_seconds: float,
        enable_thinking: bool = True,
        retry_attempts: int = 0,
    ) -> None:
        self._base = base_url.rstrip("/")
        self._model = model
        self._timeout = timeout_seconds
        self._thinking = enable_thinking
        if type(retry_attempts) is not int or not 0 <= retry_attempts <= 2:
            raise ValueError("invalid retry limit")
        self._retries = retry_attempts
        self.transport_events: list[dict[str, str | int]] = []
        self._opener = urllib.request.build_opener(_NoRedirect())

    def _post(self, path: str, value: dict[str, object]) -> dict[str, object]:
        request = urllib.request.Request(
            self._base + path,
            data=json.dumps(value).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        deadline = time.monotonic() + self._timeout
        for attempt in range(self._retries + 1):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise PlanningFailure(
                    "server_timeout", transport_events=tuple(self.transport_events)
                )
            try:
                with self._opener.open(request, timeout=remaining) as response:
                    data = response.read(8_388_609)
                self.transport_events.append(
                    {"path": path, "attempt": attempt + 1, "outcome": "ok"}
                )
                break
            except urllib.error.HTTPError as error:
                transient = error.code in {429, 502, 503, 504}
                reason: Literal[
                    "server_busy", "server_rejected", "server_timeout", "server_unavailable"
                ] = "server_busy" if transient else "server_rejected"
                self.transport_events.append(
                    {
                        "path": path,
                        "attempt": attempt + 1,
                        "outcome": reason,
                        "http_status": error.code,
                    }
                )
                error.close()
                if not transient or attempt == self._retries:
                    raise PlanningFailure(
                        reason, transport_events=tuple(self.transport_events)
                    ) from error
            except (urllib.error.URLError, TimeoutError, OSError) as error:
                timed_out = isinstance(error, TimeoutError) or isinstance(
                    getattr(error, "reason", None), TimeoutError
                )
                reason = "server_timeout" if timed_out else "server_unavailable"
                self.transport_events.append(
                    {"path": path, "attempt": attempt + 1, "outcome": reason}
                )
                if attempt == self._retries:
                    raise PlanningFailure(
                        reason, transport_events=tuple(self.transport_events)
                    ) from error
            time.sleep(min(0.2 * (attempt + 1), max(0.0, deadline - time.monotonic())))
        if len(data) > 8_388_608:
            raise ValueError("planning response exceeds size limit")
        result: object = json.loads(data)
        if not isinstance(result, dict):
            raise ValueError("invalid planning server response")
        return result

    def count(self, messages: list[dict[str, str]]) -> tuple[int, int]:
        value = self._post(
            "/tokenize",
            {
                "model": self._model,
                "messages": messages,
                "add_generation_prompt": True,
                "chat_template_kwargs": {"enable_thinking": self._thinking},
            },
        )
        count, maximum = value.get("count"), value.get("max_model_len")
        if type(count) is not int or type(maximum) is not int or count < 0 or maximum <= 0:
            raise ValueError("invalid server token counts")
        return count, maximum

    def answer(self, messages: list[dict[str, str]], maximum_output: int) -> PlanningAnswer:
        return self.structured_answer(
            messages, maximum_output, "grounded_plan_v1", ReadOnlyPlanProposal.model_json_schema()
        )

    def grounded_answer(
        self,
        messages: list[dict[str, str]],
        maximum_output: int,
        sources: Mapping[str, Mapping[int, str]],
    ) -> PlanningAnswer:
        schema = ReadOnlyPlanProposal.model_json_schema()
        choices = [
            {"source_id": source_id, "line": number, "quote": quote}
            for source_id, lines in sources.items()
            for number, text in sorted(lines.items())
            if (quote := text.strip()[:4000].rstrip())
        ]
        if choices:
            schema["$defs"]["PlanCitation"] = {"type": "object", "enum": choices}
        else:
            # A blank excerpt cannot ground a finding; evidence gaps remain expressible.
            schema["properties"]["findings"]["maxItems"] = 0
        definitions = schema.pop("$defs")
        resolved = deepcopy(schema)
        resolved["properties"]["missing_evidence"]["maxItems"] = 0
        unresolved = deepcopy(schema)
        unresolved["properties"]["missing_evidence"]["minItems"] = 1
        unresolved["properties"]["implementation_steps"]["maxItems"] = 0
        schema = {"$defs": definitions, "anyOf": [resolved, unresolved]}
        return self.structured_answer(messages, maximum_output, "grounded_plan_v1", schema)

    def structured_answer(
        self,
        messages: list[dict[str, str]],
        maximum_output: int,
        schema_name: str,
        schema: dict[str, object],
    ) -> PlanningAnswer:
        value = self._post(
            "/v1/chat/completions",
            {
                "model": self._model,
                "messages": messages,
                "temperature": 0,
                "max_tokens": maximum_output,
                "stream": False,
                "chat_template_kwargs": {"enable_thinking": self._thinking},
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {
                        "name": schema_name,
                        "strict": True,
                        "schema": schema,
                    },
                },
            },
        )
        choices, usage = value.get("choices"), value.get("usage")
        if (
            value.get("model") != self._model
            or not isinstance(choices, list)
            or len(choices) != 1
            or not isinstance(usage, dict)
        ):
            raise ValueError("invalid planning completion")
        choice = choices[0]
        if not isinstance(choice, dict) or not isinstance(choice.get("message"), dict):
            raise ValueError("invalid planning message")
        if choice["message"].get("tool_calls") or choice["message"].get("function_call"):
            raise ValueError("planning must not request tool execution")
        text = choice["message"].get("content")
        finish = choice.get("finish_reason")
        prompt, generated = usage.get("prompt_tokens"), usage.get("completion_tokens")
        if text is None and finish == "length":
            text = ""
        if (
            not isinstance(text, str)
            or finish not in ("stop", "length")
            or (not text.strip() and finish != "length")
        ):
            raise ValueError("empty or invalid planning answer")
        if (
            type(prompt) is not int
            or type(generated) is not int
            or prompt < 0
            or not 0 <= generated <= maximum_output
        ):
            raise ValueError("invalid planning usage")
        if (
            type(usage.get("total_tokens")) is not int
            or usage["total_tokens"] != prompt + generated
        ):
            raise ValueError("inconsistent planning token usage")
        return PlanningAnswer(text, finish, prompt, generated)

    def assess_claims(self, messages: list[dict[str, str]], maximum_output: int) -> PlanningAnswer:
        return self.structured_answer(
            messages, maximum_output, "claim_support_v1", ClaimSupportAssessment.model_json_schema()
        )
