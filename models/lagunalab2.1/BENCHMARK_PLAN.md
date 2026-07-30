# Pre-exposure benchmark plan

The service remains bound to `127.0.0.1` while this plan is executed.

Run all required checks with:

```bash
cd models/lagunalab2.1/deploy
./benchmarks/run-all-required.sh
```

The tailnet release marker is created only if every result artifact exists and
reports a pass. When serving-performance JSON files exist, the completed suite
also refreshes `deploy/bench-results/vllm-serve/dashboard-latest.html` with the
final qualification status.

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
   - one two-turn case replays the assistant tool call and a synthetic tool
     result, then requires the final answer to use that result without another
     tool call;
   - a relevance-control prompt must not call an unrelated tool;
   - no reasoning field may be emitted.
3. Concurrent correctness:
   - four duplicate pairs run in one eight-request mixed-length wave;
   - streaming and non-streaming requests are both exercised;
   - every response must return its pair-specific sentinel;
   - duplicates must match in content, finish reason, reasoning, and completion
     token count.
4. Long-context semantic recall:
   - the default gate generates a fresh approximately 32K-token archive;
   - twelve facts are distributed from the first scene through the last;
   - the answer must contain every fact in exact `Name=CODE` form, in order,
     with no extra text;
   - only the compact score and an output hash are saved.
5. Hermes quick serving benchmark:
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

- OpenAI-compatible context throughput:

  ```bash
  cd models/lagunalab2.1/deploy
  ./benchmarks/run-openai-context-benchmark.sh
  ```

  This uses the Apache-2.0
  [llm_context_benchmarks](https://github.com/ivanfioravanti/llm_context_benchmarks)
  OpenAI-compatible runner pinned at commit
  `622aabc424ac9783f18c7db8621f8422d20250a7`. It measures cold-prefill TTFT,
  prompt throughput, and decode throughput from 0.5K through 128K tokens. The
  wrapper suppresses host-derived labels, omits raw hardware metadata, and
  skips the redundant upstream batch sweep.
- Long-context depth sweep:

  ```bash
  cd models/lagunalab2.1/deploy
  python3 benchmarks/long_context_smoke.py \
    --targets 32768,131072,240000 \
    --output bench-results/long-context/depth-summary.json
  ```

  This is a semantic recall sweep, separate from synthetic prompt-throughput
  measurements.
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

## Public artifact policy

The API key lives outside the repository under the user configuration
directory. Raw benchmark evidence remains ignored under
`deploy/bench-results/`. Gate summaries are validated before use and may
contain only model/configuration labels, generic DGX Spark context, timestamps,
and metrics. They must not contain credentials, hostnames, private addresses,
usernames, home-directory paths, environment dumps, or command lines. The
release marker stores result paths relative to `bench-results/`.

## DS4 test-design reference

The long-context, concurrent-isolation, and multi-turn tool replay checks are
independent OpenAI-compatible Python adaptations inspired by the MIT-licensed
[DS4 test suite](https://github.com/antirez/ds4/tree/54b36ed9ba42da31b24f2d1a5feb075c2475dbb1/tests)
and its embedded server tests, reviewed at commit
`54b36ed9ba42da31b24f2d1a5feb075c2475dbb1`. DS4 model fixtures, prompts,
machine metadata, and engine-specific CUDA/Metal tests are not copied.
