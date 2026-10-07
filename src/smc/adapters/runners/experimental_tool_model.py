"""Bounded HTTP transport for the experimental loop, using the existing transport seam."""

import urllib.error
import urllib.request

from smc.adapters.runners.openai_compatible_user_prompt_only_runner import (
    CHAT_COMPLETIONS_PATH,
    HttpTransportResponse,
    OpenAiCompatibleRunnerEndpointConfiguration,
    UserPromptOnlyRunnerTransport,
    _NoRedirectHandler,
)
from smc.application.experimental_tool_runner import ModelExchangeFailure

MAX_RESPONSE_BYTES = 2097152


def send_bounded(url: str, body: bytes, timeout_ms: int) -> HttpTransportResponse:
    request = urllib.request.Request(
        url, data=body, headers={"Content-Type": "application/json"}, method="POST"
    )
    opener = urllib.request.build_opener(_NoRedirectHandler())
    try:
        with opener.open(request, timeout=timeout_ms / 1000) as response:
            data = response.read(MAX_RESPONSE_BYTES + 1)
            return HttpTransportResponse(response.status, data)
    except urllib.error.HTTPError as error:
        try:
            return HttpTransportResponse(error.code, error.read(MAX_RESPONSE_BYTES + 1))
        finally:
            error.close()


class ExperimentalToolModel:
    def __init__(
        self,
        endpoint: OpenAiCompatibleRunnerEndpointConfiguration,
        transport: UserPromptOnlyRunnerTransport = send_bounded,
    ) -> None:
        self.endpoint, self.transport = endpoint, transport

    def exchange(self, request: str, timeout_ms: int) -> str:
        response = self.transport(
            self.endpoint.base_url + CHAT_COMPLETIONS_PATH,
            request.encode("utf-8"),
            min(timeout_ms, self.endpoint.request_timeout_ms),
        )
        if len(response.body) > MAX_RESPONSE_BYTES:
            raise ModelExchangeFailure("response_byte_limit", status_code=response.status_code)
        try:
            body = response.body.decode("utf-8")
        except UnicodeError:
            raise ModelExchangeFailure(
                "invalid_response_encoding", status_code=response.status_code
            ) from None
        if response.status_code != 200:
            raise ModelExchangeFailure(
                "http_error", status_code=response.status_code, response_body=body
            )
        return body
