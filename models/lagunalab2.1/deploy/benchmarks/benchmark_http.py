#!/usr/bin/env python3
"""Shared HTTP helpers for Laguna benchmark clients."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


DEFAULT_API_KEY_FILE = Path(
    os.environ.get(
        "LAGUNA_API_KEY_FILE",
        Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
        / "laguna-s21"
        / "vllm_api_key",
    )
)


class BenchmarkHTTPError(RuntimeError):
    pass


def load_api_key(path: Path) -> str:
    value = path.read_text(encoding="utf-8").strip()
    if not value:
        raise SystemExit(f"API key is empty at {path}")
    return value


def request_headers(api_key: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }


def post_bytes(
    url: str,
    body: dict[str, Any],
    api_key: str,
    timeout: float,
) -> bytes:
    request = urllib.request.Request(
        url,
        data=json.dumps(body, separators=(",", ":")).encode(),
        method="POST",
        headers=request_headers(api_key),
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[:500]
        raise BenchmarkHTTPError(f"HTTP {error.code}: {detail}") from error
    except urllib.error.URLError as error:
        raise BenchmarkHTTPError(str(error.reason)) from error


def post_json(
    url: str,
    body: dict[str, Any],
    api_key: str,
    timeout: float,
) -> dict[str, Any]:
    raw = post_bytes(url, body, api_key, timeout)
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as error:
        raise BenchmarkHTTPError("Endpoint returned invalid JSON.") from error
    if not isinstance(payload, dict):
        raise BenchmarkHTTPError("Endpoint returned a non-object JSON payload.")
    return payload


def get_text(url: str, api_key: str, timeout: float) -> str:
    request = urllib.request.Request(
        url,
        headers={"Authorization": f"Bearer {api_key}"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[:500]
        raise BenchmarkHTTPError(f"HTTP {error.code}: {detail}") from error
    except urllib.error.URLError as error:
        raise BenchmarkHTTPError(str(error.reason)) from error


def assistant_message(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        message = payload["choices"][0]["message"]
    except (KeyError, IndexError, TypeError) as error:
        raise BenchmarkHTTPError("Chat response has no assistant message.") from error
    if not isinstance(message, dict):
        raise BenchmarkHTTPError("Assistant message is not a JSON object.")
    return message


def reasoning_text(message: dict[str, Any]) -> str:
    value = message.get("reasoning") or message.get("reasoning_content") or ""
    return value if isinstance(value, str) else json.dumps(value, sort_keys=True)


def parse_chat_stream(raw: bytes) -> dict[str, Any]:
    content: list[str] = []
    reasoning: list[str] = []
    finish_reason: str | None = None
    usage: dict[str, Any] = {}

    for line in raw.decode("utf-8", errors="replace").splitlines():
        if not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if not data or data == "[DONE]":
            continue
        event = json.loads(data)
        if isinstance(event.get("usage"), dict):
            usage = event["usage"]
        choices = event.get("choices") or []
        if not choices:
            continue
        choice = choices[0]
        delta = choice.get("delta") or {}
        if isinstance(delta.get("content"), str):
            content.append(delta["content"])
        for key in ("reasoning", "reasoning_content"):
            if isinstance(delta.get(key), str):
                reasoning.append(delta[key])
        if choice.get("finish_reason") is not None:
            finish_reason = choice["finish_reason"]

    return {
        "content": "".join(content),
        "reasoning": "".join(reasoning),
        "finish_reason": finish_reason,
        "usage": usage,
    }
