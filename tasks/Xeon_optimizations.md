# Optimizing PyTorch AI Workloads on Intel Xeon Processors

> A guide to tuning memory management and leveraging Intel-specific hardware extensions to improve inference and training performance for PyTorch models running on Intel® Xeon® Scalable Processors.

---

## Theoretical Foundations

### TCMalloc (Thread-Caching Malloc)

TCMalloc is a high-performance memory allocator designed by Google. The default `glibc` allocator is not optimized for the memory access patterns common in deep learning workloads, leading to unnecessary overhead from repeated allocations and destructions. TCMalloc addresses this by reusing memory aggressively.

| Feature | Description |
|---|---|
| **Thread-Local Caching** | Provides each thread with a dedicated memory cache, significantly reducing the frequency of global memory access. |
| **Reduced Locking** | Minimizes lock contention on shared memory, enabling more efficient multi-threaded execution during compute-intensive workloads. |

### Intel Extension for PyTorch (IPEX)

IPEX is a software library that extends PyTorch to exploit Intel hardware capabilities. It automatically dispatches operators to optimized kernels based on the detected instruction set architecture (ISA) of the host CPU.

| Feature | Description |
|---|---|
| **Intel AMX** *(Advanced Matrix Extensions)* | Leverages specialized matrix acceleration units on Xeon processors via optimized kernels to accelerate deep learning operations. |
| **Graph Fusion** | Analyzes the model's computational graph and fuses multiple operations into a single execution step, reducing memory overhead and kernel launch latency. |
| **Autocast** *(Mixed Precision)* | Automatically switches between `FP32` and `BF16` data types, balancing numerical precision with computational speed. |

> **Note:** Intel has announced that IPEX will be retired, with most optimizations upstreamed into PyTorch itself. IPEX 2.8 is the final release. For new projects, consider relying on upstream PyTorch, which now includes many of these Intel-specific optimizations natively.

---

## Optimization 1: TCMalloc

### 1.1 - Installation

Install TCMalloc using your distribution's package manager. It is bundled inside the `google-perftools` (Ubuntu/Debian) or `gperftools` (CentOS/RHEL) package.

**Ubuntu / Debian:**

```bash
sudo apt-get update
sudo apt-get install -y google-perftools
```

### 1.2 - Locate the Shared Library

After installation, confirm the path to the TCMalloc shared library. The exact path depends on your system architecture and distribution.

```bash
# Common path on Ubuntu/Debian (x86_64)
ls /usr/lib/x86_64-linux-gnu/libtcmalloc.so*

# If the above does not exist, search the system
find / -name "libtcmalloc.so*" 2>/dev/null
```

### 1.3 - Preload TCMalloc at Runtime

Set the `LD_PRELOAD` environment variable to force the runtime linker to load TCMalloc before `glibc`'s default `malloc`. This must be done before launching your Python process.

```bash
# Set for the current shell session
export LD_PRELOAD="/usr/lib/x86_64-linux-gnu/libtcmalloc.so"

# Or, set inline for a single run
LD_PRELOAD="/usr/lib/x86_64-linux-gnu/libtcmalloc.so" python inference.py
```

To make it persistent across sessions, add the `export` line to your shell profile (`~/.bashrc` or `~/.zshrc`) and reload:

```bash
echo 'export LD_PRELOAD="/usr/lib/x86_64-linux-gnu/libtcmalloc.so"' >> ~/.bashrc
source ~/.bashrc
```

### 1.4 - Verify TCMalloc is Active

Confirm the library is being loaded by the process:

```bash
LD_PRELOAD="/usr/lib/x86_64-linux-gnu/libtcmalloc.so" python -c "
import ctypes, ctypes.util
lib = ctypes.CDLL('/usr/lib/x86_64-linux-gnu/libtcmalloc.so')
print('TCMalloc loaded successfully' if lib else 'TCMalloc NOT loaded')
"
```

---

## Optimization 2: Intel Extension for PyTorch (IPEX)

### 2.1 - Prerequisites

Ensure you have a compatible version of PyTorch installed before installing IPEX. IPEX has strict version coupling with PyTorch - always check the [IPEX compatibility matrix](https://intel.github.io/intel-extension-for-pytorch/) before installing.

```bash
# Verify your current PyTorch version
python -c "import torch; print(torch.__version__)"
```

### 2.2 - Installation

**Via uv (CPU-only, recommended):**

```bash
uv pip install intel_extension_for_pytorch
```

**Via conda:**

```bash
conda install -c intel intel-extension-for-pytorch
```

After installation, verify that IPEX loads without errors:

```bash
python -c "
import torch
import intel_extension_for_pytorch as ipex
print('IPEX version:', ipex.__version__)
print('PyTorch version:', torch.__version__)
"
```

<!-- ### 2.3 - Intel OpenMP Runtime (Optional but Recommended)

PyTorch defaults to GNU OpenMP (`libgomp`). On Intel platforms, the Intel OpenMP Runtime (`libiomp`) frequently delivers better multi-threaded performance. Install it alongside IPEX:

```bash
pip install intel-openmp
```

Then preload it at runtime, appending to any existing `LD_PRELOAD`:

```bash
export LD_PRELOAD="<path_to_libiomp5.so>:$LD_PRELOAD"
```

Set the following environment variables to tune thread affinity behavior:

```bash
# Bind threads compactly across physical cores within a single NUMA node
export KMP_AFFINITY="granularity=fine,compact,1,0"

# Reduce idle-thread wake latency (in milliseconds)
export KMP_BLOCKTIME=1
``` -->

### 2.3 - Code Integration: Inference

The following pattern covers the full optimization workflow for a standard inference pipeline. Apply it after loading any model.

```python
import torch
import intel_extension_for_pytorch as ipex

# 1. Load and prepare your model
model = YourModel()
model.load_state_dict(torch.load("model.pth"))
model.eval()

# 2. Apply IPEX optimizations
#    - Fuses graph operations (e.g., Conv + BatchNorm)
#    - Prepacks weights into an optimized layout for the detected ISA
#    - Casts eligible layers to BF16 for AMX acceleration
model = ipex.optimize(model, dtype=torch.bfloat16)

# 3. Run inference inside an autocast block for mixed-precision execution
with torch.no_grad(), torch.cpu.amp.autocast():
    output = model(input_data)
```

### 2.4 - Code Integration: TorchScript (Graph Mode)

For maximum fusion and performance, convert the optimized model to a TorchScript graph. This allows IPEX to apply deeper graph-level optimizations.

```python
import torch
import intel_extension_for_pytorch as ipex

model = YourModel()
model.eval()

# Optimize first, then trace
model = ipex.optimize(model, dtype=torch.bfloat16)

with torch.no_grad(), torch.cpu.amp.autocast():
    # Trace with a representative input to capture the computation graph
    traced_model = torch.jit.trace(model, sample_input)
    traced_model = torch.jit.freeze(traced_model)

    # Subsequent calls use the fully fused, frozen graph
    output = traced_model(input_data)
```

#### How `sample_input` Works

`torch.jit.trace` works by running a single forward pass with concrete tensor inputs and recording every operation that executes. The resulting graph is therefore baked to the structure of that pass. Understanding what `sample_input` must satisfy is critical to getting correct and reusable traced models.

**Shape and dtype must match production inputs.** The tracer records operations against the exact tensor dimensions it observes. If your model will see images of shape `(1, 3, 224, 224)` at inference time, trace with exactly that shape. Tracing with a mismatched shape (e.g. `(1, 3, 64, 64)`) can silently produce a graph that errors or gives wrong results on the real shape.

**Values inside the tensor do not matter — only shape and dtype.** The tracer does not look at numeric values; it traces the computation graph. You can use `torch.rand`, `torch.zeros`, or any other generator. Random data is the standard practice and avoids accidentally encoding a real input into the graph.

**Trace with the maximum expected sequence or spatial length.** For models where certain dimensions (e.g. sequence length in a transformer, or spatial size in a detector) may vary at runtime, trace with the **largest size** you expect. Smaller inputs fed to the traced graph will generally work; larger ones will fail.

**Data-dependent control flow will not generalize.** If your model's `forward` contains `if` statements or loops whose branching depends on tensor values or shapes, the tracer will only record the branch that executed during tracing. It will not re-evaluate that branch at inference time. If your model contains such logic, isolate those sections and compile them with `torch.jit.script` instead, then call the scripted sub-module from within the traced graph.

Here are concrete examples covering the common model input patterns:

```python
import torch

# --- Single-input models (e.g. image classifiers) ---
# Shape: (batch, channels, height, width)
sample_input = torch.rand(1, 3, 224, 224)

# --- Transformer / NLP models with token IDs and attention mask ---
# Shape: (batch, sequence_length)
input_ids      = torch.randint(0, 30000, (1, 512))    # token IDs; values don't matter for tracing
attention_mask = torch.ones(1, 512, dtype=torch.long)  # all positions attended
sample_input   = (input_ids, attention_mask)           # tuple because forward() takes two args

# --- Models that also require a token-type or segment tensor ---
token_type_ids = torch.zeros(1, 512, dtype=torch.long)
sample_input   = (input_ids, attention_mask, token_type_ids)

# --- Object detection models (e.g. two-stage detectors) ---
# Image tensor + list of region proposals or target metadata
image   = torch.rand(1, 3, 800, 1333)                                          # typical detection resolution
targets = [{"boxes": torch.rand(10, 4), "labels": torch.randint(0, 90, (10,))}]
sample_input = (image, targets)
```

#### Tracing and Freezing the Model

Once you have a correctly shaped `sample_input`, apply IPEX optimization first, then trace. Freezing the graph afterwards locks in all constant weights and enables a final round of operator folding.


#### Saving and Loading a Traced Model

A traced and frozen model can be serialised to disk and reloaded without requiring the original model class definition at runtime.

```python
# Save
torch.jit.save(traced_model, "model_traced.pt")

# Load in a separate process — no model class import needed
loaded = torch.jit.load("model_traced.pt")
loaded.eval()

with torch.no_grad(), torch.cpu.amp.autocast():
    output = loaded(input_data)
```

#### Validating the Traced Graph

Verify that the traced model produces outputs numerically equivalent to the eager model. Run both on identical inputs and compare:

```python
model.eval()
traced_model.eval()

with torch.no_grad():
    eager_out  = model(sample_input)
    traced_out = traced_model(sample_input)

    # Use atol/rtol appropriate for BF16 if mixed precision is enabled
    assert torch.allclose(eager_out, traced_out, atol=1e-2, rtol=1e-2), \
        "Traced model output diverges from eager model"
```

---

## Profiling and Verification

### PyTorch Profiler

The PyTorch Profiler lets you instrument your inference or training loop to identify which operators consume the most CPU time, measure memory allocation patterns, and export a full timeline trace. On Intel Xeon this is the primary way to confirm that IPEX optimizations and AMX dispatch are actually taking effect.

#### Basic Operator-Level Profiling

Wrap your forward pass inside the `torch.profiler.profile` context manager. After the block exits, print a ranked summary sorted by total CPU time:

```python
import torch
from torch.profiler import profile, ProfilerActivity

model.eval()

# Use a few warm-up runs before the profiled pass so that
# any lazy initialization (weight prepacking, JIT compilation)
# does not skew the numbers.
with torch.no_grad():
    for _ in range(3):
        _ = model(sample_input)

# Profiled run
with torch.no_grad(), \
     profile(activities=[ProfilerActivity.CPU],
             record_shapes=True,
             with_flops=True) as prof:
    output = model(sample_input)

# Print the top operators by total CPU time
print(prof.key_averages().table(sort_by="cpu_time_total", max_rows=20))
```

#### Profiling a Training Loop with Scheduling

For long-running training jobs, profiling every iteration is expensive and produces enormous trace files. Use a `schedule` to capture only a representative window — typically a few iterations of warm-up followed by a short recording burst:

```python
import torch
from torch.profiler import profile, ProfilerActivity, schedule

def trace_handler(prof):
    # Called at the end of each scheduled cycle
    prof.export_chrome_trace(f"trace_{prof.step_num}.json")

model.train()
optimizer = torch.optim.SGD(model.parameters(), lr=0.01)

with profile(
    activities=[ProfilerActivity.CPU],
    schedule=schedule(wait=2, warmup=2, active=3, repeat=1),
    on_trace_ready=trace_handler,
    record_shapes=True,
    with_flops=True
) as prof:
    for step, (data, label) in enumerate(dataloader):
        with torch.cpu.amp.autocast():
            output = model(data)
            loss = criterion(output, label)

        optimizer.zero_grad()
        loss.backward()
        optimizer.step()

        prof.step()  # signal the end of one iteration to the scheduler
```

The `schedule` parameters control the profiling window:

| Parameter | Role |
|---|---|
| `wait` | Number of iterations to skip entirely before any recording begins. |
| `warmup` | Number of iterations to run the profiler in the background (events are collected but discarded). Lets the runtime settle. |
| `active` | Number of iterations to actively record. This is the window that appears in the exported trace. |
| `repeat` | How many full `wait → warmup → active` cycles to execute. Set to `1` for a single capture window. |

#### Exporting and Viewing Traces

Chrome trace format is the most portable export. Open the resulting `.json` file in Chrome's built-in trace viewer at `chrome://tracing`, or in any tool that understands the Chrome trace format (e.g. Perfetto).

```python
# Export after profiling is complete
prof.export_chrome_trace("inference_trace.json")
```

Inside the trace you will see individual `aten::` operators on the CPU timeline. Operators that have been fused by IPEX (e.g. `aten::conv2d` + `aten::batch_norm` becoming a single fused call) will appear as a single wider block rather than two sequential ones. Look for operators executing in `bf16` — these are the ones dispatched to AMX.

---

### Monitoring AMX Utilisation with Intel Process Watch

[Process Watch](https://github.com/intel/processwatch) is an Intel-provided utility that displays the real-time per-process instruction mix on the CPU. It categorises instructions into ISA extensions — SSE, AVX, AVX2, AVX-512, and AMX — so you can directly observe whether your workload is actually hitting the AMX execution units.

#### Installation

Process Watch must be compiled from source. It requires a Linux kernel with BTF (BPF Type Format) metadata, available in kernel 5.8.0 and later.

```bash
# 1. Clone the repository (--recursive is required for submodules)
git clone --recursive https://github.com/intel/processwatch.git
cd processwatch

# 2. Install build dependencies (Ubuntu 20.04+)
sudo apt-get update
sudo apt-get install -y libelf-dev cmake clang llvm llvm-dev

# 3. Build
./build.sh
```

On CentOS / RHEL, replace the apt step with:

```bash
sudo yum install -y cmake bpftool clang llvm-toolset ncurses-devel
```

> **Kernel requirement:** The file `/sys/kernel/btf/vmlinux` must exist on your system. If it does not, your kernel lacks BTF metadata and you will need to upgrade or recompile with `CONFIG_DEBUG_INFO_BTF=y`.

#### Running Process Watch Alongside Your Workload

Start Process Watch in one terminal and your PyTorch inference script in another. Process Watch refreshes every two seconds by default and shows the instruction-category breakdown for every active process.

```bash
# Terminal 1 — start monitoring
./processwatch

# Terminal 2 — run your optimised inference
LD_PRELOAD="/usr/lib/x86_64-linux-gnu/libtcmalloc.so" python inference.py
```

In the Process Watch output, locate the row for your Python process. The columns you care about are:

| Column | Meaning |
|---|---|
| **AVX-512** | Instructions using the 512-bit vector units. oneDNN falls back to these when AMX is not available or not applicable. |
| **AMX** | Instructions executing on the Advanced Matrix Extension tiles. A healthy IPEX + BF16 workload on a 4th-Gen+ Xeon should show significant AMX activity here during matrix-heavy layers (convolutions, GEMMs). |

If the AMX column stays at zero while you expect it to be active, refer to the section below on disabling AMX to confirm whether AMX is being capped by an environment variable.

#### Disabling AMX for Comparison or Debugging

You can force oneDNN (the backend used by both PyTorch and IPEX for linear-algebra kernels) to cap its ISA selection at AVX-512 BF16, which effectively disables all AMX dispatch. This is useful for A/B benchmarking — run the same workload once with AMX and once without, and compare both the wall-clock time and the Process Watch instruction mix.

```bash
# Cap oneDNN at AVX-512 BF16 — AMX instructions will not be emitted
export ONEDNN_MAX_CPU_ISA=AVX512_CORE_BF16

python inference.py
```

Run Process Watch in parallel while this variable is set. The AMX column should drop to zero and AVX-512 activity should increase correspondingly, confirming that the environment variable is taking effect and that AMX was previously being used.

---

## Quick Reference

| Optimization | What It Does | Where to Apply |
|---|---|---|
| **TCMalloc** | Reduces memory allocation overhead via thread-local caches | Environment (`LD_PRELOAD`) |
| **`ipex.optimize()`** | Fuses graph ops, prepacks weights, enables BF16 casting | Code - after model load, before inference |
| **`torch.cpu.amp.autocast()`** | Mixed-precision execution using AMX acceleration | Code - wrapping the forward pass |
| **TorchScript freezing** | Enables deeper graph fusion for repeated inference | Code - after tracing the optimized model |
| **`run_cpu` launcher** | Automates NUMA, affinity, and allocator configuration | CLI - replaces manual env setup |
| **PyTorch Profiler** | Identifies expensive operators and confirms fusion / BF16 dispatch | Code - context manager around forward pass |
| **Process Watch** | Real-time per-process ISA instruction mix (SSE / AVX / AMX) | CLI - run alongside workload in separate terminal |
| **`ONEDNN_MAX_CPU_ISA`** | Caps oneDNN ISA to AVX-512 BF16, disabling AMX for benchmarking | Environment variable |