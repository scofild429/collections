---
title: "II-A-02 Floating Point"
permalink: notes/hpc/hpc_floating_point_precision_en
---

[[hpc-floating-point-precision_zh|II-A-02 中文版]] · [[computing/hpc/index|II-A HPC]] · [[hpc-overview_en|II-A-01 HPC Overview]]

Computers store decimal numbers such as 3.14 in a format called **floating point**. It works like scientific notation (3.14 × 10⁰): a fixed number of digits plus an exponent that says where the decimal point goes. More bits give more correct digits but take more memory and time.

This page compares the formats that scientific and AI programs use, shows what each can hold, and explains exactly how fewer bits can give wrong answers. The number of bits also decides how many numbers the processor can work on in one step, which affects speed. That's covered in [[hpc-peak-flops-and-roofline_en#1. SIMD and vector width|II-A-03 Peak FLOP/s §1]].

## 1. The formats

| Format | Total bits | Significand bits | ≈ Decimal digits | Machine epsilon | Largest finite value |
|---|---:|---:|---:|---:|---:|
| FP64 (double) | 64 | 53 | 15.9 | 2.2 × 10⁻¹⁶ | 1.8 × 10³⁰⁸ |
| FP32 (single) | 32 | 24 | 7.2 | 1.2 × 10⁻⁷ | 3.4 × 10³⁸ |
| FP16 (half) | 16 | 11 | 3.3 | 9.8 × 10⁻⁴ | 65 504 |
| BF16 (bfloat16) | 16 | 8 | 2.4 | 7.8 × 10⁻³ | 3.4 × 10³⁸ |

The **significand** holds the digits; the remaining bits hold the sign and the exponent. **Machine epsilon** is the smallest relative step the format can tell apart from 1, so it shows how precise each format is.

- The significand bits include one leading bit that's implied and not actually stored.
- BF16 can hold numbers as large as FP32 can, but with far fewer correct digits. It's common in machine learning and rare in traditional simulations.
- Halving the number of bits halves the memory a list of numbers takes, so the same fast cache memory holds twice as many of them.

## 2. How lower precision fails

Fewer bits are faster and smaller, but they can go wrong in these specific ways:

| Failure | What happens |
|---|---|
| **Absorption** | Add a small number to a much bigger one, and the small number can disappear completely ([[#3. Example: absorption in FP32\|II-A-02 example]]). |
| **Cancellation** | Subtract two numbers that are almost equal, and only a few correct digits are left. |
| **Overflow / underflow** | A result too big for the format becomes infinity. A result too small loses digits (it becomes a "subnormal") or turns into zero. |
| **Order dependence** | With rounding, (a + b) + c isn't always exactly a + (b + c). So when a parallel program adds numbers up in a different order, the rounded total can change slightly. |

FP64 has all of these problems too, just on a much smaller scale.

## 3. Example: absorption in FP32

FP32 can't store every whole number once they get large. At 2²⁴ = 16 777 216, the next number FP32 can store is 2 higher, so adding 1 changes nothing:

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

- Pick the precision by how much error your calculation can live with, and by how easily small errors grow in it. Don't pick by speed alone.
- **Mixed precision** is a common middle ground: for example, do the calculations in FP32 but add up the results in FP64.
- Compilers and parallel tools such as OpenMP's `reduction` may change the order of a sum to make it faster ([[hpc-peak-flops-and-roofline_en#2. FLOPs, FMA, latency and throughput|II-A-03 Peak FLOP/s §2]]). That's the order dependence from §2, so expect slightly different rounded results.
