---
title: "II.A–D.– High-performance computing"
permalink: notes/hpc/index
cssclasses: [reading-index]
---

Find the bottleneck in a computation by comparing arithmetic throughput, memory bandwidth and storage. Then see how to distribute work across nodes.

- **[[computing/hpc/performance/index|II.A.00 Compute performance]]** — The [[hpc-overview_en|II.A.01 HPC Overview]] ([[hpc-overview_zh|II.A.01 HPC 总览]]) connects the limits common to HPC systems. Choose a floating-point format and estimate how many operations a CPU can issue.
- **[[computing/hpc/memory/index|II.B.00 Node memory]]** — Find where a core’s data lives and how quickly it can get there.
- **[[computing/hpc/parallel-programming/index|II.C.00 Parallel programming]]** — Spread a calculation across cores and nodes with OpenMP and MPI.
- **[[computing/hpc/storage-io/index|II.D.00 Storage I/O]]** — Follow data from a single drive to a file system shared by thousands of processes.
