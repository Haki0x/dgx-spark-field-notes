# Laguna S 2.1 DGX Spark configuration

This is the active, operator-owned configuration for serving Laguna S 2.1 on
the DGX Spark.

It is derived from upstream repository commit
`4507826d7bc403684bb9da0850a49ebfc7f4d966`:

<https://github.com/Blackwellboy/laguna-s21-lab/tree/main/container>

A clean upstream reference clone can be kept separately for comparison. All
local configuration changes, deployment scripts, benchmark adaptations, and
ignored secrets live under this directory.

## Layout

- `container/`: pinned, locally hardened version of the upstream container
  recipe.
- `deploy/`: download, secret, Compose, lifecycle, smoke-test, and client
  configuration.
- `bench/`: authenticated local copy of the upstream Hermes benchmark and the
  pinned arm64 EvalPlus evaluator image.

The deployment benchmark layer also includes independent long-context recall,
concurrent-isolation, and multi-turn tool replay checks inspired by the
MIT-licensed
[DS4 test suite](https://github.com/antirez/ds4/tree/54b36ed9ba42da31b24f2d1a5feb075c2475dbb1/tests),
pinned for reference at commit
`54b36ed9ba42da31b24f2d1a5feb075c2475dbb1`.

The optional context-throughput sweep uses the OpenAI-compatible runner from
[llm_context_benchmarks](https://github.com/ivanfioravanti/llm_context_benchmarks)
at a pinned revision. See the curated [results snapshot](results/README.md).

“Hermes” is only the upstream author's name for the recipe and benchmark
protocol. This deployment does not use a Nous-Hermes model or a Hermes chat
template. It serves Poolside Laguna with the native `poolside_v1` parsers and
Laguna chat template.

Secrets and generated benchmark results must not be committed. Compact gate
summaries are validated before they are consumed and exclude hostnames, private
addresses, usernames, absolute operator paths, credentials, and environment
dumps.
