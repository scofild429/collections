---
title: "II.A.03 Peak FLOP/s and the Roofline Model"
permalink: notes/hpc/hpc_peak_flops_and_roofline_en
---

[[hpc-peak-flops-and-roofline_zh|II.A.03 中文版]] · [[computing/hpc/performance/index|II.A.00 Compute performance]] · [[hpc-overview_en|II.A.01 HPC Overview]]

How many floating-point operations a CPU can issue per second, worked out from vector width, FMA units and clock, and why most programs never get near that number. The number formats themselves are in [[hpc-floating-point-precision_en|II.A.02 Floating-Point Precision]]; the memory side of the roofline is explained in [[hpc-numa-and-cache-coherence_en|II.B.02 NUMA and Cache Coherence]].

## 1. SIMD and vector width

**SIMD** (*Single Instruction, Multiple Data*) means one instruction applies the same operation to several data elements packed into a wide vector register.

| Instruction set | Register width | FP64 lanes | FP32 lanes | FP16/BF16 lanes |
|---|---:|---:|---:|---:|
| x86 SSE, Arm NEON | 128 bits | 2 | 4 | 8 |
| x86 AVX / AVX2 | 256 bits | 4 | 8 | 16 |
| x86 AVX-512 | 512 bits | 8 | 16 | 32 |
| Arm SVE / SVE2 | 128–2048 bits (chip-specific) | width ÷ 64 | width ÷ 32 | width ÷ 16 |

Lanes = register width ÷ element size. Halving the precision doubles the lanes.

Vector width in the instruction set is not the same as hardware width:

- AMD Zen 4 supports AVX-512 but executes most 512-bit operations as two halves on 256-bit datapaths.
- Intel consumer CPUs since 12th gen (Alder Lake) do not expose AVX-512 at all.

Always check the specific microarchitecture. See [Intel AVX-512 overview](https://www.intel.com/content/www/us/en/developer/articles/technical/intel-avx-512-instructions.html).

## 2. FLOPs, FMA, latency and throughput

| Term | Meaning |
|---|---|
| **FLOP** | One floating-point operation; **FLOP/s** is a rate. |
| **FMA** | Fused multiply-add: computes `a * b + c` with a single rounding. By convention it counts as **2 FLOPs per element**. |
| **Latency** | Cycles until a result can be used. |
| **Throughput** | How many independent instructions can start per cycle. |

These two are very different. On many recent x86 cores an FMA has about 4 cycles of latency, and two FMA units can each start a new one every cycle. A loop with a single accumulator (`sum += a[i] * b[i]`) waits for the previous result each time and reaches only a fraction of peak.

To keep both units busy you need about latency × throughput = 4 × 2 = **8 independent accumulators**. Compilers do this when allowed to reassociate, e.g. `-ffast-math` or OpenMP `reduction` (which changes the rounding, see [[hpc-floating-point-precision_en#2. How lower precision fails|II.A.02 order dependence]]). Check the specific processor's tables in the [Intel optimization reference](https://cdrdv2-public.intel.com/814199/356477-Optimization-Reference-Manual-V2-002.pdf) or similar vendor data.

## 3. Theoretical peak FLOP/s

$$
P_\text{peak} = N_\text{cores} \times f \times \underbrace{\frac{W}{b} \times 2 \times N_\text{FMA}}_{\text{FLOPs per core per cycle}}
$$

where $f$ is the sustained clock frequency, $W$ the vector width in bits, $b$ the element size in bits, 2 the FLOPs per FMA, and $N_\text{FMA}$ the number of full-width FMA instructions a core can start per cycle.

**Worked example.** Assume:

| Parameter | Value |
|---|---|
| Vectors | 512-bit on FP32: $W/b = 512/32 = 16$ elements per instruction |
| FMA units | 2 full-width FMA instructions per core per cycle |
| Cores and clock | 32 physical cores, sustaining 3.0 GHz under this vector load |

$$
P = 32 \times 3.0\times10^9 \times 16 \times 2 \times 2 = 6.144\times10^{12}\ \text{FLOP/s}
$$

That is **6.144 TFLOP/s in FP32**, or **3.072 TFLOP/s in FP64** (8 lanes instead of 16).

Caveats:

- This is an arithmetic ceiling, never a measured application speed.
- Clocks under heavy vector load are often lower than the advertised base/boost clock.
- Count **physical cores**. SMT/Hyper-Threading siblings share the same FMA units and add no peak FLOP/s ([[hpc-node-hardware-hierarchy_en#3. SMT and memory controllers|II.B.01 Hierarchy §3]]).

## 4. Roofline: will the program reach the peak?

Most programs are limited by **memory bandwidth**, not arithmetic. The roofline model makes this explicit:

$$
P_\text{attainable} = \min\left(P_\text{peak},\ I \times B_\text{mem}\right),
\qquad I = \frac{\text{FLOPs}}{\text{bytes moved to/from memory}}
$$

$I$ is the **arithmetic intensity** of the kernel and $B_\text{mem}$ the memory bandwidth.

```mermaid
flowchart TD
  K["Kernel: count FLOPs and bytes moved"] --> I["Arithmetic intensity I = FLOPs / bytes"]
  I --> Q{"I at least the machine balance<br/>P_peak / B_mem ?"}
  Q -->|yes| CB["Compute-bound<br/>ceiling = P_peak"]
  Q -->|no| MB["Memory-bound<br/>ceiling = I × B_mem"]
  MB --> F["Move fewer bytes:<br/>cache blocking, data layout, lower precision"]
  CB --> G["Issue FLOPs efficiently:<br/>vectorize, FMA, enough accumulators"]
```

Continue the example from §3 in FP64 (3.072 TFLOP/s) with 8 channels of DDR4-3200: $B_\text{mem} = 8 \times 25.6 = 204.8$ GB/s.

| Kernel | Intensity | Attainable |
|---|---|---|
| **Machine balance** = 3072 / 204.8 | ≈ **15 FLOP/byte** | A kernel needs at least this intensity to be compute-bound. |
| **STREAM triad** `a[i] = b[i] + s * c[i]`: 2 FLOPs per 24 bytes (read `b`, `c`; write `a`) | $I ≈ 0.083$ | At most ≈ **17 GFLOP/s**, about 0.6 % of peak |
| **Dense matrix multiply** (blocked DGEMM) | High: reuses data from cache | Can get close to peak |

So the first optimization question is usually "how do I move fewer bytes?" (cache blocking, data layout, lower precision), not "how do I issue more FLOPs?".
