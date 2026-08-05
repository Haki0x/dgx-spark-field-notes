# DeepSeek V4 Flash on DGX Spark

This directory is the reproducible DGX Spark experiment for
`deepseek-v4-flash-0731` served by the MiaAI-Lab DwarfStar 4 (ds4) recipe.

It is derived from the MiaAI-Lab DGX Spark wrapper at commit
`8670ba25f42979c7d5b500dc425ff23d5da92f3b`:

<https://github.com/MiaAI-Lab/DeepSeek-v4-Flash-One-DGX-Spark/tree/8670ba25f42979c7d5b500dc425ff23d5da92f3b>

The measured baseline uses byte-identical copies of upstream `start.sh` and
`stop.sh` from that commit. This is intentional: first establish the author's
exact service behavior and measurements, then polish the recipe only if the
baseline needs it.

This path is **not** vLLM. The scripts wrap Entrpi's DGX Spark installer for
the DwarfStar 4 C/CUDA engine, which exposes an OpenAI-compatible `/v1` API.
vLLM cannot read this asymmetric GGUF weight set.

Lineage:

- [antirez/ds4](https://github.com/antirez/ds4) — original DwarfStar 4 engine
- [Entrpi/ds4-on-spark](https://github.com/Entrpi/ds4-on-spark) — Spark
  installer that `start.sh` fetches
- [Entrpi/ds4 (batched-serving)](https://github.com/Entrpi/ds4/tree/batched-serving)
  — DGX-Spark-optimized CUDA fork used by the installer

Companion narrative: blog post `deepseek-v4-flash-on-a-single-dgx-spark`.

## Layout

- `start.sh`, `stop.sh`: exact upstream MiaAI-Lab service baseline.
- `results/`: curated benchmark snapshot; generated raw evidence stays ignored.

## Pinned inputs

| Component | Revision / value |
| --- | --- |
| Upstream recipe | `8670ba25f42979c7d5b500dc425ff23d5da92f3b` |
| Served model id | `deepseek-v4-flash-0731` |
| Installer source | `https://github.com/Entrpi/ds4-on-spark` (`install.sh` from `main`) |
| Default port | `8888` |
| Default context | `CTX=1000000` (~1M; KV ≈ 9.5 KiB/token) |
| Weights dir | `$DS4_GGUF_DIR` (default `~/gguf`, ~110 GiB GGUF set) |
| Source dir | `$DS4_SRC_DIR` (default `~/code/ds4`) |
| Server log | `~/ds4-server.log` |

`start.sh` re-fetches Entrpi's `install.sh` from `main` on each cold start.
That installer pin can move; the MiaAI wrapper scripts themselves are frozen
at the commit above. Re-check Entrpi tags if a later run diverges from these
measurements.

## Exact upstream baseline

```bash
cd models/deepseek-v4-flash
./start.sh
```

First run verifies the host, clones and builds the pinned ds4 fork, downloads
the ~110 GiB GGUF set, smoke-tests, installs `ds4-serve`, and starts the
server on `127.0.0.1:8888`. Later runs fast-forward the clone, skip weights
already on disk, and start the server. If `/v1/models` already answers on the
port, `start.sh` exits without touching the process.

Useful overrides (unchanged from upstream):

```bash
PORT=8889 ./start.sh            # different port
CTX=262144 ./start.sh           # smaller context budget
./start.sh --no-dspark          # plain continuous decode
./stop.sh                       # stop ds4-server and wait for the port
pkill -x ds4-server; ./start.sh # force a clean restart
```

Keep port 8888 private while it is running. The upstream recipe does not add
Bearer authentication.

Health check:

```bash
curl -s http://127.0.0.1:8888/v1/models | python3 -m json.tool
```

Context/batch qualification used for the published snapshot:

```bash
uv run openai-benchmark \
  --model deepseek-v4-flash-0731 \
  --base-url http://localhost:8888/v1 \
  --contexts 2,4,8,16,32,64,128,256
```

See [`results/`](results/README.md) for the curated numbers, including the
AtomicChat GGUF side comparison run on the same host.

## What was measured

On one DGX Spark (`aarch64`, 121.6 GB RAM, 20 CPU cores):

| Check | Result |
| --- | ---: |
| Peak single-stream gen | 29.4 tok/s at 16k context |
| Typical short-context band (2k–32k) | ~23–29 tok/s |
| 128k generation | 24.9 tok/s |
| 256k generation | 19.0 tok/s |
| Batch-8 aggregate gen | 28.7 tok/s |
| 1M context | Recipe default; held without OOM in operator testing (not throughput-benchmarked) |

AtomicChat `AD-IQ2_M` on the same machine was subjectively higher quality but
too slow for the intended agent loop (~15.7 tok/s at 2k, ~10.1 tok/s at 256k).

## Scope and caveats

- Benchmarks are one-machine observations, not cross-model rankings.
- Throughput evidence stops at 256k; the 1M `CTX` default is a stability
  claim from operator testing, not a published tok/s figure.
- Older Sanfilippo ds4 builds peaked near ~15 tok/s at 128k; these figures
  are for the Entrpi / MiaAI-Lab Spark path.
- Preferred remote exposure matches Laguna: Tailscale private network, not
  LAN-wide or public bind.
- Raw responses, logs, credentials, local paths, weights, and runtime caches
  are not public result artifacts.

## Licenses

DwarfStar 4 / ds4 is MIT-licensed upstream. This repository does not
redistribute model weights. Confirm AtomicChat GGUF license terms on the
Hugging Face model card before redistribution.
