# DGX Spark Field Notes

Reproducible model-serving recipes for a single NVIDIA DGX Spark—not a list of
commands that happened to work once. Each experiment pins its weights and
runtime, starts on loopback with authentication, proves that the API behaves as
intended, and keeps raw evidence and credentials out of Git.

<p align="center">
  <a href="https://huggingface.co/devopsfortunato"><img src="https://img.shields.io/badge/Hugging%20Face-Models-FFD21E?style=for-the-badge&amp;logo=huggingface&amp;logoColor=white" alt="Hugging Face models"></a>
  <a href="https://ko-fi.com/devopsfortunato"><img src="https://img.shields.io/badge/Ko--fi-Support%20my%20work-FF5E5B?style=for-the-badge&amp;logo=ko-fi&amp;logoColor=white" alt="Support my work on Ko-fi"></a>
  <a href="https://x.com/devopsfortunato"><img src="https://img.shields.io/badge/X-%40devopsfortunato-000000?style=for-the-badge&amp;logo=x&amp;logoColor=white" alt="Follow @devopsfortunato on X"></a>
</p>

<p align="center">
  <a href="https://alfonsofortunato.com/"><img src="https://img.shields.io/badge/Website-alfonsofortunato.com-111111?style=for-the-badge&amp;logo=googlechrome&amp;logoColor=white" alt="Website of Alfonso Fortunato"></a>
  <a href="mailto:fortunato.alfonso@proton.me"><img src="https://img.shields.io/badge/Email-fortunato.alfonso%40proton.me-6D4AFF?style=for-the-badge&amp;logo=protonmail&amp;logoColor=white" alt="Email Alfonso Fortunato"></a>
</p>

The most complete path serves **Poolside Laguna S 2.1 NVFP4 with its DFlash
draft model** through a hardened, OpenAI-compatible vLLM endpoint. It includes
one-command lifecycle helpers, a release-gated benchmark suite, long-context
checks, native tool-call tests, and a serving-path doctor.

## Start Laguna on a DGX Spark

You need a DGX Spark with Docker access, about 100 GB of free storage, and
outbound access to GitHub, Hugging Face, Docker Hub, and the FlashInfer wheel
index.

```bash
git clone https://github.com/MovieMaker93/dgx-spark-field-notes.git
cd dgx-spark-field-notes/models/lagunalab2.1/deploy

./bootstrap-user-tools.sh
./download-models.sh
./generate-api-key.sh
./service.sh install
./smoke-test.sh
```

The first start normally takes 10–15 minutes after the image is built. It
loads roughly 74 GB of pinned model weights, compiles FlashInfer kernels, and
captures CUDA graphs. The endpoint initially listens only on
`127.0.0.1:8000`.

The complete prerequisite checklist, benchmark workflow, remote-access steps,
and symptom-based fixes are in the
[Laguna DGX Spark guide](models/lagunalab2.1/deploy/README.md).

## What has been validated

The published Laguna snapshot was measured on one DGX Spark with the
interactive profile, seven DFlash speculative tokens, and thinking disabled.

| Check | Result |
| --- | ---: |
| HumanEval / HumanEval+ | 93.90% / 90.24% pass@1 |
| Native tool calling | 6/6, including tool-result replay |
| Semantic long-context recall | 12/12 facts at 239,935 prompt tokens |
| Concurrent isolation | 8/8 requests; 4/4 duplicate pairs |
| Single-stream serving median | 23.21 generated tok/s |
| 128K cold prefill / generation | 1,920.5 prompt tok/s / 23.2 generated tok/s |

See the [curated results](models/lagunalab2.1/results/README.md) for charts,
method notes, and the limits of these measurements.

## Experiments

| Model | Focus | Documentation |
| --- | --- | --- |
| Laguna S 2.1 | Hardened vLLM + DFlash serving, tools, long context, correctness, and performance | [Overview](models/lagunalab2.1/README.md) · [Getting started](models/lagunalab2.1/deploy/README.md) · [Results](models/lagunalab2.1/results/README.md) · [Benchmark plan](models/lagunalab2.1/BENCHMARK_PLAN.md) |
| Qwen3.6 27B NVFP4 + DFlash | Pinned vLLM/DFlash serving recipe and same-host capability/performance qualification | [Overview](models/qwen3.6-27b-nvfp4-dflash/README.md) · [Results](models/qwen3.6-27b-nvfp4-dflash/results/README.md) · [Deployment](models/qwen3.6-27b-nvfp4-dflash/deploy/README.md) |
| DeepSeek V4 Flash | Exact MiaAI-Lab / ds4 baseline on one Spark, context/batch throughput through 256k, AtomicChat GGUF comparison | [Overview](models/deepseek-v4-flash/README.md) · [Results](models/deepseek-v4-flash/results/README.md) |

## Repository map

```text
models/
└── <experiment>/
    ├── README.md       # Scope, upstream sources, pins, and quick start
    ├── container/      # Reproducible runtime image and launch contract
    ├── deploy/         # Download, lifecycle, diagnostics, and benchmarks
    ├── bench/          # Benchmark harnesses and evaluator image
    └── results/        # Small, curated, publishable result snapshots
```

The Laguna deployment is derived from
[Blackwellboy/laguna-s21-lab](https://github.com/Blackwellboy/laguna-s21-lab)
at a pinned commit. Its endpoint diagnostics reference
[Blackwellboy/model-serving-minefield](https://github.com/Blackwellboy/model-serving-minefield)
and pin the exact doctor source used by the local wrapper.

## Security and publication policy

- API keys live outside the clone under the user configuration directory.
- Model weights and runtime caches live outside Git and are mounted at runtime.
- Generated programs, raw model responses, logs, dashboards, host metadata,
  and release markers remain ignored.
- The GitHub Actions secret scan checks the full commit history with a pinned
  Gitleaks action on every push and pull request.
- Curated result summaries reject credential fields, private addresses,
  usernames, and operator-specific absolute paths before publication.

If a real credential is ever committed, deleting the line is not enough:
revoke or rotate it first, then remove it from history before publishing.
