---
title: "II.A.02 Floating-Point Precision"
permalink: notes/hpc/hpc_floating_point_precision_en
---

[[hpc-floating-point-precision_zh|II.A.02 中文版]] · [[computing/hpc/performance/index|II.A.00 Compute performance]] · [[hpc-overview_en|II.A.01 HPC Overview]]

Which floating-point formats HPC and machine-learning codes use, what each can represent, and the specific ways lower precision goes wrong. Precision also decides how many elements fit in one vector register; that effect on speed is in [[hpc-peak-flops-and-roofline_en#1. SIMD and vector width|II.A.03 Peak FLOP/s §1]].

## 1. The formats

| Format | Total bits | Significand bits | ≈ Decimal digits | Machine epsilon | Largest finite value |
|---|---:|---:|---:|---:|---:|
| FP64 (double) | 64 | 53 | 15.9 | 2.2 × 10⁻¹⁶ | 1.8 × 10³⁰⁸ |
| FP32 (single) | 32 | 24 | 7.2 | 1.2 × 10⁻⁷ | 3.4 × 10³⁸ |
| FP16 (half) | 16 | 11 | 3.3 | 9.8 × 10⁻⁴ | 65 504 |
| BF16 (bfloat16) | 16 | 8 | 2.4 | 7.8 × 10⁻³ | 3.4 × 10³⁸ |

- Significand bits include the implicit leading bit.
- BF16 keeps FP32's range but has far less precision. It is common in machine learning and rare in classic simulation.
- Halving the precision halves array storage, so the same cache holds twice as many elements.

## 2. How lower precision fails

Lower precision is faster and smaller, but it fails in specific ways:

| Failure | What happens |
|---|---|
| **Absorption** | Adding a small number to a much larger one can lose the small number entirely ([[#3. Example: absorption in FP32\|II.A.02 example]]). |
| **Cancellation** | Subtracting two nearly equal numbers leaves few correct digits. |
| **Overflow / underflow** | Results outside the representable range become infinity, or lose precision as subnormals, or flush to zero. |
| **Order dependence** | Floating-point addition is not associative, so a parallel reduction that changes the summation order can change the rounded result. |

FP64 has all of these problems too, just at much smaller scales.

## 3. Example: absorption in FP32

At 2²⁴ = 16 777 216 the gap between adjacent FP32 numbers is 2, so adding 1 changes nothing:

```python
import struct

def fp32(value):
    """Round a Python float (FP64) to the nearest FP32 value."""
    return struct.unpack("f", struct.pack("f", value))[0]

large = fp32(2**24)
assert fp32(large + 1.0) == large          # +1 is absorbed
assert fp32(large + 2.0) == large + 2.0    # +2 survives
```

## 4. Choosing a precision

- Choose precision by the error your algorithm can tolerate and by its numerical stability, not by speed alone.
- **Mixed precision** is a common compromise, e.g. compute in FP32 and accumulate in FP64.
- Reordering a sum for speed (compiler reassociation, OpenMP `reduction`, see [[hpc-peak-flops-and-roofline_en#2. FLOPs, FMA, latency and throughput|II.A.03 Peak FLOP/s §2]]) is exactly the order dependence from §2: expect slightly different rounded results.
