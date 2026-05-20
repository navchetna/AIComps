# Docling VLM Pipeline

## Prerequisites

- Docker installed and running
- [uv](https://github.com/astral-sh/uv) package manager

---

## 1. Pull and Tag the Docker Image

Pull the latest vLLM CPU image from ECR and tag it locally:

```bash
docker pull public.ecr.aws/q9t5s3a7/vllm-cpu-release-repo:latest
docker tag public.ecr.aws/q9t5s3a7/vllm-cpu-release-repo:latest vllm-cpu-env
```

## 2. Start the vLLM Server

```bash
docker run -d --rm -p 8000:8000 \
    --name vllm-lighton-ocr-1B \
    --security-opt seccomp=unconfined \
    --cap-add SYS_NICE \
    --shm-size=8g \
    -e VLLM_CPU_KVCACHE_SPACE=40 \
    -e VLLM_CPU_OMP_THREADS_BIND="0-31|32-63" \
    -e VLLM_ENGINE_ITERATION_TIMEOUT_S=600 \
    -e VLLM_ALLOW_LONG_MAX_MODEL_LEN=1 \
    -e LD_PRELOAD="/usr/lib/x86_64-linux-gnu/libtcmalloc_minimal.so.4:/opt/venv/lib/libiomp5.so:${LD_PRELOAD}" \
    vllm-cpu-env \
    lightonai/LightOnOCR-2-1B \
    --host 0.0.0.0 \
    --port 8000 \
    --limit-mm-per-prompt '{"image": 1}' \
    --mm-processor-cache-gb 0 \
    --enable-prefix-caching \
    -tp 2
```

> **Note — Tuning for your SKU:**
>
> - **`VLLM_CPU_OMP_THREADS_BIND`** — Defines which CPU cores each worker thread is pinned to. Each `|`-separated group maps to one TP worker. Set this based on your machine's NUMA topology (use `lscpu` or `numactl --hardware` to inspect available cores).
> - **`-tp` (tensor parallelism)** — Controls how many workers the model is split across. This should match the number of core groups in `VLLM_CPU_OMP_THREADS_BIND`. For example, `-tp 2` with `"0-31|32-63"` assigns 32 cores to each of the 2 workers.
>
> Adjust both values to match the core count and NUMA layout of your specific instance/SKU for optimal performance.

## 3. Set Up the Environment

```bash
cd AIComps/input-handlers/pdf/parsers/docling
uv venv --python=3.10 && source .venv/bin/activate
uv pip install -r requirements.txt --index-strategy unsafe-best-match --torch-backend=cpu
```

## 4. Run the Script

```bash
python vlm_pipeline.py <path/to/file.pdf> --user <username> -o <path/to/output-dir/>
```
