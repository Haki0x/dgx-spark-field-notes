# Runtime-only wrapper. Model weights are mounted read-only at runtime.
# The immutable base-image digest is recorded in VERSIONS.md.
FROM vllm/vllm-openai:nightly-aarch64@sha256:9fc353626ac2558f638c06f23e7e42f65f3b92bc949cbc04a1d38de9a7784b16

ENV CUTE_DSL_ARCH=sm_121a \
    VLLM_TARGET_DEVICE=cuda \
    VLLM_FLOAT32_MATMUL_PRECISION=high \
    HF_HOME=/models/hf \
    VLLM_CACHE_ROOT=/root/.cache/vllm

USER root
WORKDIR /workspace
COPY entrypoint.sh /entrypoint.sh
COPY VERSIONS.md /VERSIONS.md
COPY README.md /README.md
RUN chmod 0755 /entrypoint.sh

EXPOSE 8888
ENTRYPOINT ["/entrypoint.sh"]
