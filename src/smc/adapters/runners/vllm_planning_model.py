"""Live planning and chat-template token counting, independent of benchmark identities."""

import json
import urllib.error
import urllib.request
from http.client import HTTPMessage
from typing import IO

from smc.application.plan_repository_task import PlanningAnswer, PlanningFailure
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
        self, base_url: str, model: str, timeout_seconds: float, enable_thinking: bool = True
    ) -> None:
        self._base = base_url.rstrip("/")
        self._model = model
        self._timeout = timeout_seconds
        self._thinking = enable_thinking
        self._opener = urllib.request.build_opener(_NoRedirect())

    def _post(self, path: str, value: dict[str, object]) -> dict[str, object]:
        request = urllib.request.Request(
            self._base + path,
            data=json.dumps(value).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with self._opener.open(request, timeout=self._timeout) as response:
                data = response.read(8_388_609)
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise PlanningFailure("server_unavailable") from error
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
