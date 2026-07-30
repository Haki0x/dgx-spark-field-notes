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

The scripts, pinned references, methodology, chart, and final dashboard are in
[dgx-spark-field-notes](https://github.com/MovieMaker93/dgx-spark-field-notes).
The numbers describe one machine and one serving profile, but the setup is
there to reproduce, question, and improve.
