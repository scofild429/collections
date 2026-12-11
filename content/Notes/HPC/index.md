---
title: "HPC"
---

# HPC

How fast an HPC system really runs depends on three limits: how many floating-point operations the cores can issue (compute), whether memory can feed them fast enough (memory), and whether data can be read and written at scale (storage). Start with [[HPC_Overview_EN|HPC Overview]], which maps each limit to its note and gives a reading order. The notes describe general architecture, not any particular HPC center. Every note below links to its Chinese version at the top.

中文：从 [[HPC_Overview_ZH|HPC 总览]] 开始；每篇笔记顶部都有中文版链接。

## Compute

How many operations a CPU can issue, and in which number format.

1. [[HPC_Floating_Point_Precision_EN|Floating-Point Precision]]: FP64 down to FP8, what each can represent, and how lower precision goes wrong.
2. [[HPC_Peak_FLOPS_and_Roofline_EN|Peak FLOP/s and the Roofline Model]]: the theoretical peak from vector width, FMA units and clock, and why most programs stay below it.

## Memory

Where a core's data lives and how fast it can get there.

1. [[HPC_Node_Hardware_Hierarchy_EN|Node Hardware Hierarchy]]: cluster, node, socket, core and hardware thread, and what each name means.
2. [[HPC_NUMA_and_Cache_Coherence_EN|NUMA and Cache Coherence]]: near and far memory, how caches stay consistent, and placing threads and pages on Linux.

## Parallel programming

Spreading one computation over many cores, inside a node and across nodes.

1. [[HPC_OpenMP_and_MPI_EN|OpenMP and MPI]]: choosing a model, and a hybrid MPI + OpenMP job on Slurm.

## Storage

From a single drive to a filesystem shared by thousands of processes.

1. [[HPC_Storage_Devices_HDD_SSD_NVMe_EN|Storage Devices: HDD, SSD and NVMe]]: how fast each kind of drive is, and why NVMe beats SATA.
2. [[HPC_Parallel_File_Systems_EN|Parallel and Distributed File Systems]]: storage tiers, and Lustre, Storage Scale (GPFS), BeeGFS and CephFS.
