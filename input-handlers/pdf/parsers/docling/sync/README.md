# Docling VLM Pipeline

## Prerequisites

- Both setups: [uv](https://github.com/astral-sh/uv) for Python environments.
- CPU only: Docker installed and running.
- XPU only: Git, a supported Intel GPU, and the drivers and build tools in the [vLLM XPU installation guide](https://docs.vllm.ai/en/latest/getting_started/installation/gpu/?device=xpu).

## 1. Start One vLLM Server

Choose one backend. Both examples serve [LightOnOCR-3-4B](https://huggingface.co/lightonai/LightOnOCR-3-4B) on port `8000`.

### CPU: Docker

Pull the latest vLLM CPU image from ECR and tag it locally:

```bash
docker pull public.ecr.aws/q9t5s3a7/vllm-cpu-release-repo:latest
docker tag public.ecr.aws/q9t5s3a7/vllm-cpu-release-repo:latest vllm-cpu-env
```

Start the CPU server:

```bash
docker run -d --rm -p 8000:8000 \
    --name vllm-lightonocr-3-4b \
    --security-opt seccomp=unconfined \
    --cap-add SYS_NICE \
    --shm-size=8g \
    -e VLLM_CPU_KVCACHE_SPACE=40 \
    -e VLLM_CPU_OMP_THREADS_BIND="0-31|32-63" \
    -e VLLM_ENGINE_ITERATION_TIMEOUT_S=600 \
    -e VLLM_ALLOW_LONG_MAX_MODEL_LEN=1 \
    -e LD_PRELOAD="/usr/lib/x86_64-linux-gnu/libtcmalloc_minimal.so.4:/opt/venv/lib/libiomp5.so:${LD_PRELOAD}" \
    vllm-cpu-env \
    lightonai/LightOnOCR-3-4B \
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

### Intel XPU: Build vLLM from Source

On the XPU host, start in a directory where `vllm_src` does not already exist. Create a managed Python 3.12 environment and build vLLM from the `v0.34.0` tag:

```bash
uv venv .xpu34 --python 3.12 --seed --managed-python
source .xpu34/bin/activate
git clone https://github.com/vllm-project/vllm.git vllm_src
cd vllm_src
git checkout v0.34.0
pip install --upgrade pip
pip install -v -r requirements/xpu.txt
VLLM_TARGET_DEVICE=xpu pip install --no-build-isolation -e . -v
```

Start the server in the same environment. `--trust-remote-code` allows code from the model repository to run; use it only if you trust the publisher.

```bash
vllm serve lightonai/LightOnOCR-3-4B \
    --trust-remote-code \
    --limit-mm-per-prompt '{"image": 1}' \
    --mm-processor-cache-gb 0 \
    --no-enable-prefix-caching
```

## 2. Set Up the Docling Client

Leave the server running. In a second terminal on the same host, start from the IIL-Benchmarking repository root. The Docling client uses CPU dependencies with either server.

```bash
cd AIComps/input-handlers/pdf/parsers/docling/sync
uv venv --python=3.12 && source .venv/bin/activate
uv pip install -r requirements.txt --index-strategy unsafe-best-match --torch-backend=cpu
```

## 3. Run the Script

Check that `curl -fsS http://localhost:8000/v1/models` lists `lightonai/LightOnOCR-3-4B`, then run:

```bash
python vlm_pipeline.py /path/to/file.pdf --user "$USER" -o ./outputs
```
