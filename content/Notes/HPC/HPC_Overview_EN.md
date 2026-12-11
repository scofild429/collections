---
title: "HPC Overview: Compute, Memory and Storage"
aliases:
  - HPC
craft_id: 05CD040B-D59E-4D8D-9569-D99604DD67B2
craft_source: "craftdocs://open?spaceId=f0e27734-d8b8-47ce-be9d-9b35def0cb70&blockId=05CD040B-D59E-4D8D-9569-D99604DD67B2"
imported: 2026-09-27
---

# HPC Overview: Compute, Memory and Storage

中文版：[[HPC_Overview_ZH]] · Index: [[Notes/HPC/index|HPC]]

How fast an HPC system really runs depends on three things: how many floating-point operations the cores can issue (**compute**), whether memory can feed them fast enough (**memory**), and whether data can be read and written at scale (**storage**). This overview maps each limit to the note that explains it and gives a reading order. The notes describe general architecture, not any particular HPC center.

## 1. Three limits on speed

```mermaid
flowchart LR
  ST["Storage<br/>disks, parallel filesystems"] -->|"read input, write results"| ME["Memory<br/>DRAM, caches, NUMA domains"]
  ME -->|"bytes per second"| CO["Compute<br/>cores, SIMD and FMA units"]
  CO -->|"FLOP/s"| AP["Application speed"]
```

The slowest stage sets the speed. Most programs are limited by memory bandwidth, not by arithmetic ([[HPC_Peak_FLOPS_and_Roofline_EN#4. Roofline: will the program reach the peak?|roofline model]]).

| Limit | Question | Explained in |
|---|---|---|
| Compute | How many FLOPs can the cores issue per second? | [[HPC_Peak_FLOPS_and_Roofline_EN\|Peak FLOP/s and Roofline]], [[HPC_Floating_Point_Precision_EN\|Floating-Point Precision]] |
| Memory | Can memory deliver the operands fast enough, and from where? | [[HPC_Node_Hardware_Hierarchy_EN\|Node Hardware Hierarchy]], [[HPC_NUMA_and_Cache_Coherence_EN\|NUMA and Cache Coherence]] |
| Storage | Can thousands of processes read and write at once? | [[HPC_Storage_Devices_HDD_SSD_NVMe_EN\|Storage Devices]], [[HPC_Parallel_File_Systems_EN\|Parallel File Systems]] |
| Spreading the work | How do threads and processes share the machine? | [[HPC_OpenMP_and_MPI_EN\|OpenMP and MPI]] |

## 2. Reading order

1. [[HPC_Floating_Point_Precision_EN|Floating-Point Precision]]: FP64, FP32, FP16 and BF16, and how lower precision fails.
2. [[HPC_Peak_FLOPS_and_Roofline_EN|Peak FLOP/s and Roofline]]: SIMD, FMA, a worked peak calculation, and why bandwidth usually wins.
3. [[HPC_Node_Hardware_Hierarchy_EN|Node Hardware Hierarchy]]: cluster, node, socket, core and hardware thread.
4. [[HPC_NUMA_and_Cache_Coherence_EN|NUMA and Cache Coherence]]: local versus remote memory, false sharing, `numactl`.
5. [[HPC_OpenMP_and_MPI_EN|OpenMP and MPI]]: shared and distributed memory, and a hybrid Slurm job.
6. [[HPC_Storage_Devices_HDD_SSD_NVMe_EN|Storage Devices]]: HDD, SATA SSD and NVMe, and NVMe over Fabrics.
7. [[HPC_Parallel_File_Systems_EN|Parallel File Systems]]: Lustre, Storage Scale, BeeGFS and CephFS compared.

## 3. Where each term is explained

| Term | Note and section |
|---|---|
| SIMD, vector lanes, AVX-512, SVE | [[HPC_Peak_FLOPS_and_Roofline_EN#1. SIMD and vector width\|Peak FLOP/s §1]] |
| Machine epsilon, absorption, cancellation, mixed precision | [[HPC_Floating_Point_Precision_EN#2. How lower precision fails\|Floating point §2]] |
| FLOP, FMA, latency, throughput | [[HPC_Peak_FLOPS_and_Roofline_EN#2. FLOPs, FMA, latency and throughput\|Peak FLOP/s §2]] |
| Arithmetic intensity, machine balance, STREAM triad | [[HPC_Peak_FLOPS_and_Roofline_EN#4. Roofline: will the program reach the peak?\|Peak FLOP/s §4]] |
| Socket, CPU package, core, SMT / Hyper-Threading | [[HPC_Node_Hardware_Hierarchy_EN#2. Terms\|Hierarchy §2]] |
| UMA, NUMA, Sub-NUMA Clustering, NPS | [[HPC_NUMA_and_Cache_Coherence_EN#2. NUMA: Non-Uniform Memory Access\|NUMA §2]] |
| MESI, false sharing | [[HPC_NUMA_and_Cache_Coherence_EN#3. Cache coherence and false sharing\|NUMA §3]] |
| First touch, pinning, `numactl` | [[HPC_NUMA_and_Cache_Coherence_EN#4. Working with NUMA in practice\|NUMA §4]] |
| MPI rank, OpenMP thread, `MPI_THREAD_FUNNELED` | [[HPC_OpenMP_and_MPI_EN#1. Choosing a model\|OpenMP and MPI §1]] |
| SATA/AHCI versus NVMe queues, NVMe-oF | [[HPC_Storage_Devices_HDD_SSD_NVMe_EN#3. Why NVMe is faster than SATA\|Storage devices §3]] |
| Striping, metadata server, scratch tier | [[HPC_Parallel_File_Systems_EN#1. Why parallel filesystems exist\|Parallel FS §1]] |
| MGS/MDS/OSS, MDT/OST, DNE, Data-on-MDT | [[HPC_Parallel_File_Systems_EN#3. Lustre\|Parallel FS §3]] |
| RADOS, OSD, MON, MGR, CRUSH | [[HPC_Parallel_File_Systems_EN#6. Ceph and CephFS\|Parallel FS §6]] |
