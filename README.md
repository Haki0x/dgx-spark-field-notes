# DGX Spark AI Lab

This repository tracks the models, experiments, deployment configurations, and
benchmark results I run on an NVIDIA DGX Spark. It is both a working lab
notebook and a reproducible record of what was tested, how it was configured,
and what happened.

The goal is to make every experiment easy to revisit, compare, and reproduce
without relying on shell history or memory.

## Experiments

| Model | Focus | Documentation |
| --- | --- | --- |
| Laguna S 2.1 | Local container build, vLLM serving, tool calling, and capability/performance benchmarks | [Overview](models/lagunalab2.1/README.md) · [Benchmark plan](models/lagunalab2.1/BENCHMARK_PLAN.md) · [Runbook](models/lagunalab2.1/laguna-s21-runbook.md) · [Activity log](models/lagunalab2.1/laguna-s21-install-log.md) |

## Repository layout

```text
models/
└── <model-or-experiment>/
    ├── README.md       # Scope, model source, hardware, and key findings
    ├── container/      # Container recipes and runtime configuration
    ├── deploy/         # Deployment, lifecycle, and smoke-test tooling
    ├── bench/          # Benchmark harnesses and selected results
    └── *.md            # Plans, runbooks, logs, and experiment notes
```

Each model directory is self-contained where practical. It should identify the
upstream model and revision, serving stack, relevant parameters, benchmark
methodology, and known limitations.

## Experiment record

For each meaningful run, record:

- the model name, source, and exact revision;
- runtime and container versions;
- inference settings and hardware-relevant configuration;
- commands or scripts needed to reproduce the run;
- benchmark methodology and results;
- observations, failures, decisions, and unresolved questions.

Prefer committed scripts and configuration over copied command transcripts.
Use pinned revisions and exact paths whenever reproducibility depends on them.
Clearly distinguish completed work and measured results from planned work.

## Adding an experiment

1. Create a directory under `models/` with a clear, stable name.
2. Add a model-level `README.md` describing the objective and upstream source.
3. Keep deployment, container, and benchmark assets in separate subdirectories.
4. Record reproducible results and link the experiment from the table above.
