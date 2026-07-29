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

“Hermes” is only the upstream author's name for the recipe and benchmark
protocol. This deployment does not use a Nous-Hermes model or a Hermes chat
template. It serves Poolside Laguna with the native `poolside_v1` parsers and
Laguna chat template.

Secrets and generated benchmark results must not be committed.
