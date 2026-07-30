# Benchmark plan

The exact upstream service listens on host-network port 8888 without
authentication. The host firewall/network must keep it private while
qualification runs.

## Required checks

1. Model discovery and deterministic chat smoke, explicitly recording that
   the exact service has no authentication.
2. Native Qwen tool parsing, relevance control, and tool-result replay.
3. Eight simultaneous mixed-length requests with pair-specific sentinels.
4. Generated approximately 32K-token semantic recall with facts distributed
   across the full prompt.
5. The same Hermes quick protocol used for Laguna: tool, code, JSON, and prose
   prompt shapes with TTFT and decode/aggregate throughput.
6. EvalPlus HumanEval/HumanEval+ pass@1 with generated programs evaluated in a
   network-disabled, capability-dropped container.

Run all required checks with:

```bash
cd models/qwen3.6-27b-nvfp4-dflash/deploy
./benchmarks/run-all-required.sh
```

## Performance sweeps

The vLLM serving runner exercises cold, salted prompts and reports prompt
throughput, TTFT, per-stream decode, and aggregate throughput:

```bash
./benchmarks/run-vllm-serve.sh \
  --input-lens 2048,8192,16384,32768,65536 \
  --output-len 256 \
  --requests 1 \
  --concurrency 1

./benchmarks/run-vllm-serve.sh \
  --input-len 512 \
  --output-len 256 \
  --requests 4 \
  --concurrencies 1,2,3,4

./benchmarks/run-openai-context-benchmark.sh
```

All generated evidence is written below `deploy/bench-results/` and ignored.
The pinned OpenAI-compatible context runner retains its CSV, chart, text table,
and draft X post. Only compact, scrubbed summaries and curated charts belong
in `results/`.

## Comparison rule

Use the same DGX Spark, benchmark scripts, request shapes, thinking-off
template kwarg, temperature zero, and output lengths when comparing against
Laguna. Report target prompt tokens returned by the tokenizer/API rather than
assuming character counts equal token counts.
