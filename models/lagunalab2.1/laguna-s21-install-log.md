# Laguna S 2.1 installation activity log

Platform: NVIDIA DGX Spark / GB10 (`aarch64`)
Started: 2026-07-29
Requested outcome: Serve pinned Laguna S 2.1 NVFP4 with thinking disabled by
default and make its OpenAI-compatible API reachable from another user-owned
machine.

Secrets are intentionally not recorded here.

## 2026-07-29

### Completed discovery

- Opened and audited the upstream container recipe:
  <https://github.com/Blackwellboy/laguna-s21-lab/tree/main/container>.
- Confirmed the recipe targets `poolside/Laguna-S-2.1-NVFP4` plus the matching
  DFlash draft on one GB10.
- Inspected the upstream `Dockerfile`, `entrypoint.sh`, `README.md`,
  `VERSIONS.md`, repository README, and the relevant sections of
  `LAGUNA_OPERATORS_GUIDE.md`.
- Verified the Spark hardware and OS:
  - Linux `aarch64`
  - NVIDIA GB10
  - NVIDIA driver `580.173.02`
  - host CUDA compatibility reported as `13.0`
  - approximately 121 GiB unified memory
- Verified Docker `29.2.1` is installed.
- Found that Docker access required a one-time interactive user setup.
- Cloned upstream commit
  `4507826d7bc403684bb9da0850a49ebfc7f4d966` into a clean reference
  worktree.
- Confirmed the Hugging Face CLI is not currently installed.
- Confirmed both pinned Hugging Face model revisions are reachable through the
  Hugging Face API.

### Decisions

- Pin the target model revision to
  `07614121b31898586430f189d27a25a0be310843`.
- Pin the DFlash draft revision to
  `723794750422b3efbf3a7b3af76dffb4ba035943`.
- Disable thinking server-wide with vLLM's
  `--default-chat-template-kwargs '{"enable_thinking":false}'`.
- Keep the native Poolside reasoning and tool parsers required by the recipe.
- Publish the container only on the Tailscale IPv4 address, not on all LAN or
  public interfaces.
- Require a Bearer API key for the OpenAI-compatible `/v1` endpoints. Keep the
  key outside Markdown and outside version control.
- Use the upstream `interactive` serving profile initially because this
  installation is intended for remote interactive use from another machine.
  The measured `production` profile remains available for higher concurrency.

### Pending

- Obtain Docker access through a one-time user action, then build and run the
  container.
- Verify authentication, thinking-off behavior, model identity, tool calling,
  and remote reachability.

### Model download completed

- Downloaded the target snapshot at revision
  `07614121b31898586430f189d27a25a0be310843` into
  `$MODEL_ROOT/poolside--Laguna-S-2.1-NVFP4-0761412`.
- Verified all 15 target safetensor shards are present and total exactly
  `71,916,714,120` bytes.
- Downloaded the DFlash snapshot at revision
  `723794750422b3efbf3a7b3af76dffb4ba035943` into
  `$MODEL_ROOT/poolside--Laguna-S-2.1-DFlash-NVFP4`.
- Verified the DFlash safetensor is present and exactly `2,229,962,896` bytes.
- Verified both required `config.json` files and the target
  `model.safetensors.index.json`.
- Wrote a `.pinned-revision` marker into each local snapshot.
- Hugging Face authentication was not required; the snapshots were retrieved
  through public unauthenticated access.

### Deployment preparation completed

- Created the deployment configuration under `models/lagunalab2.1`. It
  contains:
  - Docker Compose service definition
  - user-space Hugging Face tool bootstrap
  - pinned model downloader with byte-count verification
  - non-printing API-key generator
  - service lifecycle helper
  - authenticated smoke test
  - remote Python and `curl` client examples
- Changed the local container base from the mutable
  `vllm/vllm-openai:v0.25.1` tag to the exact digest already recorded in
  upstream `VERSIONS.md`.
- Extended the local entrypoint to:
  - default `ENABLE_THINKING=false`
  - pass vLLM
    `--default-chat-template-kwargs '{"enable_thinking":false}'`
  - validate the thinking flag
  - require an API key
  - read the key from a mounted secret without displaying it
- Generated a 32-byte random API key with permissions `0600`; did not print or
  log its contents. The live key now resides outside the repository at
  `${XDG_CONFIG_HOME:-$HOME/.config}/laguna-s21/vllm_api_key`.
- Validated all shell scripts with `bash -n`, Python files with
  `python -m py_compile`, the Compose document with `docker compose config`,
  and the repository patch with `git diff --check`.
- Installed user-space download tooling in
  `$HOME/.local/share/laguna-s21/hf-tools`:
  - `huggingface_hub 1.25.1`
  - `hf-xet 1.5.2`

### Pre-exposure benchmark policy

- Changed initial publication from the Spark's Tailscale address to
  `127.0.0.1:8000`.
- Added a fail-closed benchmark gate. `./service.sh expose-tailnet` refuses to
  publish to Tailscale until
  `deploy/bench-results/READY_FOR_TAILNET` exists.
- Patched the repository's `hermes_bench_v1.py` to accept authentication from
  `HERMES_BENCH_API_KEY`; no key is written into benchmark results.
- Researched current primary benchmark sources:
  - vLLM `bench serve` for standardized serving load
  - the recipe's Hermes bench for same-model/same-hardware comparison
  - EvalPlus HumanEval+/MBPP+ for executable code correctness
  - Berkeley BFCL V4 for function/tool calling
  - mini-SWE-agent with SWE-bench for end-to-end repository issue solving
- Selected Hermes plus executable code and native-tool checks as the required
  pre-exposure battery. A small SWE-bench run is an optional, longer agentic
  qualification because it measures much more than whether this serving
  installation is sound.

### Configuration relocation

- Kept a separate clean clone of upstream commit
  `4507826d7bc403684bb9da0850a49ebfc7f4d966`.
- Placed all active local configuration under `models/lagunalab2.1`.
- Copied the locally pinned/hardened container recipe and the authenticated
  Hermes benchmark adaptation into the active configuration directory.
- Restored the upstream reference clone to a clean Git worktree after the
  relocation.
- Recorded that “Hermes” is the upstream author's recipe/benchmark label, not
  the model family or chat-template format. The served model and template are
  Poolside Laguna with `poolside_v1`.

### Benchmark configuration completed

- Added `BENCHMARK_PLAN.md` to the active configuration.
- Added a native `tools`-array smoke benchmark that checks exact function names,
  JSON arguments, a no-tool relevance control, and absence of reasoning output.
- Added an authenticated wrapper for the upstream Hermes quick protocol with
  explicit conservative throughput gates.
- Added a pre-exposure runner that executes authentication/model/thinking smoke,
  native-tool checks, and the Hermes quick protocol.
- Revalidated shell syntax, Python syntax, Compose interpolation, secret
  permissions, and path references after relocation.
- Installed `evalplus 0.3.1` and its OpenAI client dependencies in the isolated
  user-space environment
  `$HOME/.local/share/laguna-s21/bench-tools`.
- Checked the official EvalPlus container and found its current image is
  amd64-only, so it is not a native fit for this aarch64 Spark.
- Added a native arm64 EvalPlus evaluator Dockerfile pinned to the current
  official Python 3.12 arm64 image digest.
- Added a full 164-task greedy HumanEval+ generator and gate. Generated code is
  evaluated with networking disabled, a read-only root filesystem, all Linux
  capabilities dropped, `no-new-privileges`, PID/memory/CPU limits, and a
  disposable tmpfs.

### Live deployment and minefield remediation completed

- Inspected `/tmp/laguna-minefield-report.json`. The doctor itself had
  completed, but reported:
  - invented top-level request fields accepted with HTTP 200;
  - caller-controlled thinking re-enabled over the server default;
  - two empty `<think></think>` blocks in rendered multi-turn history.
- Added
  `models/lagunalab2.1/container/laguna_policy.py`, a vLLM HTTP middleware
  that:
  - rejects unknown top-level Chat Completions and Responses fields;
  - rejects unknown chat-template kwargs;
  - rejects thinking re-enable and preservation attempts on generation;
  - rejects non-`none` reasoning effort, thinking-token budgets, Responses API
    reasoning configuration, and per-request chat templates.
- Added a deployment-owned
  `models/lagunalab2.1/container/chat_template.jinja`. It preserves marked
  prior reasoning but omits empty reasoning shells.
- Added explicit vLLM flags for the local template, strict policy middleware,
  and disabled per-request template trust.
- Added 11 unit tests for request validation and the thinking hard gate.
  All 11 passed inside the pinned vLLM image.
- Render-tested the new template with the pinned tokenizer:
  - empty reasoning history produced no `<think></think>`;
  - marked reasoning survived;
  - the thinking-off generation marker remained `<assistant></think>`.
- Rebuilt `laguna-s21-nvfp4:thinking-off` as image
  `sha256:816fc16bcd1f74a37a5c7436b59290708b1365fbfafdfacff853473e553059e1`
  and recreated the service on `127.0.0.1:8000`.
- Confirmed the service became healthy without restart or OOM.
- Confirmed the engine selected `FLASHINFER_CUTLASS` as its NVFP4 MoE
  backend. This is a runtime kernel-path tell, not merely a checkpoint label.
- Expanded and passed the authenticated live smoke suite:
  authentication, model identity, completion, default thinking-off behavior,
  strict request fields, strict template kwargs, thinking hard gate, and
  empty-history omission all passed.
- Re-ran the native Poolside tool smoke after the template change: all 5 of 5
  cases passed with no reasoning output.
- Re-ran the minefield doctor against the rebuilt endpoint. It made 15
  requests and reported 0 problems. The previously failing request validation,
  empty-history, and unknown-template-kwarg checks are now clean.
- Saved the post-fix machine-readable report at
  `models/lagunalab2.1/deploy/bench-results/minefield-report.json`.
- The doctor lists the explicit-on toggle and ceiling probes as unchecked
  because the hard policy correctly returns HTTP 400 for thinking-on
  generation. Its current verdict logic does not classify a hard rejection as
  a clean toggle result; the deployment smoke test covers that policy
  directly.
- The full pre-exposure benchmark marker remains absent. Tailnet exposure
  therefore remains fail-closed.

### Pi chat harness installed and verified

- Installed the Earendil Works Pi coding agent `0.82.1` with user-local
  Node.js `22.23.2` using the official installer.
- Added the local Laguna provider to Pi's user-level model configuration using
  the `openai-completions` API at `http://127.0.0.1:8000/v1`.
- Kept the API key out of Pi's configuration: Pi resolves it from the existing
  mode-`0600` secret file at request time.
- Disabled unsupported request features in Pi's provider compatibility
  settings: `store`, developer-role messages, and reasoning effort. Configured
  the `max_tokens` request field and marked the model as non-reasoning,
  text-only.
- Verified Pi discovers `laguna/poolside/Laguna-S-2.1-NVFP4` with the
  configured 262,144-token context window.
- Passed a no-tools chat smoke test with the exact response
  `PI_LAGUNA_READY`.
- Passed a read-only agent-loop smoke test: Laguna selected Pi's `read` tool,
  Pi read `README.md`, and Laguna returned its first Markdown heading in the
  following turn.

### DS4-inspired correctness qualification

- Reviewed the complete DS4 test, evaluation, quality, release-QA, and speed
  surfaces at pinned commit
  `54b36ed9ba42da31b24f2d1a5feb075c2475dbb1`.
- Added independent OpenAI-compatible adaptations for semantic long-context
  recall, mixed-length concurrent request isolation, and multi-turn tool-result
  replay.
- Kept engine-specific CUDA/Metal, quantization, placement, sampling, and
  model-family fixtures out of this vLLM deployment repository.
- Passed the expanded live native-tool gate: 6/6 cases, including a complete
  tool-call/result/final-answer round trip with no reasoning output.
- Passed the live concurrent gate: 4/4 duplicate pairs and 8/8 requests across
  streaming and non-streaming prompts from 91 to 9,972 tokens.
- Passed the live semantic recall gate at 32,750 actual prompt tokens: 12/12
  distributed facts recovered exactly, with no reasoning output.
- Added public-artifact validation, relative release-marker paths, ignored raw
  captures, and dashboard qualification cards. A tracked-file scan found no
  user home paths or private network addresses.

### Full qualification and context sweep

- Kept the original DFlash-only container entrypoint and serving image in
  place; no target-only A/B reload was used.
- Ran the pinned `llm_context_benchmarks` OpenAI-compatible cold-prefill sweep
  from 0.5K through 128K with 128 output tokens. Prompt throughput peaked at
  3,129.6 tok/s at 16K and measured 1,920.5 tok/s at 128K; 128K generation
  measured 23.2 tok/s.
- Passed semantic recall at 32,750, 130,999, and 239,935 actual prompt tokens,
  recovering all 12 distributed facts exactly at every depth with no reasoning
  output.
- Passed the complete Hermes serving gate with a 23.21 tok/s overall
  single-stream median, 45.91 tok/s code median, 19.61 tok/s prose floor, and
  zero failed rows.
- Evaluated all 164 greedy EvalPlus samples in a network-disabled,
  capability-dropped container: 154/164 HumanEval (93.90%) and 148/164
  HumanEval+ (90.24%).
- Regenerated the final serving dashboard and published only a curated chart,
  dashboard, CSV, and compact summary. Raw responses, generated programs,
  logs, and operator-local metadata remain ignored.

### Repository hygiene hardening

- Moved the live API key from the ignored deployment directory to
  `${XDG_CONFIG_HOME:-$HOME/.config}/laguna-s21/vllm_api_key`.
- Updated Compose, lifecycle, smoke, benchmark, and doctor tooling to read the
  external key path.
- Scanned the complete Git history and working tree with Gitleaks 8.30.1; no
  committed findings were reported, and the live key was not present in
  history.
- Added a pinned GitHub Actions Gitleaks scan for every push and pull request.
