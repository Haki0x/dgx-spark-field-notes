# Laguna S 2.1 result snapshot

Curated results from the July 30, 2026 DGX Spark qualification run. The service
used Poolside Laguna S 2.1 NVFP4 with the DFlash draft model enabled, seven
speculative tokens, the interactive vLLM profile, and thinking disabled.

- [Final serving dashboard](dashboard.html)
- [Dashboard image](dashboard.png)
- [OpenAI-compatible context chart](context-benchmark.png)
- [Context benchmark CSV](context-benchmark.csv)

![Final serving and qualification dashboard](dashboard.png)

![Cold-prefill and generation benchmark across context sizes](context-benchmark.png)

## Result summary

| Check | Result |
| --- | --- |
| Cold prefill | Peak 3,129.6 tok/s at 16K; 1,920.5 tok/s at 128K |
| 128K generation | 23.2 tok/s; 68.96s TTFT |
| Semantic long-context recall | 12/12 exact facts at 239,935 prompt tokens |
| Native tools | 6/6, including tool-result replay |
| Concurrent isolation | 4/4 duplicate pairs; 8/8 requests |
| Hermes serving | 23.21 tok/s overall median; 45.91 code; 19.61 prose |
| HumanEval | 154/164, 93.90% pass@1 |
| HumanEval+ | 148/164, 90.24% pass@1 |

## Method notes

The context chart was generated with the OpenAI-compatible runner from
[ivanfioravanti/llm_context_benchmarks](https://github.com/ivanfioravanti/llm_context_benchmarks)
at commit `622aabc424ac9783f18c7db8621f8422d20250a7`. It used one cold-prefill
request per context size and 128 requested output tokens, with the upstream
batch sweep disabled because concurrency was tested separately.

The dashboard combines earlier vLLM serving sweeps with the final correctness
gates. Results are a snapshot of one system and serving profile, not a claim of
general model ranking.

Only curated artifacts are published. Raw model responses, generated programs,
logs, credentials, local paths, hostnames, private addresses, and environment
metadata remain excluded.

To reproduce the full gate, follow the
[DGX Spark deployment and benchmark guide](../deploy/README.md#run-the-required-benchmark-gate).
These figures describe this pinned image, model revision, draft revision, and
profile on one machine; they are not a general model leaderboard.
