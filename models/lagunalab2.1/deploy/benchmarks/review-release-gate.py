#!/usr/bin/env python3
"""Verify all required result artifacts before permitting tailnet publication."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from public_artifact import validate_public_data, write_public_json


DEPLOY_DIR = Path(__file__).resolve().parents[1]
RESULT_DIR = DEPLOY_DIR / "bench-results"
SOURCES = {
    "smoke": RESULT_DIR / "smoke-test.json",
    "native_tools": RESULT_DIR / "native-tool-smoke.json",
    "concurrent_correctness": (
        RESULT_DIR / "concurrent-correctness/gate-summary.json"
    ),
    "long_context": RESULT_DIR / "long-context/gate-summary.json",
    "hermes": RESULT_DIR / "hermes/gate-summary.json",
    "evalplus": RESULT_DIR / "evalplus/gate-summary.json",
}
MARKER = RESULT_DIR / "READY_FOR_TAILNET"


def main() -> None:
    missing = [str(path) for path in SOURCES.values() if not path.is_file()]
    if missing:
        raise SystemExit("Missing required benchmark results:\n" + "\n".join(missing))

    summaries = {
        name: json.loads(path.read_text(encoding="utf-8"))
        for name, path in SOURCES.items()
    }
    for summary in summaries.values():
        validate_public_data(summary)
    failed = [name for name, data in summaries.items() if data.get("passed") is not True]
    if failed:
        raise SystemExit("Failed benchmark gates: " + ", ".join(failed))

    marker = {
        "approved_at": datetime.now(timezone.utc).isoformat(),
        "scope": "Tailscale IPv4 publication only",
        "required_results": {
            name: path.relative_to(RESULT_DIR).as_posix()
            for name, path in SOURCES.items()
        },
        "summaries": {
            "smoke": {"passed": True},
            "native_tools": {
                "passed": True,
                "passed_cases": summaries["native_tools"].get("passed_cases"),
                "total_cases": summaries["native_tools"].get("total_cases"),
            },
            "concurrent_correctness": {
                "passed": True,
                "passed_pairs": summaries["concurrent_correctness"].get(
                    "passed_pairs"
                ),
                "total_pairs": summaries["concurrent_correctness"].get(
                    "total_pairs"
                ),
            },
            "long_context": {
                "passed": True,
                "passed_cases": summaries["long_context"].get("passed_cases"),
                "total_cases": summaries["long_context"].get("total_cases"),
            },
            "hermes": {
                "passed": True,
                "metrics": summaries["hermes"].get("metrics"),
                "thresholds": summaries["hermes"].get("thresholds"),
            },
            "evalplus": {
                "passed": True,
                "total_tasks": summaries["evalplus"].get("total_tasks"),
                "base_pass_at_1": summaries["evalplus"].get("base_pass_at_1"),
                "humaneval_plus_pass_at_1": summaries["evalplus"].get(
                    "humaneval_plus_pass_at_1"
                ),
                "thresholds": summaries["evalplus"].get("thresholds"),
            },
        },
    }
    write_public_json(MARKER, marker)
    print(json.dumps(marker, indent=2))


if __name__ == "__main__":
    main()
