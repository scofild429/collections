---
title: "High-performance computing"
permalink: notes/hpc/index
---

Find the bottleneck in a computation by comparing arithmetic throughput, memory bandwidth and storage. Then see how to distribute work across nodes.

The examples cover general architecture across HPC systems. Start with [[hpc-overview_en|HPC Overview]] ([[hpc-overview_zh|HPC 总览]]) for a guide to each limit.

## Topics

1. **[[computing/hpc/performance/index|Compute performance]]** — Estimate how many operations a CPU can issue and choose a floating-point format.
2. **[[computing/hpc/memory/index|Node memory]]** — Find where a core’s data lives and how quickly it can get there.
3. **[[computing/hpc/parallel-programming/index|Parallel programming]]** — Spread a calculation across cores and nodes with OpenMP and MPI.
4. **[[computing/hpc/storage-io/index|Storage I/O]]** — Follow data from a single drive to a file system shared by thousands of processes.
