---
title: "II-A-03 FLOP/s and Roofline"
permalink: notes/hpc/hpc_peak_flops_and_roofline_en
---

[[hpc-peak-flops-and-roofline_zh|II-A-03 中文版]] · [[computing/hpc/index|II-A HPC]] · [[hpc-overview_en|II-A-01 HPC Overview]]

Processor makers advertise a top speed: how many calculations on decimal numbers (floating-point operations, or **FLOPs**) the chip can do per second. This page shows how that number is worked out from the chip's design, and why most real programs never get close to it. The number formats themselves are in [[hpc-floating-point-precision_en|II-A-02 Floating-Point Precision]]. The memory side of the story is in [[hpc-numa-and-cache-coherence_en|II-A-05 NUMA and Cache Coherence]].

## 1. SIMD and vector width

**SIMD** (*Single Instruction, Multiple Data*) means one instruction does the same operation on several numbers at once. The numbers sit side by side in a wide storage slot inside the processor, a **vector register**, and each position in it is a **lane**. Think of a cashier who scans a whole basket in one go instead of item by item.

| Instruction set | Register width | FP64 lanes | FP32 lanes | FP16/BF16 lanes |
|---|---:|---:|---:|---:|
| x86 SSE, Arm NEON | 128 bits | 2 | 4 | 8 |
| x86 AVX / AVX2 | 256 bits | 4 | 8 | 16 |
| x86 AVX-512 | 512 bits | 8 | 16 | 32 |
| Arm SVE / SVE2 | 128–2048 bits (chip-specific) | width ÷ 64 | width ÷ 32 | width ÷ 16 |

Lanes = register width ÷ size of one number. Halve the precision and you double the lanes.

The width an instruction set promises isn't always the width the hardware really has:

- AMD Zen 4 understands AVX-512, but runs most 512-bit operations as two 256-bit halves.
- Intel's consumer processors since the 12th generation (Alder Lake) don't offer AVX-512 at all.

Always check the exact processor design. To see which extensions your own CPU reports, and the x86-64 levels that group them, see [[cpu-instruction-set-extensions_en#4. See what your CPU supports|VII-I-03 CPU Extensions §4]]. See also [Intel AVX-512 overview](https://www.intel.com/content/www/us/en/developer/articles/technical/intel-avx-512-instructions.html).

## 2. FLOPs, FMA, latency and throughput

| Term | Meaning |
|---|---|
| **FLOP** | One floating-point operation. **FLOP/s** is how many per second. |
| **FMA** | Fused multiply-add: works out `a * b + c` in one step, rounding only once. By convention it counts as **2 FLOPs per number**. |
| **Latency** | How many clock ticks (cycles) until a result is ready to use. |
| **Throughput** | How many independent instructions can start in each cycle. |

These two are very different. On many recent x86 cores, an FMA takes about 4 cycles to finish, but two FMA units can each start a new one every cycle. It's like a washing machine: one load takes a while, but with two machines you can start a new load in each as soon as it's free. A loop that adds everything into one total (`sum += a[i] * b[i]`) has to wait for the previous result every time, so it only reaches a fraction of the top speed.

To keep both units busy, you need about latency × throughput = 4 × 2 = **8 separate running totals**. The compiler does this for you when it's allowed to change the order of a sum, for example with `-ffast-math` or OpenMP `reduction`. That changes the rounding slightly (see [[hpc-floating-point-precision_en#2. How lower precision fails|II-A-02 order dependence]]). For a specific processor's numbers, check the tables in the [Intel optimization reference](https://cdrdv2-public.intel.com/814199/356477-Optimization-Reference-Manual-V2-002.pdf) or the maker's own data.

## 3. Theoretical peak FLOP/s

The top speed is cores × clock speed × FLOPs each core can do per tick:

$$
P_\text{peak} = N_\text{cores} \times f \times \underbrace{\frac{W}{b} \times 2 \times N_\text{FMA}}_{\text{FLOPs per core per cycle}}
$$

Here $f$ is the clock speed the chip can keep up, $W$ the vector width in bits, $b$ the size of one number in bits, 2 the FLOPs per FMA, and $N_\text{FMA}$ the number of full-width FMA instructions a core can start per cycle.

**Worked example.** Say a processor has:

| Parameter | Value |
|---|---|
| Vectors | 512-bit on FP32: $W/b = 512/32 = 16$ elements per instruction |
| FMA units | 2 full-width FMA instructions per core per cycle |
| Cores and clock | 32 physical cores, sustaining 3.0 GHz under this vector load |

$$
P = 32 \times 3.0\times10^9 \times 16 \times 2 \times 2 = 6.144\times10^{12}\ \text{FLOP/s}
$$

That is **6.144 TFLOP/s in FP32**, or **3.072 TFLOP/s in FP64** (8 lanes instead of 16).

Keep in mind:

- This is a ceiling from arithmetic, not a speed any real program has measured.
- Under heavy vector work, chips often run slower than their advertised base or boost clock.
- Count **physical cores** only. SMT (Hyper-Threading) threads share the same FMA units, so they add nothing to the top speed ([[hpc-node-hardware-hierarchy_en#3. SMT and memory controllers|II-A-04 Hierarchy §3]]).

## 4. Roofline: will the program reach the peak?

Most programs are held back by **memory bandwidth**, how fast data can be brought in from memory, not by how fast the chip calculates. A chef can only cook as fast as ingredients arrive from the store room. The **roofline model** puts this into a formula:

$$
P_\text{attainable} = \min\left(P_\text{peak},\ I \times B_\text{mem}\right),
\qquad I = \frac{\text{FLOPs}}{\text{bytes moved to/from memory}}
$$

$I$ is the **arithmetic intensity** of the piece of code you're looking at (its "kernel"): how many calculations it does for each byte it moves. $B_\text{mem}$ is the memory bandwidth. Code that does little work per byte is **memory-bound**: it waits for data. Code that does a lot of work per byte is **compute-bound**: it's limited by the chip's top speed.

```mermaid
flowchart TD
  K["Kernel: count FLOPs and bytes moved"] --> I["Arithmetic intensity I = FLOPs / bytes"]
  I --> Q{"I at least the machine balance<br/>P_peak / B_mem ?"}
  Q -->|yes| CB["Compute-bound<br/>ceiling = P_peak"]
  Q -->|no| MB["Memory-bound<br/>ceiling = I × B_mem"]
  MB --> F["Move fewer bytes:<br/>cache blocking, data layout, lower precision"]
  CB --> G["Issue FLOPs efficiently:<br/>vectorize, FMA, enough accumulators"]
```

Back to the example from §3, in FP64 (3.072 TFLOP/s). With 8 channels of DDR4-3200 memory, $B_\text{mem} = 8 \times 25.6 = 204.8$ GB/s.

| Kernel | Intensity | Attainable |
|---|---|---|
| **Machine balance** = 3072 / 204.8 | ≈ **15 FLOP/byte** | Code has to do at least this much work per byte to be compute-bound. |
| **STREAM triad** `a[i] = b[i] + s * c[i]`: 2 FLOPs per 24 bytes (read `b`, `c`; write `a`) | $I ≈ 0.083$ | At most ≈ **17 GFLOP/s**, about 0.6 % of the top speed |
| **Dense matrix multiply** (blocked DGEMM) | High: it reuses data already in the cache | Can get close to the top speed |

So the first question when speeding up a program is usually "how do I move fewer bytes?" (reuse data while it's in the cache, arrange data better, use fewer bits per number). It's rarely "how do I calculate faster?".
