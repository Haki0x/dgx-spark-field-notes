# Tailscale-only Laguna deployment

This local deployment layer keeps the upstream GB10 performance recipe while
adding:

- the base-image digest recorded by upstream;
- a hard thinking-off policy for generation requests;
- strict top-level chat-field and chat-template-kwarg validation;
- a deployment-owned template that omits empty thinking-history blocks;
- fail-closed Bearer API authentication;
- publication only on the Spark's Tailscale IPv4 address;
- a persistent FlashInfer JIT cache;
- pinned Hugging Face revisions and byte-count verification.

## Prepare

```bash
cd models/lagunalab2.1/deploy
./bootstrap-user-tools.sh
./download-models.sh
./generate-api-key.sh
```

The current user must have Docker access. On a stock DGX Spark, run this once
interactively:

```bash
sudo usermod -aG docker "$USER"
```

Then sign out and back in before continuing.

## Build and start

```bash
cd models/lagunalab2.1/deploy
./service.sh install
./service.sh logs
```

The first start can take 10 to 15 minutes. In another terminal:

```bash
./smoke-test.sh
```

## Benchmark before network publication

`./service.sh install` binds the service to `127.0.0.1` only. Run and review
the pre-exposure benchmarks before creating the benchmark release marker.
Tailnet publication fails closed while
`deploy/bench-results/READY_FOR_TAILNET` is absent.

For ad hoc serving-performance measurements, use the parameterized vLLM
runner:

```bash
./benchmarks/run-vllm-serve.sh \
  --input-lens 512,4096,16384,65536 \
  --output-len 128 \
  --requests 5 \
  --concurrency 1
```

To measure scheduler scaling under the default interactive profile:

```bash
./benchmarks/run-vllm-serve.sh \
  --input-len 4096 \
  --output-len 256 \
  --requests 32 \
  --concurrencies 1,2,4,8
```

Run `./benchmarks/run-vllm-serve.sh --help` for context accounting, natural-EOS,
request-rate, output-directory, and additional examples. JSON results and
console logs are written under `deploy/bench-results/vllm-serve/`. After the
last test cell, the runner also creates a standalone HTML dashboard with
prefill-throughput and token-generation graphs. When qualification summaries
exist, the dashboard also shows authentication, tools and tool-result replay,
concurrent isolation, long-context recall, Hermes, and HumanEval+ as
independent status cards.
After the full required suite passes, `dashboard-latest.html` is regenerated
from the available serving JSON files so it includes the final HumanEval+ and
release-gate state.

The required pre-exposure command includes a generated 32K-token semantic
recall case and an eight-request mixed-length isolation wave. For a deeper
long-context sweep:

```bash
python3 ./benchmarks/long_context_smoke.py \
  --targets 32768,131072,240000 \
  --output ./bench-results/long-context/depth-summary.json
```

For a comparable cold-prefill and generation-throughput sweep using the
OpenAI-compatible runner from
[llm_context_benchmarks](https://github.com/ivanfioravanti/llm_context_benchmarks):

```bash
./benchmarks/run-openai-context-benchmark.sh
```

The runner pins upstream commit
`622aabc424ac9783f18c7db8621f8422d20250a7`, defaults to 0.5K through 128K
contexts, and disables the upstream batch sweep because concurrent isolation is
already covered separately. It runs from a temporary checkout and retains only
the CSV, chart, table, and X-post outputs. Host-derived labels and raw hardware
metadata are not retained.

After the benchmark results have been reviewed and the release marker has been
created:

```bash
./service.sh expose-tailnet
```

## Use from another tailnet machine

Copy the API key securely from
`deploy/secrets/vllm_api_key` to the client machine, then:

```bash
export LAGUNA_BASE_URL=http://dgx-spark:8000/v1
export LAGUNA_API_KEY='<secret copied securely from the Spark>'

curl -fsS \
  -H "Authorization: Bearer $LAGUNA_API_KEY" \
  -H 'Content-Type: application/json' \
  "$LAGUNA_BASE_URL/chat/completions" \
  -d '{
    "model": "poolside/Laguna-S-2.1-NVFP4",
    "messages": [{"role": "user", "content": "Hello from another machine"}],
    "max_tokens": 1024
  }' | jq .
```

Replace `dgx-spark` with the private-network hostname or address assigned to
the machine.

Requests do not need to include `chat_template_kwargs`. This is a dedicated
thinking-off lane: `enable_thinking=true`, `preserve_thinking=true`,
non-`none` `reasoning_effort`, and per-request chat templates are rejected
with HTTP 400. Unknown top-level chat fields and unknown
`chat_template_kwargs` are also rejected rather than silently ignored.

## Public result hygiene

Secrets, raw responses, generated code, logs, dashboards, parity captures, and
release markers are ignored by Git. Required summaries are checked before the
release marker is written and reject credential fields, user-specific paths,
and private network addresses. Public summaries intentionally omit hostnames,
usernames, absolute paths, environment dumps, and effective command lines.
