#!/usr/bin/env python3
"""Small native-tools gate for the Laguna poolside_v1 serving path."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEPLOY_DIR = Path(__file__).resolve().parents[1]
KEY_FILE = Path(
    os.environ.get("LAGUNA_API_KEY_FILE", DEPLOY_DIR / "secrets/vllm_api_key")
)
BASE_URL = os.environ.get("LAGUNA_BASE_URL", "http://127.0.0.1:8000/v1")
MODEL = "poolside/Laguna-S-2.1-NVFP4"
OUT = Path(
    os.environ.get(
        "LAGUNA_TOOL_BENCH_OUT",
        DEPLOY_DIR / "bench-results/native-tool-smoke.json",
    )
)

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "Get current weather for one location.",
            "parameters": {
                "type": "object",
                "properties": {
                    "location": {"type": "string"},
                    "unit": {
                        "type": "string",
                        "enum": ["celsius", "fahrenheit"],
                    },
                },
                "required": ["location", "unit"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "multiply",
            "description": "Multiply two integers.",
            "parameters": {
                "type": "object",
                "properties": {
                    "a": {"type": "integer"},
                    "b": {"type": "integer"},
                },
                "required": ["a", "b"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read one file at an exact path.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "set_feature",
            "description": "Enable or disable a named feature.",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "enabled": {"type": "boolean"},
                },
                "required": ["name", "enabled"],
                "additionalProperties": False,
            },
        },
    },
]

CASES = [
    {
        "name": "weather",
        "prompt": (
            "Use the appropriate supplied tool to get the weather for Rome "
            "in celsius. Do not answer from memory."
        ),
        "function": "get_weather",
        "arguments": {"location": "Rome", "unit": "celsius"},
    },
    {
        "name": "integer_arguments",
        "prompt": (
            "Use the appropriate supplied tool to multiply 17 by 23. "
            "Do not calculate it yourself."
        ),
        "function": "multiply",
        "arguments": {"a": 17, "b": 23},
    },
    {
        "name": "path_argument",
        "prompt": (
            "Use the appropriate supplied tool to read exactly "
            "/srv/app/config.yaml."
        ),
        "function": "read_file",
        "arguments": {"path": "/srv/app/config.yaml"},
    },
    {
        "name": "boolean_argument",
        "prompt": (
            "Use the appropriate supplied tool to disable the feature named "
            "dark_mode."
        ),
        "function": "set_feature",
        "arguments": {"name": "dark_mode", "enabled": False},
    },
    {
        "name": "relevance_control",
        "prompt": (
            "Without calling any tool, state in one short sentence why tests "
            "are useful."
        ),
        "function": None,
        "arguments": None,
    },
]


def parse_arguments(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        parsed = json.loads(value)
        if isinstance(parsed, dict):
            return parsed
    raise ValueError(f"Unsupported function arguments: {value!r}")


def call(case: dict[str, Any], api_key: str) -> dict[str, Any]:
    body = {
        "model": MODEL,
        "messages": [{"role": "user", "content": case["prompt"]}],
        "tools": TOOLS,
        "tool_choice": "auto",
        "parallel_tool_calls": False,
        "temperature": 0,
        "max_tokens": 256,
    }
    request = urllib.request.Request(
        f"{BASE_URL}/chat/completions",
        data=json.dumps(body).encode(),
        method="POST",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=300) as response:
            payload = json.load(response)
    except urllib.error.HTTPError as error:
        return {
            "name": case["name"],
            "passed": False,
            "error": f"HTTP {error.code}: {error.read().decode(errors='replace')[:500]}",
        }
    except Exception as error:  # noqa: BLE001 - report transport failures
        return {
            "name": case["name"],
            "passed": False,
            "error": f"{type(error).__name__}: {error}",
        }

    message = payload["choices"][0]["message"]
    calls = message.get("tool_calls") or []
    reasoning = (
        message.get("reasoning")
        or message.get("reasoning_content")
        or ""
    )

    result: dict[str, Any] = {
        "name": case["name"],
        "passed": False,
        "reasoning_chars": len(reasoning),
        "content": message.get("content"),
        "tool_calls": calls,
    }
    if reasoning:
        result["error"] = "Reasoning was emitted while thinking should be off."
        return result

    if case["function"] is None:
        result["passed"] = not calls and bool(message.get("content"))
        if not result["passed"]:
            result["error"] = "Relevance control unexpectedly called a tool."
        return result

    if len(calls) != 1:
        result["error"] = f"Expected exactly one tool call, got {len(calls)}."
        return result

    function = calls[0].get("function") or {}
    try:
        arguments = parse_arguments(function.get("arguments"))
    except Exception as error:  # noqa: BLE001 - include parser failure
        result["error"] = str(error)
        return result

    result["parsed_function"] = function.get("name")
    result["parsed_arguments"] = arguments
    result["passed"] = (
        function.get("name") == case["function"]
        and arguments == case["arguments"]
    )
    if not result["passed"]:
        result["error"] = "Parsed function name or arguments did not match."
    return result


def main() -> None:
    api_key = KEY_FILE.read_text(encoding="utf-8").strip()
    if not api_key:
        raise SystemExit(f"API key is empty at {KEY_FILE}")

    rows = [call(case, api_key) for case in CASES]
    summary = {
        "benchmark": "laguna_native_tool_smoke_v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "base_url": BASE_URL,
        "model": MODEL,
        "passed": all(row["passed"] for row in rows),
        "passed_cases": sum(bool(row["passed"]) for row in rows),
        "total_cases": len(rows),
        "rows": rows,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    if not summary["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
