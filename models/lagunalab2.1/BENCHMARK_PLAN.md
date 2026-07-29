# Pre-exposure benchmark plan

The service remains bound to `127.0.0.1` while this plan is executed.

Run all required checks with:

```bash
cd models/lagunalab2.1/deploy
./benchmarks/run-all-required.sh
```

The tailnet release marker is created only if every result artifact exists and
reports a pass.

## Required installation gate

1. Authenticated smoke test:
   - unauthenticated `/v1/models` must return `401`;
   - authenticated model discovery must return the pinned served-model name;
   - a chat completion must return content;
   - no reasoning field may be emitted under the server default.
2. Native Poolside tool smoke:
   - requests use the OpenAI `tools` array;
   - vLLM must return parsed `tool_calls`, not tool markup in prose;
   - exact function names and arguments are checked;
   - a relevance-control prompt must not call an unrelated tool;
   - no reasoning field may be emitted.
3. Hermes quick serving benchmark:
   - this is the upstream recipe author's same-model/same-GB10 protocol;
   - it measures TTFT, single-stream decode, and four-stream aggregate
     throughput across tool, code, JSON, and prose prompt shapes;
   - all rows must complete without errors;
   - conservative gates are 15.0 tok/s overall median, 30.0 tok/s code median,
     and 12.0 tok/s prose median.

The word “Hermes” is only the author's protocol name. The benchmark calls the
Poolside Laguna chat endpoint and does not use a Hermes model or template.

## Required capability qualification

- [EvalPlus HumanEval+](https://github.com/evalplus/evalplus): executable
  generated-code correctness. The prepared gate runs all 164 HumanEval+ tasks
  greedily with thinking off. Generated programs are evaluated in a
  disposable, network-disabled, capability-dropped arm64 container. Required
  floors: 0.85 HumanEval pass@1 and 0.80 HumanEval+ pass@1.

## Optional deeper qualification

- [Berkeley BFCL V4](https://github.com/ShishirPatil/gorilla/tree/main/berkeley-function-call-leaderboard):
  standardized function/tool calling through a pre-existing OpenAI-compatible
  endpoint. Report the exact handler because Laguna requires the native
  `poolside_v1` path.
- [mini-SWE-agent with SWE-bench](https://github.com/SWE-agent/mini-swe-agent):
  end-to-end repository issue solving. This is the most representative coding
  agent qualification, but it is substantially slower and measures the agent
  scaffold and sandbox as well as the model.

## Why not use one composite score?

Serving throughput, generated-code correctness, tool-call serialization, and
repository-level issue resolution fail independently. A passing aggregate can
hide a broken parser or a slow serving configuration, so results are recorded
separately.
