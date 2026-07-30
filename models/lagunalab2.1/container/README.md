# Laguna S 2.1 NVFP4 + DFlash container

This directory builds the pinned vLLM/FlashInfer runtime used by the
[DGX Spark deployment guide](../deploy/README.md). Most operators should use
the Compose workflow in `../deploy`; this page documents the image contract
for auditing or manual execution.

The image contains the runtime, strict request middleware, and deployment-owned
chat template. Model weights and credentials are mounted at runtime and are
never copied into the image.

## Serving profiles

| Profile | DFlash K | Maximum sequences | Intended use |
| --- | ---: | ---: | --- |
| `interactive` | 7 | 8 | Default Compose profile; lower scheduler pressure |
| `production` | 7 | 32 | Higher, validated concurrency |

Both profiles use:

- 262,144-token maximum context;
- 12 GiB FP8 KV-cache reservation;
- prefix caching and chunked prefill;
- 8,192 maximum batched tokens;
- FlashInfer attention;
- `temperature=0.7`, `top_p=0.95`, and `top_k=20` generation defaults;
- native `poolside_v1` reasoning and tool parsers.

See [`VERSIONS.md`](VERSIONS.md) for the base-image digest, FlashInfer pins,
wheel hashes, target revision, and draft revision.

## Quantization path

The server does not force a `--quantization` value. vLLM reads the
checkpoint’s `compressed-tensors` configuration:

- the 256 routed experts’ `gate_proj`, `up_proj`, and `down_proj` weights and
  input activations use expert-only W4A4 NVFP4 with group size 16 and FP8
  scales;
- attention projections, the shared expert, router/gates, first dense MLP
  layer, and `lm_head` remain BF16;
- the KV cache is configured separately as FP8.

The startup log must select the native `FLASHINFER_CUTLASS` NVFP4 MoE backend.
The checkpoint label is not enough to establish the runtime kernel path.

## Build manually

From this directory:

```bash
docker build --pull --no-cache \
  -t laguna-s21-nvfp4:thinking-off .
```

The build fails if the pinned FlashInfer packages cannot be installed or their
versions do not match.

## Run manually

The Compose path is safer and includes health checks. For an equivalent manual
loopback launch:

```bash
MODEL_ROOT="${MODEL_ROOT:-$HOME/models/hf}"
FLASHINFER_CACHE_ROOT="${FLASHINFER_CACHE_ROOT:-$HOME/models/flashinfer-cache}"
KEY_FILE="${LAGUNA_API_KEY_FILE:-${XDG_CONFIG_HOME:-$HOME/.config}/laguna-s21/vllm_api_key}"

test -f "$MODEL_ROOT/poolside--Laguna-S-2.1-NVFP4-0761412/config.json"
test -f "$MODEL_ROOT/poolside--Laguna-S-2.1-DFlash-NVFP4/config.json"
test -s "$KEY_FILE"
mkdir -p "$FLASHINFER_CACHE_ROOT"

docker run --rm --name laguna-s21 \
  --gpus all \
  --ipc=host \
  --shm-size 32g \
  --ulimit memlock=-1 \
  --ulimit stack=67108864 \
  -e HOST=0.0.0.0 \
  -e PORT=8000 \
  -e SERVE_PROFILE=interactive \
  -e ENABLE_THINKING=false \
  -e REQUIRE_API_KEY=1 \
  -e VLLM_API_KEY_FILE=/run/secrets/vllm_api_key \
  -v "$MODEL_ROOT:/models/hf:ro" \
  -v "$FLASHINFER_CACHE_ROOT:/root/.cache/flashinfer" \
  -v "$KEY_FILE:/run/secrets/vllm_api_key:ro" \
  -p 127.0.0.1:8000:8000 \
  laguna-s21-nvfp4:thinking-off
```

The first start normally takes 10–15 minutes. Persisting the FlashInfer cache
avoids recompiling every kernel on later starts.

## Fail-closed launch contract

The entrypoint refuses to serve when:

- the target or DFlash snapshot is missing;
- the API key file is absent or unreadable;
- `SERVE_PROFILE` or `ENABLE_THINKING` is invalid;
- the local chat template or request middleware is missing;
- FlashInfer cannot be imported.

Generation requests cannot override the thinking-off policy through
`chat_template_kwargs`, `reasoning_effort`, thinking-token budgets, or a
per-request chat template. Unknown top-level chat fields and unknown template
kwargs return HTTP 400. Empty prior-turn reasoning is omitted, while actual
marked reasoning remains renderable for history validation.

The entrypoint prints the effective vLLM command line but never prints the
Bearer key.

## License

The original serving recipe and benchmark scripts are MIT. vLLM and
FlashInfer are Apache-2.0. Model weights remain under Poolside’s OpenMDW-1.1
terms and are not redistributed by this image or repository.
