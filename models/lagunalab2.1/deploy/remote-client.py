#!/usr/bin/env python3
"""Minimal OpenAI-compatible client for the Tailscale-only Laguna endpoint."""

import os

from openai import OpenAI


base_url = os.environ.get("LAGUNA_BASE_URL", "http://127.0.0.1:8000/v1")
api_key = os.environ["LAGUNA_API_KEY"]

client = OpenAI(base_url=base_url, api_key=api_key)
response = client.chat.completions.create(
    model="poolside/Laguna-S-2.1-NVFP4",
    messages=[{"role": "user", "content": "Reply with: remote access works"}],
    max_tokens=128,
)

print(response.choices[0].message.content)
