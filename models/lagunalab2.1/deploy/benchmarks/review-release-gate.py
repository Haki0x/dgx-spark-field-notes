#!/usr/bin/env python3
"""Verify all required result artifacts before permitting tailnet publication."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path


DEPLOY_DIR = Path(__file__).resolve().parents[1]
RESULT_DIR = DEPLOY_DIR / "bench-results"
SOURCES = {
    "smoke": RESULT_DIR / "smoke-test.json",
    "native_tools": RESULT_DIR / "native-tool-smoke.json",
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
    failed = [name for name, data in summaries.items() if data.get("passed") is not True]
    if failed:
        raise SystemExit("Failed benchmark gates: " + ", ".join(failed))

    marker = {
        "approved_at": datetime.now(timezone.utc).isoformat(),
        "scope": "Tailscale IPv4 publication only",
        "required_results": {name: str(path) for name, path in SOURCES.items()},
        "summaries": {
            "smoke": {"passed": True},
            "native_tools": {
                "passed": True,
                "passed_cases": summaries["native_tools"].get("passed_cases"),
                "total_cases": summaries["native_tools"].get("total_cases"),
            },
            "hermes": summaries["hermes"],
            "evalplus": summaries["evalplus"],
        },
    }
    MARKER.write_text(json.dumps(marker, indent=2), encoding="utf-8")
    print(json.dumps(marker, indent=2))


if __name__ == "__main__":
    main()
