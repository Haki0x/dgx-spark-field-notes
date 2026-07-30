# Runtime container

This is a thin, runtime-only wrapper around the pinned vLLM aarch64 image.
Weights remain on the host and are mounted read-only by Compose.

The `upstream` profile deliberately preserves the MiaAI-Lab serving cell:

| Setting | Value |
| --- | --- |
| DFlash speculative tokens | 10 |
| Maximum sequences | 4 |
| Maximum batched tokens | 8,192 |
| Context | 262,144 |
| KV cache | BF16 |
| Attention | Flash Attention |
| Prefix cache / chunked prefill | enabled / enabled |
| Target memory fraction | 0.84 |

The entrypoint refuses to start when either pinned snapshot or the API-key
secret is missing. It logs model paths and profile settings but never logs the
key.
