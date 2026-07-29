"""Unit tests for the deployment-owned Laguna request middleware."""

from __future__ import annotations

import unittest

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from laguna_policy import enforce_laguna_policy


class LagunaPolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        app = FastAPI()
        app.middleware("http")(enforce_laguna_policy)

        @app.post("/v1/chat/completions")
        @app.post("/v1/chat/completions/render")
        @app.post("/v1/responses")
        @app.post("/tokenize")
        async def echo(request: Request) -> dict:
            return await request.json()

        cls.client = TestClient(app)

    def chat(self, **overrides: object):
        body = {
            "model": "poolside/Laguna-S-2.1-NVFP4",
            "messages": [{"role": "user", "content": "hello"}],
            "max_tokens": 8,
        }
        body.update(overrides)
        return self.client.post("/v1/chat/completions", json=body)

    def test_plain_chat_request_is_unchanged(self) -> None:
        response = self.chat()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["messages"][0]["content"], "hello")

    def test_unknown_top_level_field_is_rejected(self) -> None:
        response = self.chat(__minefield_unvalidated_field_probe__="minefield")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.json()["error"]["param"],
            "__minefield_unvalidated_field_probe__",
        )

    def test_unknown_template_kwarg_is_rejected(self) -> None:
        response = self.chat(
            chat_template_kwargs={"bogus_kwarg_zzq": True}
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.json()["error"]["param"],
            "chat_template_kwargs.bogus_kwarg_zzq",
        )

    def test_false_thinking_controls_are_allowed(self) -> None:
        response = self.chat(
            reasoning_effort="none",
            chat_template_kwargs={
                "enable_thinking": False,
                "preserve_thinking": False,
            },
        )
        self.assertEqual(response.status_code, 200)

    def test_enable_thinking_is_rejected_for_generation(self) -> None:
        response = self.chat(
            chat_template_kwargs={"enable_thinking": True}
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.json()["error"]["param"],
            "chat_template_kwargs.enable_thinking",
        )

    def test_reasoning_effort_is_rejected_for_generation(self) -> None:
        response = self.chat(reasoning_effort="high")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["param"], "reasoning_effort")

    def test_thinking_budget_is_rejected_for_generation(self) -> None:
        response = self.chat(thinking_token_budget=128)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.json()["error"]["param"], "thinking_token_budget"
        )

    def test_per_request_template_is_rejected(self) -> None:
        response = self.chat(chat_template="{{ messages }}")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["param"], "chat_template")

    def test_render_endpoint_can_inspect_thinking_template(self) -> None:
        response = self.client.post(
            "/v1/chat/completions/render",
            json={
                "model": "poolside/Laguna-S-2.1-NVFP4",
                "messages": [{"role": "user", "content": "hello"}],
                "chat_template_kwargs": {"enable_thinking": True},
            },
        )
        self.assertEqual(response.status_code, 200)

    def test_responses_api_rejects_unknown_fields(self) -> None:
        response = self.client.post(
            "/v1/responses",
            json={"model": "test", "input": "hello", "invented": True},
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["param"], "invented")

    def test_responses_api_cannot_enable_reasoning(self) -> None:
        response = self.client.post(
            "/v1/responses",
            json={
                "model": "test",
                "input": "hello",
                "reasoning": {"effort": "high"},
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["param"], "reasoning")


if __name__ == "__main__":
    unittest.main()
