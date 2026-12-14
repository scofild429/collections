---
title: "II.A.00 Compute performance"
cssclasses: [reading-index]
---

Estimate how many operations a processor can issue, then check whether the memory system can feed it. Start with number formats before working through the peak FLOP/s calculation.

- **[[hpc-overview_en|II.A.01 HPC Overview]]** — Locate the compute, memory and storage limits. Use the reading order and term index to explore each limit.
- **[[hpc-floating-point-precision_en|II.A.02 Floating-Point Precision]]** — Compare formats from FP64 to FP8 and see where a value loses precision or falls outside the available range.
- **[[hpc-peak-flops-and-roofline_en|II.A.03 Peak FLOP/s and the Roofline Model]]** — Calculate peak throughput from vector width, FMA units and clock rate. Explain why most programs stay below it. For GPU examples, see [[artificial-intelligence/llm-training/acceleration/index|I.D.00 GPU acceleration]]. For data locality, see [[computing/hpc/memory/index|II.B.00 node memory]].
