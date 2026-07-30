# Benchmark harnesses

The serving, tool, concurrency, long-context, and Hermes protocols are shared
with `models/lagunalab2.1` so the two recipes do not silently drift. The
wrappers under `deploy/benchmarks/` supply this model's endpoint, model name,
ports, paths, DFlash K value, and output directories.

EvalPlus uses the pinned arm64 sandbox image in `evalplus/Dockerfile`.
