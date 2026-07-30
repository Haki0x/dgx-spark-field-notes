# Pinned versions

Captured for the DGX Spark qualification run on 2026-07-30.

| Component | Pin |
| --- | --- |
| Upstream recipe | `MiaAI-Lab/Qwen3.6-27B-NVFP4-DFlash-DGX-Spark@fffeea0ee03fdbaaf74fb24c328bf40e71921128` |
| Base image | `vllm/vllm-openai:nightly-aarch64@sha256:9fc353626ac2558f638c06f23e7e42f65f3b92bc949cbc04a1d38de9a7784b16` |
| Base image ID | `sha256:60d84700e24f8919993c4ced08de9e54d8918f674e2fb9b213f1d529cd1b528d` |
| Base image created | `2026-07-29T05:47:31Z` |
| vLLM | `0.26.1rc1.dev77+g6f91edf96` |
| FlashInfer Python / cubin / JIT | `0.6.15.post1` / `0.6.15.post1` / `0.6.15.post1+cu130` |
| PyTorch | `2.13.0+cu130` |
| Target | `nvidia/Qwen3.6-27B-NVFP4@0893e1606ff3d5f97a441f405d5fc541a6bdf404` |
| Draft | `z-lab/Qwen3.6-27B-DFlash@0919688658996800f86b895034249700e9481106` |
| CUTE_DSL_ARCH | `sm_121a` |
| Profile | DFlash K=10, max sequences=4, batched tokens=8,192, BF16 KV |

The thin wrapper's built image ID is recorded after the clean build and before
measured results are published.
