#!/usr/bin/env python3
"""Deterministic semantic recall check at configurable prompt lengths."""

from __future__ import annotations

import argparse
import hashlib
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from benchmark_http import (
    BenchmarkHTTPError,
    DEFAULT_API_KEY_FILE,
    assistant_message,
    load_api_key,
    post_json,
    reasoning_text,
)
from public_artifact import write_public_json


DEPLOY_DIR = Path(__file__).resolve().parents[1]
DEFAULT_KEY_FILE = Path(
    os.environ.get(
        "BENCH_API_KEY_FILE",
        DEFAULT_API_KEY_FILE,
    )
)
DEFAULT_BASE_URL = os.environ.get(
    "BENCH_BASE_URL",
    os.environ.get("LAGUNA_BASE_URL", "http://127.0.0.1:8000/v1"),
).rstrip("/")
MODEL = os.environ.get("BENCH_MODEL", "poolside/Laguna-S-2.1-NVFP4")
MODEL_CONTEXT_LIMIT = int(os.environ.get("BENCH_CONTEXT_LIMIT", "262144"))
DEFAULT_OUTPUT = Path(
    os.environ.get(
        "BENCH_LONG_CONTEXT_OUTPUT",
        DEPLOY_DIR / "bench-results/long-context/gate-summary.json",
    )
)
BENCHMARK_NAME = os.environ.get(
    "BENCH_LONG_CONTEXT_NAME", "laguna_long_context_recall_v1"
)
OUTPUT_TOKENS = 256
FACTS = (
    ("Alder", "Q7K2"),
    ("Beryl", "M4T9"),
    ("Cinder", "R8V3"),
    ("Dahlia", "P2W6"),
    ("Ember", "H5N1"),
    ("Flint", "Y9C4"),
    ("Garnet", "L3X8"),
    ("Harbor", "D6S2"),
    ("Indigo", "F1J7"),
    ("Juniper", "B8R5"),
    ("Kestrel", "T4G9"),
    ("Linden", "N2P6"),
)
FILLER = (
    "The Bellwether archive recorded ordinary maintenance notes about cedar "
    "crates, tide tables, lamp oil, repaired hinges, and ferry schedules. "
    "Numbers in dates, prices, shelf labels, and weather reports are decoys "
    "and are not assignment codes. Archivists kept every paragraph even when "
    "it repeated familiar details so later readers could verify continuity."
)


def expected_lines() -> list[str]:
    return [f"{name}={code}" for name, code in FACTS]


def build_prompt(scene_count: int) -> str:
    if scene_count < len(FACTS):
        raise ValueError(f"scene_count must be at least {len(FACTS)}")

    positions = {
        round(index * (scene_count - 1) / (len(FACTS) - 1)): fact
        for index, fact in enumerate(FACTS)
    }
    scenes: list[str] = []
    for index in range(scene_count):
        scene = (
            f"Archive scene {index + 1}. {FILLER} "
            f"The shelf note for this scene was REF-{(index * 37 + 11) % 997:03d}."
        )
        if index in positions:
            name, code = positions[index]
            scene += (
                f" The only valid ledger fact in this scene is: "
                f"{name} was assigned the code {code}."
            )
        scenes.append(scene)

    names = ", ".join(name for name, _ in FACTS)
    return (
        "Read the archive and recover only statements using the exact phrase "
        "\"was assigned the code\". Ignore all other identifiers and numbers.\n\n"
        + "\n\n".join(scenes)
        + "\n\nFinal task: output exactly one line for each requested person in "
        "the listed order, formatted Name=CODE. Do not add bullets, a code "
        f"fence, prose, or blank lines.\nPeople: {names}"
    )


def choose_scene_count(
    target_tokens: int,
    token_counter: Callable[[str], int],
) -> tuple[int, int]:
    low = len(FACTS)
    high = max(32, low)
    high_tokens = token_counter(build_prompt(high))
    while high_tokens < target_tokens:
        low = high
        high *= 2
        if high > 8192:
            raise RuntimeError("Unable to reach requested prompt length safely.")
        high_tokens = token_counter(build_prompt(high))

    best_scenes = low
    best_tokens = token_counter(build_prompt(low))
    while low <= high:
        middle = (low + high) // 2
        count = token_counter(build_prompt(middle))
        if count <= target_tokens:
            best_scenes, best_tokens = middle, count
            low = middle + 1
        else:
            high = middle - 1
    return best_scenes, best_tokens


def grade_output(content: str) -> tuple[bool, int]:
    actual = content.strip().splitlines()
    expected = expected_lines()
    correct = sum(line in actual for line in expected)
    return actual == expected, correct


def run_case(
    target_tokens: int,
    base_url: str,
    api_key: str,
    timeout: float,
) -> dict[str, object]:
    render_url = f"{base_url}/chat/completions/render"
    chat_url = f"{base_url}/chat/completions"

    def count_tokens(prompt: str) -> int:
        try:
            payload = post_json(
                render_url,
                {
                    "model": MODEL,
                    "messages": [{"role": "user", "content": prompt}],
                    # The render endpoint validates prompt + output against the
                    # context ceiling. Calibration only needs token IDs, so
                    # keep this reserve minimal while probing above the scored
                    # target.
                    "max_tokens": 1,
                    "chat_template_kwargs": {"enable_thinking": False},
                },
                api_key,
                timeout,
            )
        except BenchmarkHTTPError as error:
            if "maximum context length" in str(error):
                # The calibration search intentionally brackets its target
                # with an oversized candidate. All accepted target values are
                # below this sentinel, so treat only the known context-limit
                # response as an above-target token count.
                return MODEL_CONTEXT_LIMIT
            raise
        token_ids = payload.get("token_ids")
        if not isinstance(token_ids, list):
            raise RuntimeError("Render endpoint returned no token_ids.")
        return len(token_ids)

    scene_count, prompt_tokens = choose_scene_count(target_tokens, count_tokens)
    prompt = build_prompt(scene_count)
    started = time.monotonic()
    payload = post_json(
        chat_url,
        {
            "model": MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0,
            "max_tokens": OUTPUT_TOKENS,
            "chat_template_kwargs": {"enable_thinking": False},
        },
        api_key,
        timeout,
    )
    elapsed = time.monotonic() - started
    message = assistant_message(payload)
    content = message.get("content") or ""
    reasoning = reasoning_text(message)
    output_ok, correct_facts = grade_output(content)
    usage = payload.get("usage") or {}

    return {
        "target_prompt_tokens": target_tokens,
        "actual_prompt_tokens": usage.get("prompt_tokens", prompt_tokens),
        "scene_count": scene_count,
        "fact_count": len(FACTS),
        "correct_facts": correct_facts,
        "reasoning_chars": len(reasoning),
        "elapsed_seconds": round(elapsed, 3),
        "output_sha256": hashlib.sha256(content.encode()).hexdigest(),
        "passed": output_ok and not reasoning,
    }


def parse_targets(value: str) -> list[int]:
    try:
        targets = [int(item.strip()) for item in value.split(",") if item.strip()]
    except ValueError as error:
        raise argparse.ArgumentTypeError("targets must be comma-separated integers") from error
    if not targets or any(target < 4096 or target > 250000 for target in targets):
        raise argparse.ArgumentTypeError("targets must be between 4096 and 250000")
    return targets


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--targets",
        type=parse_targets,
        default=[32768],
        help="Comma-separated prompt-token targets (default: 32768)",
    )
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--key-file", type=Path, default=DEFAULT_KEY_FILE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--timeout", type=float, default=1800.0)
    args = parser.parse_args()

    api_key = load_api_key(args.key_file)
    rows = [
        run_case(target, args.base_url.rstrip("/"), api_key, args.timeout)
        for target in args.targets
    ]
    summary = {
        "benchmark": BENCHMARK_NAME,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model": MODEL,
        "passed": all(bool(row["passed"]) for row in rows),
        "passed_cases": sum(bool(row["passed"]) for row in rows),
        "total_cases": len(rows),
        "rows": rows,
    }
    write_public_json(args.output, summary)
    print(args.output)
    if not summary["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
