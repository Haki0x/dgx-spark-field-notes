# Laguna S 2.1 DGX Spark runbook

Status: pinned service is running and healthy on `127.0.0.1:8000`; strict
thinking-off, request-validation, template-history, authentication, model,
chat, and native-tool smoke checks pass. The full pre-exposure benchmark gate
and tailnet publication remain pending.

This runbook will contain the final reproducible build, start, stop, health
check, remote-client, upgrade, and rollback procedures after the deployment
files and live endpoint have been verified.

## Intended service contract

- Model: `poolside/Laguna-S-2.1-NVFP4`
- Target revision: `07614121b31898586430f189d27a25a0be310843`
- Draft: `poolside/Laguna-S-2.1-DFlash-NVFP4`
- Draft revision: `723794750422b3efbf3a7b3af76dffb4ba035943`
- Runtime: pinned vLLM/FlashInfer container from the audited recipe
- Reasoning policy: dedicated thinking-off lane; caller re-enable attempts are
  rejected
- API shape: OpenAI-compatible `/v1`
- Network exposure: Spark Tailscale IPv4 only
- Authentication: Bearer API key

Do not treat planned commands in this document as verified until the status is
updated after a successful live smoke test.

## Safety gate

The first launch binds only to `127.0.0.1:8000`. Tailnet publication is a
separate action and is blocked until the benchmark release marker exists:

`models/lagunalab2.1/deploy/bench-results/READY_FOR_TAILNET`

## Prepared paths

- Active configuration and deployment:
  `models/lagunalab2.1`
- Clean upstream reference clone:
  `$HOME/laguna-s21-lab`
- Target model:
  `$MODEL_ROOT/poolside--Laguna-S-2.1-NVFP4-0761412`
- DFlash model:
  `$MODEL_ROOT/poolside--Laguna-S-2.1-DFlash-NVFP4`
- Persistent FlashInfer cache:
  `$FLASHINFER_CACHE_ROOT`
- API key:
  `models/lagunalab2.1/deploy/secrets/vllm_api_key`

## Docker access

Docker access is active for the current user. The image was rebuilt and the
service recreated successfully on 2026-07-29.

## Localhost lifecycle

```bash
cd models/lagunalab2.1/deploy
./service.sh install
./service.sh logs
```

The service initially publishes only on `127.0.0.1:8000`. First startup is
expected to spend roughly 10–15 minutes loading weights, compiling FlashInfer
kernels, and capturing CUDA graphs.

The verified image from the 2026-07-29 hardening run is
`sha256:816fc16bcd1f74a37a5c7436b59290708b1365fbfafdfacff853473e553059e1`.
Check current state with:

```bash
./service.sh status
./smoke-test.sh
```

## Request and reasoning policy

The deployment-owned middleware and chat template enforce these rules:

- unknown top-level Chat Completions fields return HTTP 400;
- unknown `chat_template_kwargs` return HTTP 400;
- `enable_thinking=true`, `preserve_thinking=true`, non-`none`
  `reasoning_effort`, thinking-token budgets, and per-request chat templates
  are rejected on generation requests;
- Responses API reasoning configuration is rejected;
- empty prior-turn reasoning is omitted rather than rendered as
  `<think></think>`;
- real prior reasoning remains renderable under both `reasoning` and
  `reasoning_content`;
- render-only requests may inspect the thinking-mode template without
  generating tokens.

The live engine selected the native `FLASHINFER_CUTLASS` NVFP4 MoE backend.
This is the runtime tell required to rule out a quantization-label-only
conclusion.

## Required pre-exposure benchmarks

```bash
cd models/lagunalab2.1/deploy
./benchmarks/run-all-required.sh
```

This runs:

1. authentication/model/thinking-off smoke;
2. native Poolside tool parsing and two-turn tool-result replay;
3. mixed-length concurrent request isolation;
4. generated 32K-token semantic fact recall;
5. the same-GB10 Hermes serving protocol;
6. all 164 HumanEval+ tasks, with generated code executed inside a
   network-disabled restricted container.

Only a complete pass creates
`bench-results/READY_FOR_TAILNET`.

## Tailnet publication

After reviewing benchmark results:

```bash
./service.sh expose-tailnet
```

This recreates the port mapping on the Spark's Tailscale IPv4 address. It does
not publish on the LAN address or `0.0.0.0`.
