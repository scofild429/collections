---
title: "Compute performance"
---

Estimate how many operations a processor can issue, then check whether the memory system can feed it. Start with number formats before working through the peak FLOP/s calculation.

1. [[hpc-overview_en|HPC Overview]] — a map of the compute, memory and storage limits, a reading order and an index of terms.
2. [[hpc-floating-point-precision_en|Floating-Point Precision]] — FP64 down to FP8, what each can represent, and how lower precision goes wrong.
3. [[hpc-peak-flops-and-roofline_en|Peak FLOP/s and the Roofline Model]] — the theoretical peak from vector width, FMA units and clock, and why most programs stay below it.

## Related

For GPU examples, see [[artificial-intelligence/llm-training/acceleration/index|GPU acceleration]]. For data locality, see [[computing/hpc/memory/index|node memory]].
