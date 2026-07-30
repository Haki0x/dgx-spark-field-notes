#!/usr/bin/env python3
"""Small OpenAI-compatible native-tools gate."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from benchmark_http import (
    DEFAULT_API_KEY_FILE,
    assistant_message,
    load_api_key,
    post_json,
    reasoning_text,
)
from public_artifact import write_public_json


DEPLOY_DIR = Path(__file__).resolve().parents[1]
KEY_FILE = Path(
    os.environ.get(
        "BENCH_API_KEY_FILE",
        DEFAULT_API_KEY_FILE,
    )
)
BASE_URL = os.environ.get(
    "BENCH_BASE_URL",
    os.environ.get("LAGUNA_BASE_URL", "http://127.0.0.1:8000/v1"),
)
MODEL = os.environ.get("BENCH_MODEL", "poolside/Laguna-S-2.1-NVFP4")
OUT = Path(
    os.environ.get(
        "BENCH_TOOL_OUTPUT",
        os.environ.get(
            "LAGUNA_TOOL_BENCH_OUT",
            DEPLOY_DIR / "bench-results/native-tool-smoke.json",
        ),
    )
)
BENCHMARK_NAME = os.environ.get(
    "BENCH_TOOL_NAME", "laguna_native_tool_smoke_v2"
)
TOOL_RESULT_SENTINEL = os.environ.get(
    "BENCH_TOOL_SENTINEL", "LAGUNA_TOOL_RESULT_6F2C9A"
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


def request_chat(
    body: dict[str, Any],
    api_key: str,
    timeout: float = 300.0,
) -> dict[str, Any]:
    return post_json(
        f"{BASE_URL}/chat/completions",
        body,
        api_key,
        timeout,
    )


def call(
    case: dict[str, Any],
    api_key: str,
    requester: Any = request_chat,
) -> dict[str, Any]:
    body = {
        "model": MODEL,
        "messages": [{"role": "user", "content": case["prompt"]}],
        "tools": TOOLS,
        "tool_choice": "auto",
        "parallel_tool_calls": False,
        "temperature": 0,
        "max_tokens": 256,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    try:
        payload = requester(body, api_key)
    except Exception as error:  # noqa: BLE001 - report transport failures
        return {
            "name": case["name"],
            "passed": False,
            "error": f"{type(error).__name__}: {error}",
        }

    message = assistant_message(payload)
    calls = message.get("tool_calls") or []
    reasoning = reasoning_text(message)

    result: dict[str, Any] = {
        "name": case["name"],
        "passed": False,
        "reasoning_chars": len(reasoning),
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


def tool_round_trip(
    api_key: str,
    requester: Any = request_chat,
) -> dict[str, Any]:
    case_name = "tool_result_round_trip"
    path = "/srv/app/replay.txt"
    sentinel = TOOL_RESULT_SENTINEL
    first_body = {
        "model": MODEL,
        "messages": [
            {
                "role": "user",
                "content": (
                    f"Use read_file to read exactly {path}. After the tool "
                    "returns, report the value it contains."
                ),
            }
        ],
        "tools": TOOLS,
        "tool_choice": "auto",
        "parallel_tool_calls": False,
        "temperature": 0,
        "max_tokens": 256,
    }
    result: dict[str, Any] = {
        "name": case_name,
        "passed": False,
        "first_turn_call_valid": False,
        "final_value_present": False,
        "final_extra_tool_calls": 0,
        "reasoning_chars": 0,
    }

    try:
        first_payload = requester(first_body, api_key)
        first_message = assistant_message(first_payload)
        first_calls = first_message.get("tool_calls") or []
        first_reasoning = reasoning_text(first_message)
        result["reasoning_chars"] = len(first_reasoning)
        if len(first_calls) != 1:
            result["error"] = (
                f"First turn expected one tool call, got {len(first_calls)}."
            )
            return result

        call_data = first_calls[0]
        function = call_data.get("function") or {}
        arguments = parse_arguments(function.get("arguments"))
        call_id = call_data.get("id")
        first_valid = (
            isinstance(call_id, str)
            and bool(call_id)
            and function.get("name") == "read_file"
            and arguments == {"path": path}
            and not first_reasoning
        )
        result["first_turn_call_valid"] = first_valid
        if not first_valid:
            result["error"] = "First-turn tool call or arguments did not match."
            return result

        replayed_assistant = {
            "role": "assistant",
            "content": first_message.get("content"),
            "tool_calls": first_calls,
        }
        second_body = {
            **first_body,
            "messages": [
                first_body["messages"][0],
                replayed_assistant,
                {
                    "role": "tool",
                    "tool_call_id": call_id,
                    "name": "read_file",
                    "content": json.dumps({"value": sentinel}),
                },
            ],
        }
        second_payload = requester(second_body, api_key)
        second_message = assistant_message(second_payload)
        second_reasoning = reasoning_text(second_message)
        second_calls = second_message.get("tool_calls") or []
        content = second_message.get("content") or ""
        result["reasoning_chars"] += len(second_reasoning)
        result["final_value_present"] = sentinel in content
        result["final_extra_tool_calls"] = len(second_calls)
        result["passed"] = (
            result["first_turn_call_valid"]
            and result["final_value_present"]
            and result["final_extra_tool_calls"] == 0
            and result["reasoning_chars"] == 0
        )
        if not result["passed"]:
            result["error"] = (
                "Tool-result replay did not produce a clean final answer."
            )
        return result
    except Exception as error:  # noqa: BLE001 - report the failed stage
        result["error"] = f"{type(error).__name__}: {error}"
        return result


def main() -> None:
    api_key = load_api_key(KEY_FILE)

    rows = [call(case, api_key) for case in CASES]
    rows.append(tool_round_trip(api_key))
    summary = {
        "benchmark": BENCHMARK_NAME,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model": MODEL,
        "passed": all(row["passed"] for row in rows),
        "passed_cases": sum(bool(row["passed"]) for row in rows),
        "total_cases": len(rows),
        "rows": rows,
    }
    write_public_json(OUT, summary)
    print(json.dumps(summary, indent=2))
    if not summary["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
