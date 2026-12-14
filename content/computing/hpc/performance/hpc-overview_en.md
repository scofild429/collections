---
title: "II.A.01 HPC Overview: Compute, Memory and Storage"
aliases:
  - HPC
craft_id: 05CD040B-D59E-4D8D-9569-D99604DD67B2
craft_source: "craftdocs://open?spaceId=f0e27734-d8b8-47ce-be9d-9b35def0cb70&blockId=05CD040B-D59E-4D8D-9569-D99604DD67B2"
imported: 2026-09-27
permalink: notes/hpc/hpc_overview_en
---

[[hpc-overview_zh|II.A.01 中文版]] · [[computing/hpc/performance/index|II.A.00 Compute performance]] · [[computing/hpc/index|II.A–D.– HPC]]

How fast an HPC system really runs depends on three things: how many floating-point operations the cores can issue (**compute**), whether memory can feed them fast enough (**memory**), and whether data can be read and written at scale (**storage**). This overview maps each limit to the note that explains it and gives a reading order. The notes describe general architecture, not any particular HPC center.

## 1. Three limits on speed

```mermaid
flowchart LR
  ST["Storage<br/>disks, parallel filesystems"] -->|"read input, write results"| ME["Memory<br/>DRAM, caches, NUMA domains"]
  ME -->|"bytes per second"| CO["Compute<br/>cores, SIMD and FMA units"]
  CO -->|"FLOP/s"| AP["Application speed"]
```

The slowest stage sets the speed. Most programs are limited by memory bandwidth, not by arithmetic ([[hpc-peak-flops-and-roofline_en#4. Roofline: will the program reach the peak?|II.A.03 roofline model]]).

| Limit | Question | Explained in |
|---|---|---|
| Compute | How many FLOPs can the cores issue per second? | [[hpc-peak-flops-and-roofline_en\|II.A.03 Peak FLOP/s and Roofline]], [[hpc-floating-point-precision_en\|II.A.02 Floating-Point Precision]] |
| Memory | Can memory deliver the operands fast enough, and from where? | [[hpc-node-hardware-hierarchy_en\|II.B.01 Node Hardware Hierarchy]], [[hpc-numa-and-cache-coherence_en\|II.B.02 NUMA and Cache Coherence]] |
| Storage | Can thousands of processes read and write at once? | [[hpc-storage-devices-hdd-ssd-nvme_en\|II.D.01 Storage Devices]], [[hpc-parallel-file-systems_en\|II.D.02 Parallel File Systems]] |
| Spreading the work | How do threads and processes share the machine? | [[hpc-openmp-and-mpi_en\|II.C.01 OpenMP and MPI]] |

## 2. Reading order

1. [[hpc-floating-point-precision_en|II.A.02 Floating-Point Precision]]: FP64, FP32, FP16 and BF16, and how lower precision fails.
2. [[hpc-peak-flops-and-roofline_en|II.A.03 Peak FLOP/s and Roofline]]: SIMD, FMA, a worked peak calculation, and why bandwidth usually wins.
3. [[hpc-node-hardware-hierarchy_en|II.B.01 Node Hardware Hierarchy]]: cluster, node, socket, core and hardware thread.
4. [[hpc-numa-and-cache-coherence_en|II.B.02 NUMA and Cache Coherence]]: local versus remote memory, false sharing, `numactl`.
5. [[hpc-openmp-and-mpi_en|II.C.01 OpenMP and MPI]]: shared and distributed memory, and a hybrid Slurm job.
6. [[hpc-storage-devices-hdd-ssd-nvme_en|II.D.01 Storage Devices]]: HDD, SATA SSD and NVMe, and NVMe over Fabrics.
7. [[hpc-parallel-file-systems_en|II.D.02 Parallel File Systems]]: Lustre, Storage Scale, BeeGFS and CephFS compared.

## 3. Where each term is explained

| Term | Note and section |
|---|---|
| SIMD, vector lanes, AVX-512, SVE | [[hpc-peak-flops-and-roofline_en#1. SIMD and vector width\|II.A.03 Peak FLOP/s §1]] |
| Machine epsilon, absorption, cancellation, mixed precision | [[hpc-floating-point-precision_en#2. How lower precision fails\|II.A.02 Floating point §2]] |
| FLOP, FMA, latency, throughput | [[hpc-peak-flops-and-roofline_en#2. FLOPs, FMA, latency and throughput\|II.A.03 Peak FLOP/s §2]] |
| Arithmetic intensity, machine balance, STREAM triad | [[hpc-peak-flops-and-roofline_en#4. Roofline: will the program reach the peak?\|II.A.03 Peak FLOP/s §4]] |
| Socket, CPU package, core, SMT / Hyper-Threading | [[hpc-node-hardware-hierarchy_en#2. Terms\|II.B.01 Hierarchy §2]] |
| UMA, NUMA, Sub-NUMA Clustering, NPS | [[hpc-numa-and-cache-coherence_en#2. NUMA: Non-Uniform Memory Access\|II.B.02 NUMA §2]] |
| MESI, false sharing | [[hpc-numa-and-cache-coherence_en#3. Cache coherence and false sharing\|II.B.02 NUMA §3]] |
| First touch, pinning, `numactl` | [[hpc-numa-and-cache-coherence_en#4. Working with NUMA in practice\|II.B.02 NUMA §4]] |
| MPI rank, OpenMP thread, `MPI_THREAD_FUNNELED` | [[hpc-openmp-and-mpi_en#1. Choosing a model\|II.C.01 OpenMP and MPI §1]] |
| SATA/AHCI versus NVMe queues, NVMe-oF | [[hpc-storage-devices-hdd-ssd-nvme_en#3. Why NVMe is faster than SATA\|II.D.01 Storage devices §3]] |
| Striping, metadata server, scratch tier | [[hpc-parallel-file-systems_en#1. Why parallel filesystems exist\|II.D.02 Parallel FS §1]] |
| MGS/MDS/OSS, MDT/OST, DNE, Data-on-MDT | [[hpc-parallel-file-systems_en#3. Lustre\|II.D.02 Parallel FS §3]] |
| RADOS, OSD, MON, MGR, CRUSH | [[hpc-parallel-file-systems_en#6. Ceph and CephFS\|II.D.02 Parallel FS §6]] |
