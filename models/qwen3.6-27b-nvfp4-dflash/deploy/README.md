# Optional hardened Qwen3.6 DFlash deployment

This is an unmeasured hardened derivative. The benchmark baseline is the exact
upstream `../start.sh`, not this Compose service.

The derivative is authenticated and binds to `127.0.0.1:8888` by default.

## Prepare and start

```bash
cd models/qwen3.6-27b-nvfp4-dflash/deploy
./bootstrap-user-tools.sh
./download-models.sh
./generate-api-key.sh
./service.sh install
./service.sh logs
```

In another terminal:

```bash
./smoke-test.sh
```

Lifecycle commands are `build`, `up`, `install`, `down`, `restart`, `logs`,
and `status`.

## Call the API

```bash
KEY_FILE="${QWEN36_API_KEY_FILE:-${XDG_CONFIG_HOME:-$HOME/.config}/qwen36-dflash/vllm_api_key}"

curl -fsS \
  --config <(printf 'header = "Authorization: Bearer %s"\n' "$(<"$KEY_FILE")") \
  -H "Content-Type: application/json" \
  http://127.0.0.1:8888/v1/chat/completions \
  -d '{
    "model": "qwen36-27b-nvfp4-dflash",
    "messages": [{"role": "user", "content": "Explain NVFP4 in one sentence."}],
    "max_tokens": 256,
    "temperature": 0,
    "chat_template_kwargs": {"enable_thinking": false}
  }' | jq
```

The key is stored outside the repository with mode `0600`. Set
`QWEN36_API_KEY_FILE` before the generator and lifecycle commands to choose a
different external path.

Thinking is disabled by default in this qualification profile for stable
latency and code scoring. It remains a per-request template choice; send
`{"chat_template_kwargs":{"enable_thinking":true}}` when reasoning output is
wanted.

## Benchmark

```bash
./benchmarks/run-all-required.sh
```

Generated artifacts remain under `bench-results/` and are ignored. Curated
results are copied into `../results/` only after checking them for credentials,
local paths, hostnames, raw model outputs, and generated code.

## Network scope

This recipe does not include an automatic network-exposure action. If remote
access is needed, keep Bearer authentication enabled and explicitly choose a
private bind or authenticated reverse proxy. Do not publish port 8888 broadly.
