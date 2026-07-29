"""Fail-closed request policy for the thinking-off Laguna serving lane."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse, Response
from vllm.entrypoints.openai.chat_completion.protocol import ChatCompletionRequest
from vllm.entrypoints.openai.responses.protocol import ResponsesRequest


CHAT_PATH = "/v1/chat/completions"
CHAT_RENDER_PATH = "/v1/chat/completions/render"
RESPONSES_PATH = "/v1/responses"
CHAT_REQUEST_PATHS = frozenset({CHAT_PATH, CHAT_RENDER_PATH})
GENERATING_PATHS = frozenset({CHAT_PATH, RESPONSES_PATH})
TEMPLATE_KWARG_PATHS = frozenset(
    {CHAT_PATH, CHAT_RENDER_PATH, RESPONSES_PATH, "/tokenize"}
)

# These are the only caller-controlled variables read by the deployment-owned
# template. vLLM supplies add_generation_prompt and continue_final_message
# through their typed top-level request fields.
ALLOWED_TEMPLATE_KWARGS = frozenset({"enable_thinking", "preserve_thinking"})


def _request_fields(model: type[Any]) -> frozenset[str]:
    names: set[str] = set()
    for name, field in model.model_fields.items():
        names.add(name)
        if alias := getattr(field, "alias", None):
            names.add(alias)
    return frozenset(names)


CHAT_FIELDS = _request_fields(ChatCompletionRequest)
RESPONSES_FIELDS = _request_fields(ResponsesRequest)


def _bad_request(message: str, param: str | None = None) -> JSONResponse:
    return JSONResponse(
        status_code=400,
        content={
            "error": {
                "message": message,
                "type": "invalid_request_error",
                "param": param,
                "code": 400,
            }
        },
    )


def _reject_unknown_fields(
    body: dict[str, Any], allowed: frozenset[str]
) -> JSONResponse | None:
    unknown = sorted(set(body) - allowed)
    if not unknown:
        return None
    joined = ", ".join(unknown)
    return _bad_request(
        f"Unknown request field(s): {joined}. This endpoint rejects fields "
        "that it does not implement.",
        unknown[0],
    )


def _validate_template_kwargs(body: dict[str, Any]) -> JSONResponse | None:
    kwargs = body.get("chat_template_kwargs")
    if kwargs is None:
        return None
    if not isinstance(kwargs, dict):
        return _bad_request(
            "chat_template_kwargs must be a JSON object.",
            "chat_template_kwargs",
        )

    unknown = sorted(set(kwargs) - ALLOWED_TEMPLATE_KWARGS)
    if unknown:
        joined = ", ".join(unknown)
        return _bad_request(
            f"Unknown chat_template_kwargs field(s): {joined}.",
            f"chat_template_kwargs.{unknown[0]}",
        )

    for name, value in kwargs.items():
        if not isinstance(value, bool):
            return _bad_request(
                f"chat_template_kwargs.{name} must be a boolean.",
                f"chat_template_kwargs.{name}",
            )
    return None


def _enforce_thinking_off(
    path: str, body: dict[str, Any]
) -> JSONResponse | None:
    if path not in GENERATING_PATHS:
        return None

    kwargs = body.get("chat_template_kwargs") or {}
    requested = [
        name
        for name in ("enable_thinking", "preserve_thinking")
        if kwargs.get(name) is True
    ]
    if requested:
        param = f"chat_template_kwargs.{requested[0]}"
        return _bad_request(
            "This is a thinking-off lane; requests may not enable or preserve "
            f"thinking ({', '.join(requested)}).",
            param,
        )

    if path == CHAT_PATH:
        effort = body.get("reasoning_effort")
        if effort not in (None, "none"):
            return _bad_request(
                "This is a thinking-off lane; reasoning_effort must be "
                "omitted or set to 'none'.",
                "reasoning_effort",
            )
        if body.get("thinking_token_budget") is not None:
            return _bad_request(
                "This is a thinking-off lane; thinking_token_budget is not "
                "accepted.",
                "thinking_token_budget",
            )
        if body.get("chat_template") is not None:
            return _bad_request(
                "Per-request chat templates are disabled on this lane.",
                "chat_template",
            )

    if path == RESPONSES_PATH and body.get("reasoning") is not None:
        return _bad_request(
            "This is a thinking-off lane; the Responses API reasoning "
            "configuration must be omitted.",
            "reasoning",
        )

    return None


async def enforce_laguna_policy(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    """Validate request fields and enforce the lane's non-thinking contract."""

    path = request.url.path.rstrip("/") or "/"
    if request.method != "POST" or path not in (
        CHAT_REQUEST_PATHS | TEMPLATE_KWARG_PATHS | {RESPONSES_PATH}
    ):
        return await call_next(request)

    try:
        body = await request.json()
    except (UnicodeDecodeError, ValueError):
        return _bad_request("Request body must be valid JSON.")

    if not isinstance(body, dict):
        return _bad_request("Request body must be a JSON object.")

    if path in CHAT_REQUEST_PATHS:
        if error := _reject_unknown_fields(body, CHAT_FIELDS):
            return error
    elif path == RESPONSES_PATH:
        if error := _reject_unknown_fields(body, RESPONSES_FIELDS):
            return error

    if path in TEMPLATE_KWARG_PATHS:
        if error := _validate_template_kwargs(body):
            return error

    if error := _enforce_thinking_off(path, body):
        return error

    return await call_next(request)
