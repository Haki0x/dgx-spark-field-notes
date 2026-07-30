# Laguna S 2.1 DGX Spark runbook

Qualification status: the pinned interactive deployment completed its full
installation gate on 2026-07-30. Authentication, strict thinking-off policy,
native tools, concurrent isolation, long-context recall, Hermes serving, and
HumanEval+ passed. The current container state may vary; use the checks below
rather than assuming the service is running.

New installations should follow the complete
[DGX Spark getting-started guide](deploy/README.md). This page is the compact
day-two operations reference.

## Service contract

| Item | Value |
| --- | --- |
| Model | `poolside/Laguna-S-2.1-NVFP4` |
| Model revision | `07614121b31898586430f189d27a25a0be310843` |
| DFlash revision | `723794750422b3efbf3a7b3af76dffb4ba035943` |
| API | OpenAI-compatible `/v1`, Bearer-authenticated |
| Local endpoint | `http://127.0.0.1:8000/v1` |
| Reasoning | Dedicated thinking-off lane; caller overrides rejected |
| Default profile | `interactive`, DFlash K=7, maximum 8 sequences |
| Remote exposure | Spark Tailscale IPv4 only, after qualification |

## Operator paths

- Configuration: `models/lagunalab2.1`
- Target weights:
  `${MODEL_ROOT:-$HOME/models/hf}/poolside--Laguna-S-2.1-NVFP4-0761412`
- DFlash weights:
  `${MODEL_ROOT:-$HOME/models/hf}/poolside--Laguna-S-2.1-DFlash-NVFP4`
- FlashInfer cache:
  `${FLASHINFER_CACHE_ROOT:-$HOME/models/flashinfer-cache}`
- API key:
  `${LAGUNA_API_KEY_FILE:-${XDG_CONFIG_HOME:-$HOME/.config}/laguna-s21/vllm_api_key}`
- Generated evidence:
  `models/lagunalab2.1/deploy/bench-results`

The key, weights, and caches are outside the repository. Generated evidence is
inside an ignored directory.

## Start and verify

```bash
cd models/lagunalab2.1/deploy
./service.sh up
./service.sh status
./service.sh logs
```

After startup completes:

```bash
./smoke-test.sh
```

Do not use `/v1/models` alone as a readiness probe. A small completed
generation is the first proof that weights and kernels are ready.

## Stop, restart, and rebuild

```bash
./service.sh restart
./service.sh down
./service.sh build
./service.sh install
```

`install` rebuilds without cache and recreates the service on loopback.
Weights and compiled caches remain on the host after `down`.

## Required qualification

```bash
./bootstrap-benchmark-tools.sh
./benchmarks/run-all-required.sh
```

Only a complete pass creates
`bench-results/READY_FOR_TAILNET`. Review the JSON summaries and latest HTML
dashboard before publication.

## Endpoint diagnostics

```bash
./run-minefield-doctor.sh
```

This runs the pinned, checksum-verified thinking-stack preflight from
[Blackwellboy/model-serving-minefield](https://github.com/Blackwellboy/model-serving-minefield).
Treat PROBLEMS as actionable, and do not treat INCONCLUSIVE or COULD NOT CHECK
as clean. The doctor does not verify the CUDA toolchain, quantization backend,
memory pressure, or benchmark design.

## Tailnet publication

```bash
tailscale ip -4
./service.sh expose-tailnet
```

Publication fails if the benchmark marker is absent or no Tailscale IPv4 is
available. The action binds only the Spark’s Tailscale address.

## Upgrade procedure

1. Keep the existing weights, key, and known-good image available.
2. Review changes to every image, wheel, model, and draft pin.
3. Update hashes and expected byte totals together with the pin change.
4. Build under a new image tag when comparing old and new runtimes.
5. Start on loopback and run the smoke test, Minefield doctor, and complete
   required qualification.
6. Publish only after reviewing the new summaries.

Never move a mutable tag into an existing result record.

## Rollback procedure

1. Run `./service.sh down`.
2. Restore the last known-good tracked configuration or image tag without
   changing the external key.
3. Run `./service.sh up`.
4. Require a completed `./smoke-test.sh` before returning traffic.
5. Re-run any benchmark stage affected by the failed change.

Do not use destructive Git commands to roll back a dirty worktree; preserve
unrelated operator changes.

## Incident checks

```bash
./service.sh status
./service.sh logs
docker ps -a
free -h
ss -ltnp | grep ':8000'
./run-minefield-doctor.sh
```

Start from the first launch rejection or error rather than the final health
timeout. The detailed symptom-to-fix table is in the
[troubleshooting guide](deploy/README.md#troubleshooting).
