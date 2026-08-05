# DeepSeek V4 Flash result snapshot

Curated results from the August 2026 DGX Spark run documented in the companion
blog post `deepseek-v4-flash-on-a-single-dgx-spark`.

Primary path: exact upstream MiaAI-Lab baseline at commit
`8670ba25f42979c7d5b500dc425ff23d5da92f3b`
([DeepSeek-v4-Flash-One-DGX-Spark](https://github.com/MiaAI-Lab/DeepSeek-v4-Flash-One-DGX-Spark/tree/8670ba25f42979c7d5b500dc425ff23d5da92f3b)),
served with the vendored `../start.sh` / `../stop.sh` (DwarfStar 4 /
`ds4-serve`), model id `deepseek-v4-flash-0731`, OpenAI-compatible API on
`localhost:8888`.

Comparison path: [AtomicChat/DeepSeek-V4-Flash-0731-GGUF](https://huggingface.co/AtomicChat/DeepSeek-V4-Flash-0731-GGUF)
(`AD-IQ2_M`) on the same machine.

- [MiaAI-Lab context/batch chart](miaai-benchmark-chart.png)
- [AtomicChat GGUF context/batch chart](atomicchat-gguf-benchmark-chart.png)
- [MiaAI-Lab context CSV](miaai-context-benchmark.csv)
- [MiaAI-Lab batch CSV](miaai-batch-benchmark.csv)
- [AtomicChat context CSV](atomicchat-gguf-context-benchmark.csv)
- [AtomicChat batch CSV](atomicchat-gguf-batch-benchmark.csv)

![MiaAI-Lab DeepSeek V4 Flash context and batch benchmark](miaai-benchmark-chart.png)

![AtomicChat DeepSeek V4 Flash GGUF context and batch benchmark](atomicchat-gguf-benchmark-chart.png)

## Hardware

| Field | Value |
| --- | --- |
| Platform | NVIDIA DGX Spark / GB10 |
| Arch | `aarch64` |
| Memory | 121.6 GB RAM |
| CPU | 20 cores |

## MiaAI-Lab / ds4 summary

| Check | Result |
| --- | ---: |
| Peak gen TPS | 29.4 at 16k context |
| 2k–32k gen band | 23.3–29.4 tok/s |
| 128k gen | 24.9 tok/s |
| 256k gen | 19.0 tok/s |
| Prefill at 16k | 1040.0 prompt tok/s |
| Prefill at 256k | 916.4 prompt tok/s |
| Batch 1 → 8 gen | 16.9 → 28.7 tok/s |
| Recipe CTX default | 1M tokens; held without OOM in operator testing |

### Context sweep

| Context | Prompt TPS | Gen TPS | TPOT (ms) | Total Time |
| --- | ---: | ---: | ---: | ---: |
| 2k | 902.3 | 23.3 | 42.93 | 7.7s |
| 4k | 702.7 | 27.0 | 36.97 | 10.4s |
| 8k | 1030.2 | 26.3 | 38.09 | 12.6s |
| 16k | 1040.0 | 29.4 | 34.03 | 19.6s |
| 32k | 1007.2 | 28.0 | 35.70 | 36.1s |
| 64k | 1019.2 | 22.5 | 44.53 | 68.0s |
| 128k | 981.2 | 24.9 | 40.22 | 134.8s |
| 256k | 916.4 | 19.0 | 52.73 | 284.6s |

Total generated tokens across the sweep: 1024 (128 per context size).

### Batch sweep

| Batch | Prompt TPS | Gen TPS |
| --- | ---: | ---: |
| 1 | 246.3 | 16.9 |
| 2 | 302.4 | 20.8 |
| 4 | 367.1 | 25.2 |
| 8 | 417.9 | 28.7 |

## AtomicChat GGUF summary

Subjective quality was better than the MiaAI-Lab path on this host, but
throughput stayed in the ~10–16 tok/s band and was too slow for the intended
agentic workload.

| Check | Result |
| --- | ---: |
| 2k gen | 15.7 tok/s |
| 128k gen | 12.4 tok/s |
| 256k gen | 10.1 tok/s |
| Prefill at 2k | 479.1 prompt tok/s |
| Prefill at 256k | 189.7 prompt tok/s |
| Batch 1 → 8 gen | 16.3 → 16.4 tok/s (flat) |

### Context sweep

| Context | Prompt TPS | Gen TPS | TPOT (ms) | Total Time |
| --- | ---: | ---: | ---: | ---: |
| 2k | 479.1 | 15.7 | 63.57 | 12.3s |
| 4k | 472.7 | 15.8 | 63.34 | 16.5s |
| 8k | 464.6 | 15.7 | 63.74 | 25.2s |
| 16k | 446.8 | 15.4 | 64.93 | 43.8s |
| 32k | 413.6 | 14.7 | 67.81 | 85.5s |
| 64k | 359.1 | 13.8 | 72.26 | 186.2s |
| 128k | 277.1 | 12.4 | 80.92 | 469.5s |
| 256k | 189.7 | 10.1 | 99.00 | 1354.9s |

### Batch sweep

| Batch | Prompt TPS | Gen TPS |
| --- | ---: | ---: |
| 1 | 238.1 | 16.3 |
| 2 | 238.4 | 16.4 |
| 4 | 240.6 | 16.4 |
| 8 | 238.9 | 16.4 |

## Method notes

Benchmarks used
[ivanfioravanti/llm_context_benchmarks](https://github.com/ivanfioravanti/llm_context_benchmarks)
with the OpenAI-compatible runner against `http://localhost:8888/v1`, model
`deepseek-v4-flash-0731`, contexts `2,4,8,16,32,64,128,256` (thousands of
tokens), and 128 generated tokens per request. The service under test was the
exact MiaAI-Lab baseline launched from this directory's `start.sh` at commit
`8670ba25f42979c7d5b500dc425ff23d5da92f3b`.

The ~26 tok/s single-stream figure cited for short agent work is the 2k–32k
operating band on the MiaAI-Lab path (peak 29.4 at 16k). The recipe's 1M
`CTX` default was exercised for stability (no OOM observed) but was not part
of this throughput sweep.

Earlier Sanfilippo ds4 builds on the same class of setup peaked near
~15 tok/s at 128k context. The Entrpi / MiaAI-Lab Spark fork is the
serving path that delivered the higher decode rates above.

These figures are one-machine observations for this recipe and host. They
are not a cross-model leaderboard. Raw responses, logs, credentials, local
paths, and host-identifying metadata remain unpublished.

## Findings worth keeping

1. **MiaAI-Lab / ds4 is the practical agent path on one Spark.** ~19–29
   tok/s through 256k is usable for multi-step tool work; AtomicChat GGUF
   quality is nicer but ~10–16 tok/s is too slow for that loop.
2. **Prefill stays strong on ds4.** Prompt TPS stayed near or above ~900
   tok/s from 8k through 256k on the MiaAI-Lab path.
3. **Batch helps ds4, not AtomicChat.** MiaAI-Lab gen TPS rose from 16.9
   (batch 1) to 28.7 (batch 8); AtomicChat stayed flat near 16.4.
4. **1M context is a stability claim here, not a published tok/s number.**
   The recipe defaults to it; throughput evidence stops at 256k.
5. **Keep the endpoint private.** Same Tailscale-first pattern as Laguna;
   the upstream recipe binds an unauthenticated OpenAI-compatible port.
