#!/usr/bin/env python3
"""Offline tests for benchmark generation, grading, and public metadata."""

from __future__ import annotations

import json
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import concurrent_correctness
import long_context_smoke
import native_tool_smoke
from benchmark_http import parse_chat_stream
from public_artifact import PublicArtifactError, validate_public_data


SCRIPT_DIR = Path(__file__).resolve().parent


class LongContextTests(unittest.TestCase):
    def test_prompt_distributes_every_fact(self) -> None:
        prompt = long_context_smoke.build_prompt(48)
        for name, code in long_context_smoke.FACTS:
            self.assertEqual(
                prompt.count(f"{name} was assigned the code {code}"),
                1,
            )

    def test_exact_output_grading(self) -> None:
        answer = "\n".join(long_context_smoke.expected_lines())
        self.assertEqual(
            long_context_smoke.grade_output(answer),
            (True, len(long_context_smoke.FACTS)),
        )
        self.assertEqual(
            long_context_smoke.grade_output(f"```\n{answer}\n```")[0],
            False,
        )

    def test_scene_calibration_selects_largest_below_target(self) -> None:
        counter = lambda prompt: len(prompt) // 25
        scenes, tokens = long_context_smoke.choose_scene_count(2500, counter)
        self.assertLessEqual(tokens, 2500)
        self.assertGreater(
            counter(long_context_smoke.build_prompt(scenes + 1)),
            2500,
        )


class ConcurrentTests(unittest.TestCase):
    def test_stream_parser_collects_content_reasoning_and_usage(self) -> None:
        raw = b"\n".join(
            (
                b'data: {"choices":[{"delta":{"content":"LAGUNA_"}}]}',
                b'data: {"choices":[{"delta":{"content":"READY"},"finish_reason":"stop"}]}',
                b'data: {"choices":[],"usage":{"prompt_tokens":20,"completion_tokens":2}}',
                b"data: [DONE]",
            )
        )
        parsed = parse_chat_stream(raw)
        self.assertEqual(parsed["content"], "LAGUNA_READY")
        self.assertEqual(parsed["reasoning"], "")
        self.assertEqual(parsed["finish_reason"], "stop")
        self.assertEqual(parsed["usage"]["completion_tokens"], 2)

    def test_payload_has_unique_expected_value(self) -> None:
        body, sentinel = concurrent_correctness.make_payload(
            "short-json", 0, 123, False, "ABC123"
        )
        self.assertIn(sentinel, body["messages"][0]["content"])
        self.assertEqual(body["temperature"], 0)


class NativeToolTests(unittest.TestCase):
    def test_multi_turn_tool_result_replay(self) -> None:
        responses = [
            {
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "call_1",
                                    "type": "function",
                                    "function": {
                                        "name": "read_file",
                                        "arguments": json.dumps(
                                            {"path": "/srv/app/replay.txt"}
                                        ),
                                    },
                                }
                            ],
                        }
                    }
                ]
            },
            {
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": "LAGUNA_TOOL_RESULT_6F2C9A",
                            "tool_calls": [],
                        }
                    }
                ]
            },
        ]
        bodies: list[dict] = []

        def requester(body: dict, _api_key: str) -> dict:
            bodies.append(body)
            return responses.pop(0)

        result = native_tool_smoke.tool_round_trip("test-key", requester)
        self.assertTrue(result["passed"])
        self.assertEqual(bodies[1]["messages"][-1]["role"], "tool")
        self.assertEqual(
            bodies[1]["messages"][-1]["tool_call_id"],
            "call_1",
        )


class PublicArtifactTests(unittest.TestCase):
    def test_accepts_loopback_and_public_metrics(self) -> None:
        validate_public_data(
            {
                "generated_at": "2026-07-30T00:00:00+00:00",
                "model": "poolside/Laguna-S-2.1-NVFP4",
                "base_url": "http://127.0.0.1:8000/v1",
                "prompt_tokens": 32768,
            }
        )

    def test_rejects_sensitive_fields(self) -> None:
        fake_home_path = "/" + "home" + "/" + "example-user/results.json"
        fake_private_address = ".".join(("192", "168", "1", "10"))
        with self.assertRaises(PublicArtifactError):
            validate_public_data({"api_key": "not-public"})
        with self.assertRaises(PublicArtifactError):
            validate_public_data({"source": fake_home_path})
        with self.assertRaises(PublicArtifactError):
            validate_public_data(
                {"endpoint": f"http://{fake_private_address}:8000"}
            )


class DashboardTests(unittest.TestCase):
    def test_dashboard_embeds_qualification_status(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            performance = root / "laguna-i4096-o64-c1-test.json"
            performance.write_text(
                json.dumps(
                    {
                        "model_id": "poolside/Laguna-S-2.1-NVFP4",
                        "profile": "interactive",
                        "target_input_len": 4096,
                        "target_output_len": 64,
                        "max_concurrency": 1,
                        "num_prompts": 1,
                        "completed": 1,
                        "failed": 0,
                        "input_lens": [4096],
                        "output_lens": [64],
                        "total_input_tokens": 4096,
                        "ttfts": [1.0],
                        "mean_tpot_ms": 50,
                        "output_throughput": 20,
                        "total_token_throughput": 100,
                        "request_throughput": 1,
                    }
                ),
                encoding="utf-8",
            )
            qualifications = root / "qualifications"
            qualifications.mkdir()
            (qualifications / "native-tool-smoke.json").write_text(
                json.dumps(
                    {
                        "passed": True,
                        "passed_cases": 6,
                        "total_cases": 6,
                    }
                ),
                encoding="utf-8",
            )
            output = root / "dashboard.html"
            subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT_DIR / "generate-vllm-dashboard.py"),
                    "--output",
                    str(output),
                    "--qualification-dir",
                    str(qualifications),
                    str(performance),
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            html = output.read_text(encoding="utf-8")
            self.assertIn("Correctness qualification", html)
            self.assertIn("Native tools + replay", html)
            self.assertIn('"passed":true', html)


class ReleaseGateTests(unittest.TestCase):
    def test_marker_uses_relative_paths_and_allowlisted_summaries(self) -> None:
        module_path = SCRIPT_DIR / "review-release-gate.py"
        spec = importlib.util.spec_from_file_location("review_release_gate", module_path)
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        with tempfile.TemporaryDirectory() as temporary:
            result_dir = Path(temporary)
            sources = {
                "smoke": result_dir / "smoke-test.json",
                "native_tools": result_dir / "native-tool-smoke.json",
                "concurrent_correctness": (
                    result_dir / "concurrent-correctness/gate-summary.json"
                ),
                "long_context": result_dir / "long-context/gate-summary.json",
                "hermes": result_dir / "hermes/gate-summary.json",
                "evalplus": result_dir / "evalplus/gate-summary.json",
            }
            summaries = {
                "smoke": {"passed": True},
                "native_tools": {
                    "passed": True,
                    "passed_cases": 6,
                    "total_cases": 6,
                },
                "concurrent_correctness": {
                    "passed": True,
                    "passed_pairs": 4,
                    "total_pairs": 4,
                },
                "long_context": {
                    "passed": True,
                    "passed_cases": 1,
                    "total_cases": 1,
                },
                "hermes": {
                    "passed": True,
                    "metrics": {"overall_median_decode_c1": 20.0},
                    "thresholds": {"overall_median_decode_c1": 15.0},
                },
                "evalplus": {
                    "passed": True,
                    "total_tasks": 164,
                    "base_pass_at_1": 0.9,
                    "humaneval_plus_pass_at_1": 0.85,
                    "thresholds": {
                        "base_pass_at_1": 0.85,
                        "humaneval_plus_pass_at_1": 0.8,
                    },
                },
            }
            for name, path in sources.items():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(summaries[name]), encoding="utf-8")

            module.RESULT_DIR = result_dir
            module.SOURCES = sources
            module.MARKER = result_dir / "READY_FOR_TAILNET"
            module.main()

            marker = json.loads(module.MARKER.read_text(encoding="utf-8"))
            self.assertEqual(
                marker["required_results"]["long_context"],
                "long-context/gate-summary.json",
            )
            validate_public_data(marker)


if __name__ == "__main__":
    unittest.main()
