# Qwen3.6 27B NVFP4 + DFlash results

Qualification is in progress. This file will contain only measurements
produced by the pinned recipe on the local DGX Spark; the MiaAI-Lab upstream
figures are treated as a reference, not as local results.

The final snapshot will report:

- cold-prefill and generation throughput across context sizes;
- concurrency scaling from one through four streams;
- native tool parsing and tool-result replay;
- mixed-length concurrent isolation;
- semantic long-context recall;
- Hermes same-host serving medians; and
- HumanEval and HumanEval+ pass@1.
