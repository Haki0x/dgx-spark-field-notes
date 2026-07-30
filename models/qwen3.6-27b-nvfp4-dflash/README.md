# Qwen3.6 27B NVFP4 + DFlash on DGX Spark

This directory is the reproducible DGX Spark experiment for
`nvidia/Qwen3.6-27B-NVFP4` with the
`z-lab/Qwen3.6-27B-DFlash` speculative drafter.

It is derived from the MiaAI-Lab DGX Spark wrapper at commit
`fffeea0ee03fdbaaf74fb24c328bf40e71921128`:

<https://github.com/MiaAI-Lab/Qwen3.6-27B-NVFP4-DFlash-DGX-Spark/tree/fffeea0ee03fdbaaf74fb24c328bf40e71921128>

The measured baseline uses byte-identical copies of upstream `start.sh`,
`stop.sh`, and `chat_template.jinja` from that commit. This is intentional:
first establish the author's exact service behavior and measurements, then
polish the recipe only if the baseline needs it.

The separate `container/` and `deploy/` directories contain an unmeasured
hardened derivative with immutable inputs, local read-only weights, a
non-privileged container, localhost binding, and Bearer authentication. Do not
mix its settings or results with the exact-upstream baseline.

## Layout

- `start.sh`, `stop.sh`, `chat_template.jinja`: exact upstream service baseline.
- `container/` and `deploy/`: optional hardened derivative plus benchmark
  runners; not the baseline service.
- `bench/`: same-host serving benchmark protocol used for Laguna.
- `results/`: curated benchmark snapshot; generated raw evidence stays ignored.

## Pinned inputs

| Component | Revision |
| --- | --- |
| Upstream recipe | `fffeea0ee03fdbaaf74fb24c328bf40e71921128` |
| Target model | `nvidia/Qwen3.6-27B-NVFP4` |
| Target revision | `0893e1606ff3d5f97a441f405d5fc541a6bdf404` |
| DFlash draft | `z-lab/Qwen3.6-27B-DFlash` |
| Draft revision | `0919688658996800f86b895034249700e9481106` |
| Runtime | See `container/VERSIONS.md` |

The NVIDIA checkpoint is a 27B dense hybrid-attention model. Its ModelOpt
configuration uses FP8 on attention projections and grouped W4A16 NVFP4 on
MLP projections; the recipe separately uses a BF16 KV cache. The server runs
in text mode for this qualification. The checkpoint itself supports image and
video inputs, but multimodal behavior is outside this experiment's scope.

## Exact upstream baseline

The upstream script uses host networking, `--privileged`, no API
authentication, a moving `nightly-aarch64` tag, and a cache below this model
directory. Keep port 8888 private while it is running.

```bash
cd models/qwen3.6-27b-nvfp4-dflash
./start.sh
```

`start.sh` pulls the upstream image tag, downloads both models through its
local Hugging Face cache, waits for `/v1/models`, and preserves logs in
`.vllm.log`. Stop it with `./stop.sh`.

Run the qualification suite only after the health check passes:

```bash
cd deploy
QWEN36_SERVICE_LANE=exact-upstream ./benchmarks/run-all-required.sh
```

See the [deployment guide](deploy/README.md) for the exact API examples and the
[results snapshot](results/README.md) for measurements made on this machine.

## Scope and caveats

- DFlash is lossless speculative decoding: accepted draft tokens are verified
  by the target model. Performance still depends on prompt shape and draft
  acceptance.
- Benchmarks are one-machine observations, not cross-model rankings.
- The exact service uses upstream's custom template and thinking-on defaults.
  Capability and Hermes requests explicitly disable thinking where supported;
  the generic EvalPlus client relies on the reasoning parser to keep generated
  code separate.
- Raw responses, generated programs, logs, credentials, local paths, and
  runtime caches are not public result artifacts.

## Licenses

The NVIDIA target checkpoint is Apache-2.0 and the z-lab DFlash checkpoint is
MIT. vLLM is Apache-2.0. This repository does not redistribute model weights.
