# Running Laguna S 2.1 on a DGX Spark

I have been turning my DGX Spark experiments into field notes: not a
leaderboard, but a reproducible record of what I ran, how I configured it, and
where it worked or failed.

The first complete entry is Poolside’s Laguna S 2.1 NVFP4. The
[laguna-s21-lab](https://github.com/Blackwellboy/laguna-s21-lab) repository was
the main reference for the container and GB10 serving recipe. I run the model
through vLLM with its native Poolside tool and reasoning parsers, thinking
disabled for the serving lane, and the DFlash draft model enabled with seven
speculative tokens. The API stays authenticated and loopback-only while tests
run.

For performance, I adapted the OpenAI-compatible benchmark from
[llm_context_benchmarks](https://github.com/ivanfioravanti/llm_context_benchmarks).
Across cold prompts from 0.5K to 128K, prefill peaked at about 3,130 tok/s at
16K and measured about 1,920 tok/s at 128K. At 128K, generation was about
23.2 tok/s.

I kept correctness separate from throughput. Laguna recovered all 12 facts
spread across a 239,935-token prompt, passed all six native tool tests and the
eight-request isolation wave, and finished the Hermes serving gate with a
23.21 tok/s overall single-stream median. On all 164 EvalPlus tasks it reached
93.9% HumanEval pass@1 and 90.2% HumanEval+ pass@1.

Huge shout-out to Blackwellboy. His Laguna S 2.1 serving recipe resolved the
erratic behavior I had been seeing, especially during tool calling. In this
run, my native-tool suite passed 6/6 (100%), including tool-result replay. I
also used his
[Model Serving Minefield](https://github.com/Blackwellboy/model-serving-minefield)
to move from serving symptoms to targeted checks and fixes.

## Final dashboard

[![Laguna S 2.1 final serving and qualification dashboard](models/lagunalab2.1/results/dashboard.png)](models/lagunalab2.1/results/dashboard.html)

The dashboard keeps serving performance and correctness qualification visible
as separate signals.

## OpenAI-compatible context benchmark

![Laguna S 2.1 cold-prefill and generation performance from 0.5K through 128K](models/lagunalab2.1/results/context-benchmark.png)

## Reference repositories

- [Blackwellboy/laguna-s21-lab](https://github.com/Blackwellboy/laguna-s21-lab):
  primary container and DGX Spark serving reference.
- [Blackwellboy/model-serving-minefield](https://github.com/Blackwellboy/model-serving-minefield):
  symptom-first reference for diagnosing model-serving and measurement traps.
- [ivanfioravanti/llm_context_benchmarks](https://github.com/ivanfioravanti/llm_context_benchmarks):
  OpenAI-compatible context benchmark and chart generation.
- [antirez/ds4](https://github.com/antirez/ds4):
  inspiration for long-context, concurrency, and multi-turn tool tests.
- [evalplus/evalplus](https://github.com/evalplus/evalplus):
  HumanEval and HumanEval+ executable-code evaluation.

The scripts, pinned references, methodology, chart, and final dashboard are in
[dgx-spark-field-notes](https://github.com/MovieMaker93/dgx-spark-field-notes).
The numbers describe one machine and one serving profile, but the setup is
there to reproduce, question, and improve.
