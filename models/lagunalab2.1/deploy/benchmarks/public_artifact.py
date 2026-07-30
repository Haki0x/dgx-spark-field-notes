#!/usr/bin/env python3
"""Validate and write metadata that is safe for a public benchmark repository."""

from __future__ import annotations

import argparse
import ipaddress
import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


SENSITIVE_KEYS = re.compile(
    r"(^|_)(api_key|authorization|password|secret|access_token|"
    r"hostname|host_name|machine_id|serial_number|username|user_name|"
    r"home_directory|working_directory|cwd|command_line|cmdline|environment)($|_)",
    re.IGNORECASE,
)
HOME_PATH = re.compile(r"(^|[\s\"'])/(home|Users|root)/[^/\s\"']+")
IP_ADDRESS = re.compile(r"(?<![0-9.])(?:\d{1,3}\.){3}\d{1,3}(?![0-9.])")
BEARER_VALUE = re.compile(r"\bBearer\s+[A-Za-z0-9._~+/=-]{8,}", re.IGNORECASE)


class PublicArtifactError(ValueError):
    pass


def _validate_string(value: str, location: str, key: str | None) -> None:
    if HOME_PATH.search(value):
        raise PublicArtifactError(f"{location} contains a user-specific path.")
    if BEARER_VALUE.search(value):
        raise PublicArtifactError(f"{location} contains a Bearer credential.")

    for candidate in IP_ADDRESS.findall(value):
        try:
            address = ipaddress.ip_address(candidate)
        except ValueError:
            continue
        if not address.is_loopback and not address.is_global:
            raise PublicArtifactError(
                f"{location} contains a non-public network address."
            )

    if key and key.lower().endswith(("_url", "_uri")):
        parsed = urlparse(value)
        if parsed.hostname:
            try:
                address = ipaddress.ip_address(parsed.hostname)
            except ValueError:
                address = None
            if address and not address.is_loopback and not address.is_global:
                raise PublicArtifactError(
                    f"{location} points to a non-public network address."
                )


def validate_public_data(
    value: Any,
    location: str = "$",
    key: str | None = None,
) -> None:
    if isinstance(value, dict):
        for child_key, child_value in value.items():
            if not isinstance(child_key, str):
                raise PublicArtifactError(f"{location} has a non-string key.")
            if SENSITIVE_KEYS.search(child_key):
                raise PublicArtifactError(
                    f"{location}.{child_key} is a sensitive metadata field."
                )
            validate_public_data(
                child_value,
                f"{location}.{child_key}",
                child_key,
            )
    elif isinstance(value, list):
        for index, child in enumerate(value):
            validate_public_data(child, f"{location}[{index}]", key)
    elif isinstance(value, str):
        _validate_string(value, location, key)
    elif value is not None and not isinstance(value, (bool, int, float)):
        raise PublicArtifactError(
            f"{location} has unsupported type {type(value).__name__}."
        )


def write_public_json(path: Path, data: dict[str, Any]) -> None:
    validate_public_data(data)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("artifacts", nargs="+", type=Path)
    args = parser.parse_args()

    for path in args.artifacts:
        data = json.loads(path.read_text(encoding="utf-8"))
        validate_public_data(data)
        print(f"public-artifact: PASS {path}")


if __name__ == "__main__":
    main()
