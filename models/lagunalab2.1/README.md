# Laguna S 2.1 on NVIDIA DGX Spark

This directory turns `poolside/Laguna-S-2.1-NVFP4` and its matching DFlash
draft into a reproducible, authenticated OpenAI-compatible service on one
NVIDIA DGX Spark.

The recipe keeps the high-performance GB10 configuration from
[Blackwellboy/laguna-s21-lab](https://github.com/Blackwellboy/laguna-s21-lab/tree/4507826d7bc403684bb9da0850a49ebfc7f4d966/container)
while adding immutable model/runtime pins, a loopback-first deployment, strict
request validation, a hard thinking-off lane, external credential storage,
and a benchmark gate before private-network exposure.

## Quick start

```bash
cd models/lagunalab2.1/deploy
./bootstrap-user-tools.sh
./download-models.sh
./generate-api-key.sh
./service.sh install
./smoke-test.sh
```

Start with the complete
[DGX Spark deployment guide](deploy/README.md). It includes:

- hardware, software, storage, and network prerequisites;
- model download and integrity checks;
- build, startup, health, and API examples;
- the required and optional benchmark commands;
- Tailscale-only publication;
- symptom-based troubleshooting with the
  [Model Serving Minefield doctor](https://github.com/Blackwellboy/model-serving-minefield).

## Pinned serving contract

| Component | Pin or policy |
| --- | --- |
| Target | `poolside/Laguna-S-2.1-NVFP4` |
| Target revision | `07614121b31898586430f189d27a25a0be310843` |
| Draft | `poolside/Laguna-S-2.1-DFlash-NVFP4` |
| Draft revision | `723794750422b3efbf3a7b3af76dffb4ba035943` |
| Runtime pins | [`container/VERSIONS.md`](container/VERSIONS.md) |
| API | OpenAI-compatible `/v1`, Bearer-authenticated |
| Default network | `127.0.0.1:8000` |
| Remote network | Spark Tailscale IPv4 only, after the benchmark gate |
| Serving profile | `interactive`: K=7, 8 sequences, 262,144 context |
| Reasoning policy | Thinking disabled; re-enable requests return HTTP 400 |

The checkpoint’s `compressed-tensors` configuration quantizes routed-expert
MLP weights and activations through the NVFP4 path while other components
remain in higher precision. The runtime must report the
`FLASHINFER_CUTLASS` NVFP4 MoE backend; a checkpoint label alone does not prove
that the intended kernel path was selected.

## What is tested

The required release gate checks authentication and model identity, strict
request fields, thinking policy, native tool calls, tool-result replay,
mixed-length concurrent isolation, generated 32K semantic recall, the
same-host Hermes serving protocol, and all 164 HumanEval+ tasks in a restricted
container.

Optional runners add configurable vLLM serving load, cold-prefill context
throughput, and semantic recall out to the configured context limit. See the
[benchmark plan](BENCHMARK_PLAN.md) and
[curated result snapshot](results/README.md).

“Hermes” is the upstream author’s name for the performance protocol. This
service uses the Poolside Laguna chat template and native `poolside_v1`
reasoning/tool parsers; it does not serve a Nous-Hermes model.

## Layout

| Path | Purpose |
| --- | --- |
| [`container/`](container/) | Pinned image, strict middleware, chat template, and launch profiles |
| [`deploy/`](deploy/) | Setup, lifecycle, credential generation, diagnostics, and benchmark runners |
| [`bench/`](bench/) | Authenticated Hermes harness and arm64 EvalPlus evaluator |
| [`results/`](results/) | Curated charts, dashboard, CSV, and compact public summary |
| [`BENCHMARK_PLAN.md`](BENCHMARK_PLAN.md) | Gate definitions, thresholds, and methodology |
| [`laguna-s21-install-log.md`](laguna-s21-install-log.md) | Auditable build and qualification record |

Credentials, weights, caches, raw responses, generated programs, and local
runtime evidence are not repository artifacts. The API key defaults to
`${XDG_CONFIG_HOME:-$HOME/.config}/laguna-s21/vllm_api_key`, outside the clone.
