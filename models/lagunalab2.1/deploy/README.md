# Run Laguna S 2.1 on NVIDIA DGX Spark

This is the end-to-end operator guide for serving
`poolside/Laguna-S-2.1-NVFP4` with its DFlash draft on one DGX Spark. The
result is an authenticated OpenAI-compatible API that starts on loopback,
enforces a thinking-off contract, and cannot be published to Tailscale until
the required qualification suite passes.

## Prerequisites

### Hardware and capacity

- One NVIDIA DGX Spark: GB10, `aarch64`, 128 GB unified memory.
- At least **100 GB free storage** for approximately 74 GB of model weights,
  the runtime image, compiled-kernel caches, and benchmark artifacts.
- No other large inference backend running while Laguna loads or benchmarks.
  Unified memory is shared by the CPU and GPU; another model can make the
  whole host memory-constrained.

### Host software

- A current DGX OS installation with the NVIDIA driver and CUDA 13
  compatibility supplied for the Spark.
- Docker Engine, the Docker Compose plugin, and the NVIDIA container runtime.
- `git`, `curl`, `jq`, `openssl`, `python3`, and the Python `venv` module.
- Internet access to GitHub, Hugging Face, Docker Hub, PyPI, and
  `flashinfer.ai` during setup.
- Tailscale only if the API will be used from another tailnet device.

The model snapshots are public; the downloader does not require a Hugging Face
token.

Run this preflight on the Spark:

```bash
test "$(uname -m)" = "aarch64"
nvidia-smi
docker info
docker compose version
docker info --format '{{json .Runtimes}}' | jq -e 'has("nvidia")'

for command in git curl jq openssl python3; do
  command -v "$command"
done

python3 -m venv --help >/dev/null
df -h "$HOME"
free -h
```

If `docker info` returns a permission error, add the current user to the
Docker group once:

```bash
sudo usermod -aG docker "$USER"
```

Sign out and back in before continuing, or start a new group shell with
`newgrp docker`. Membership in the Docker group is effectively root-level
access to the host.

## 1. Clone the repository

```bash
git clone https://github.com/MovieMaker93/dgx-spark-field-notes.git
cd dgx-spark-field-notes/models/lagunalab2.1/deploy
```

All remaining commands in this guide run from the `deploy` directory unless
shown otherwise.

## 2. Install the download tools

```bash
./bootstrap-user-tools.sh
```

This creates an isolated user environment at
`$HOME/.local/share/laguna-s21/hf-tools` and installs the Hugging Face CLI with
Xet support. It does not modify the system Python environment.

## 3. Download and verify the pinned models

```bash
./download-models.sh
```

The script downloads immutable revisions to `${MODEL_ROOT:-$HOME/models/hf}`
and verifies the required files and safetensor byte totals:

- Laguna S 2.1 NVFP4:
  `07614121b31898586430f189d27a25a0be310843`,
  71,916,714,120 safetensor bytes.
- Laguna S 2.1 DFlash NVFP4:
  `723794750422b3efbf3a7b3af76dffb4ba035943`,
  2,229,962,896 safetensor bytes.

Set `MODEL_ROOT` before this command and every later lifecycle command if the
weights should live on a different volume:

```bash
export MODEL_ROOT=/mnt/fast-storage/models/hf
./download-models.sh
```

## 4. Create the API key

```bash
./generate-api-key.sh
```

The key is created with mode `0600` at:

```text
${XDG_CONFIG_HOME:-$HOME/.config}/laguna-s21/vllm_api_key
```

That path is deliberately outside the repository. To use another external
location, export `LAGUNA_API_KEY_FILE` before running the generator and all
service, smoke, benchmark, or doctor commands:

```bash
export LAGUNA_API_KEY_FILE=/secure/path/laguna_api_key
```

The generator never prints the key and never replaces an existing one.

## 5. Build and start the service

```bash
./service.sh install
```

`install` builds the pinned runtime image and starts the service on
`127.0.0.1:8000`. The first start usually needs 10–15 minutes after the build
to load weights, compile FlashInfer kernels, and capture CUDA graphs.

Follow startup logs with:

```bash
./service.sh logs
```

Pressing `Ctrl-C` stops log following, not the service. In another terminal,
check Compose state:

```bash
./service.sh status
```

The health status may remain `starting` during model initialization. A
completed generation—not an early HTTP response from `/v1/models`—is the
readiness test.

## 6. Prove the service is ready

```bash
./smoke-test.sh
```

The smoke test requires all of the following:

- unauthenticated access is rejected with HTTP 401;
- authenticated model discovery returns the pinned served name;
- a real chat completion returns content;
- reasoning output is absent by default;
- invented request fields and template kwargs return HTTP 400;
- attempts to re-enable thinking return HTTP 400;
- empty reasoning shells are not inserted into multi-turn history.

For a small manual request without placing the key in the process command
line:

```bash
KEY_FILE="${LAGUNA_API_KEY_FILE:-${XDG_CONFIG_HOME:-$HOME/.config}/laguna-s21/vllm_api_key}"

curl -fsS \
  --config <(printf 'header = "Authorization: Bearer %s"\n' "$(<"$KEY_FILE")") \
  -H 'Content-Type: application/json' \
  http://127.0.0.1:8000/v1/chat/completions \
  -d '{
    "model": "poolside/Laguna-S-2.1-NVFP4",
    "messages": [{"role": "user", "content": "Reply with exactly: LAGUNA_READY"}],
    "temperature": 0,
    "max_tokens": 64
  }' | jq .
```

This is a dedicated thinking-off lane. Requests do not need
`chat_template_kwargs`; `enable_thinking=true`, `preserve_thinking=true`,
non-`none` `reasoning_effort`, thinking-token budgets, and per-request chat
templates are intentionally rejected.

## Lifecycle commands

| Command | Effect |
| --- | --- |
| `./service.sh status` | Show Compose and health state |
| `./service.sh logs` | Follow the last 200 log lines |
| `./service.sh build` | Rebuild the image without starting it |
| `./service.sh up` | Start an already-built image on loopback |
| `./service.sh install` | Rebuild, then start on loopback |
| `./service.sh restart` | Restart the current container |
| `./service.sh down` | Remove the container; keep weights and caches |
| `./service.sh expose-tailnet` | Bind to Tailscale after qualification |

The default profile is `interactive` with at most eight active sequences. For
the higher-concurrency profile:

```bash
SERVE_PROFILE=production ./service.sh install
```

Always record the selected profile with benchmark results.

## Run the required benchmark gate

Install the pinned benchmark client once:

```bash
./bootstrap-benchmark-tools.sh
```

Then run the complete release gate:

```bash
./benchmarks/run-all-required.sh
```

This is intentionally a long-running qualification, not a quick smoke test. It
runs these independent stages:

1. authenticated API, request-policy, and thinking-off smoke checks;
2. six native Poolside tool cases, including tool-result replay;
3. eight mixed-length concurrent requests with streaming/non-streaming pairs;
4. generated approximately 32K-token semantic recall;
5. the same-GB10 Hermes serving protocol;
6. all 164 HumanEval+ tasks, with generated code executed in a
   network-disabled, read-only, capability-dropped arm64 container.

The required thresholds are:

| Gate | Required result |
| --- | --- |
| API, tools, concurrency, recall | Every case passes |
| Hermes overall median | At least 15 generated tok/s |
| Hermes code median | At least 30 generated tok/s |
| Hermes prose median | At least 12 generated tok/s |
| HumanEval pass@1 | At least 0.85 over all 164 tasks |
| HumanEval+ pass@1 | At least 0.80 over all 164 tasks |

Generated evidence is written below `bench-results/` and remains ignored by
Git. If every required summary exists, passes its threshold, and passes the
public-artifact validator, the review step creates:

```text
bench-results/READY_FOR_TAILNET
```

The marker contains relative result paths only. Inspect the compact JSON
summaries and `bench-results/vllm-serve/dashboard-latest.html` before exposing
the service.

### Run or repeat one benchmark stage

```bash
./smoke-test.sh
python3 ./benchmarks/native_tool_smoke.py
python3 ./benchmarks/concurrent_correctness.py
python3 ./benchmarks/long_context_smoke.py
./benchmarks/run-hermes-quick.sh
./benchmarks/run-evalplus-humaneval.sh
python3 ./benchmarks/review-release-gate.py
```

Re-running a stage replaces or adds generated evidence but does not publish
anything.

### Optional performance and context benchmarks

Measure single-stream and scheduler scaling with vLLM’s serving benchmark:

```bash
./benchmarks/run-vllm-serve.sh \
  --input-lens 512,4096,16384,65536 \
  --output-len 128 \
  --requests 5 \
  --concurrency 1

./benchmarks/run-vllm-serve.sh \
  --input-len 4096 \
  --output-len 256 \
  --requests 32 \
  --concurrencies 1,2,4,8
```

Run `./benchmarks/run-vllm-serve.sh --help` for fixed-length versus natural
EOS, request-rate, context accounting, and output options. The runner produces
JSON, logs, and a standalone HTML dashboard.

For a cold-prefill sweep from 0.5K through 128K using the pinned
[llm_context_benchmarks](https://github.com/ivanfioravanti/llm_context_benchmarks)
runner:

```bash
./benchmarks/run-openai-context-benchmark.sh
```

For semantic recall at deeper prompt lengths:

```bash
python3 ./benchmarks/long_context_smoke.py \
  --targets 32768,131072,240000 \
  --output ./bench-results/long-context/depth-summary.json
```

## Run the serving-path doctor

When the endpoint behaves strangely—or before trusting a new benchmark—run:

```bash
./run-minefield-doctor.sh
```

The wrapper downloads a pinned, checksum-verified copy of
[`minefield_doctor.py`](https://github.com/Blackwellboy/model-serving-minefield/tree/main/doctor)
from the
[Model Serving Minefield](https://github.com/Blackwellboy/model-serving-minefield)
repository. It reads the external API key without placing it in the process
command line or environment, probes the loopback endpoint, compares the exact
pinned Hugging Face revision, and writes an ignored report to
`bench-results/minefield-report.json`.

The doctor is bounded and read-only, but its scope matters: it checks a subset
of serving traps around request validation, reasoning fields, templates,
history, tool parsing, and token ceilings. A reported **PROBLEM** is
actionable. **INCONCLUSIVE** and **COULD NOT CHECK** are not passes, and a run
with no problems does not validate CUDA, the selected quantization kernel,
unified-memory pressure, or benchmark methodology. Use the repository’s
[vLLM stack page](https://github.com/Blackwellboy/model-serving-minefield/blob/main/stacks/vllm.md)
and symptom registry for those cases.

## Publish to Tailscale

Keep the service on loopback until all required benchmarks pass. Set up
Tailscale first if necessary; NVIDIA maintains a
[DGX Spark Tailscale playbook](https://github.com/NVIDIA/dgx-spark-playbooks/tree/main/nvidia/tailscale).

Verify the Spark has a Tailscale IPv4 address:

```bash
tailscale status
tailscale ip -4
```

After reviewing the benchmark summaries:

```bash
./service.sh expose-tailnet
```

The command fails closed if the release marker is missing. It recreates the
port mapping on the first Spark Tailscale IPv4 only; it does not bind the LAN
address or `0.0.0.0`.

On the client, store the copied key outside any repository with mode `0600`,
then call `http://<spark-tailnet-name>:8000/v1`. Do not paste the key into a
README, shell transcript, issue, benchmark result, or client configuration
that will be committed.

## Troubleshooting

### Docker access is unavailable

```bash
docker info
id -nG
```

If `docker` is missing, repair the DGX OS Docker installation. If the command
exists but access is denied, add the user to the Docker group as shown in the
prerequisites, then start a fresh login session.

### The model download is missing, incomplete, or fails byte verification

```bash
df -h "${MODEL_ROOT:-$HOME/models/hf}"
./bootstrap-user-tools.sh
./download-models.sh
```

Confirm outbound Hugging Face access and free space. If a snapshot is corrupt,
move that snapshot directory aside rather than editing individual shards, then
rerun the pinned downloader. Do not change the revisions or expected byte
totals to make a failed verification pass.

### The container exits or stays unhealthy

```bash
./service.sh status
./service.sh logs
docker ps -a
free -h
```

Look for the first `HERMES_LAUNCH_REJECTED` message. It names missing weights,
an unreadable key, an invalid profile, a missing template, or a FlashInfer
failure. Stop other large model servers before retrying; running two heavy
backends on the Spark can exhaust unified memory.

If logs show normal weight loading, kernel compilation, or CUDA graph capture,
wait. `/v1/models` can answer before generation is ready; use
`./smoke-test.sh` as the readiness check.

### Port 8000 is already in use

```bash
ss -ltnp | grep ':8000'
docker ps --format 'table {{.Names}}\t{{.Ports}}'
```

Stop the conflicting service or change its port. This recipe and its benchmark
scripts intentionally assume Laguna is on port 8000.

### Authentication returns HTTP 401

Confirm that every command uses the same external file:

```bash
KEY_FILE="${LAGUNA_API_KEY_FILE:-${XDG_CONFIG_HOME:-$HOME/.config}/laguna-s21/vllm_api_key}"
stat -c '%a %s %n' "$KEY_FILE"
```

Expected permissions are `600` and the generated file is 65 bytes including
its newline. Do not generate a second key while the service is running. For a
planned rotation, stop the service, move the old key to a protected backup
outside the repository, run `./generate-api-key.sh`, and start the service
again; update clients through a secure channel.

### A request returns HTTP 400

Read the response body. Unknown fields, unknown `chat_template_kwargs`,
thinking re-enable attempts, reasoning effort, and per-request templates are
rejected by design. Remove those fields for the thinking-off lane. If a normal
OpenAI Chat Completions request is rejected, run the smoke test and the
Minefield doctor.

### Tool calls appear as prose, content is empty, or multi-turn behavior drifts

```bash
python3 ./benchmarks/native_tool_smoke.py
./run-minefield-doctor.sh
```

Inspect the doctor’s PROBLEMS, INCONCLUSIVE items, and coverage summary. Use
the linked Minefield trap entry to confirm the mechanism before changing
parsers or templates.

### EvalPlus is missing or the code benchmark fails

```bash
./bootstrap-benchmark-tools.sh
./benchmarks/run-evalplus-humaneval.sh
```

The first evaluation also builds the pinned arm64 sandbox image. Generated
programs are untrusted; keep evaluation in the provided network-disabled,
capability-dropped container.

### Performance is unexpectedly low

Confirm the selected profile and kernel path in startup logs:

```bash
KEY_FILE="${XDG_CONFIG_HOME:-$HOME/.config}/laguna-s21/vllm_api_key"
LAGUNA_API_KEY_FILE="${LAGUNA_API_KEY_FILE:-$KEY_FILE}" \
  docker compose -f compose.yaml logs laguna \
  | grep -E 'HERMES_EFFECTIVE_PROFILE|FLASHINFER_CUTLASS|moe_backend'
```

Then rerun one small serving cell and the doctor:

```bash
./benchmarks/run-vllm-serve.sh \
  --input-len 4096 --output-len 256 --requests 5 --concurrency 1
./run-minefield-doctor.sh
```

A checkpoint marked NVFP4 is not proof that the intended native NVFP4 backend
loaded. Also check host memory pressure, thermal state, power, and competing
containers; those are outside the endpoint doctor’s scope.

## Secret and artifact hygiene

- The API key and model weights are outside the clone.
- `bench-results/` contains ignored raw evidence and the local release marker.
- Never commit `.env` files, raw responses, generated code, logs, dashboards,
  private addresses, usernames, home paths, or environment dumps.
- Run Gitleaks against the full history before publishing sensitive changes;
  CI performs this scan on every push and pull request.
- If a credential is ever exposed, rotate it immediately. History cleanup does
  not make a leaked credential safe again.
