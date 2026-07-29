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
prefill-throughput and token-generation graphs.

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
