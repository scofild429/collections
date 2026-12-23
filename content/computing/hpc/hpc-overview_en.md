---
title: "II-A-01 HPC Overview"
aliases:
  - HPC
craft_id: 05CD040B-D59E-4D8D-9569-D99604DD67B2
craft_source: "craftdocs://open?spaceId=f0e27734-d8b8-47ce-be9d-9b35def0cb70&blockId=05CD040B-D59E-4D8D-9569-D99604DD67B2"
imported: 2026-09-27
permalink: notes/hpc/hpc_overview_en
---

[[hpc-overview_zh|II-A-01 中文版]] · [[computing/hpc/index|II-A HPC]]

**HPC** (high-performance computing) means using many powerful computers together to solve big calculations, such as weather forecasts, physics simulations or training AI models. Such a system is called a **cluster**, and each computer in it is a **node**. How fast a cluster really runs depends on three things. **Compute**: how many calculations the processor cores can do per second. **Memory**: whether memory can hand them data fast enough. **Storage**: whether thousands of programs can read and write files at the same time.

This page links each of these limits to the note that explains it and suggests an order to read them in. The notes describe how such systems work in general, not any particular computing center.

## 1. Three limits on speed

```mermaid
flowchart LR
  ST["Storage<br/>disks, parallel filesystems"] -->|"read input, write results"| ME["Memory<br/>DRAM, caches, NUMA domains"]
  ME -->|"bytes per second"| CO["Compute<br/>cores, SIMD and FMA units"]
  CO -->|"FLOP/s"| AP["Application speed"]
```

Data flows from left to right, and the slowest stage sets the speed, like the narrowest part of a pipe. Most programs are held back by how fast memory can deliver data (its **bandwidth**), not by how fast the cores can calculate ([[hpc-peak-flops-and-roofline_en#4. Roofline: will the program reach the peak?|II-A-03 roofline model]]). A **FLOP** is one calculation on a decimal number (a floating-point operation), so FLOP/s measures calculating speed.

| Limit | Question | Explained in |
|---|---|---|
| Compute | How many calculations (FLOPs) can the cores do per second? | [[hpc-peak-flops-and-roofline_en\|II-A-03 Peak FLOP/s and Roofline]], [[hpc-floating-point-precision_en\|II-A-02 Floating-Point Precision]] |
| Memory | Can memory deliver the numbers fast enough, and from how far away? | [[hpc-node-hardware-hierarchy_en\|II-A-04 Node Hardware Hierarchy]], [[hpc-numa-and-cache-coherence_en\|II-A-05 NUMA and Cache Coherence]] |
| Storage | Can thousands of processes read and write at once? | [[hpc-storage-devices-hdd-ssd-nvme_en\|II-A-07 Storage Devices]], [[hpc-parallel-file-systems_en\|II-A-08 Parallel File Systems]] |
| Spreading the work | How do many programs, or many parts of one program, share the machines? | [[hpc-openmp-and-mpi_en\|II-A-06 OpenMP and MPI]] |

## 2. Reading order

Read them in this order if you're new to the topic:

1. [[hpc-floating-point-precision_en|II-A-02 Floating-Point Precision]]: FP64, FP32, FP16 and BF16, and how lower precision fails.
2. [[hpc-peak-flops-and-roofline_en|II-A-03 Peak FLOP/s and Roofline]]: SIMD, FMA, a worked peak calculation, and why bandwidth usually wins.
3. [[hpc-node-hardware-hierarchy_en|II-A-04 Node Hardware Hierarchy]]: cluster, node, socket, core and hardware thread.
4. [[hpc-numa-and-cache-coherence_en|II-A-05 NUMA and Cache Coherence]]: local versus remote memory, false sharing, `numactl`.
5. [[hpc-openmp-and-mpi_en|II-A-06 OpenMP and MPI]]: shared and distributed memory, and a hybrid Slurm job.
6. [[hpc-storage-devices-hdd-ssd-nvme_en|II-A-07 Storage Devices]]: HDD, SATA SSD and NVMe, and NVMe over Fabrics.
7. [[hpc-parallel-file-systems_en|II-A-08 Parallel File Systems]]: Lustre, Storage Scale, BeeGFS and CephFS compared.

## 3. Where each term is explained

If you meet an unfamiliar term, look it up here and follow the link to its explanation.

| Term | Note and section |
|---|---|
| SIMD, vector lanes, AVX-512, SVE | [[hpc-peak-flops-and-roofline_en#1. SIMD and vector width\|II-A-03 Peak FLOP/s §1]] |
| Machine epsilon, absorption, cancellation, mixed precision | [[hpc-floating-point-precision_en#2. How lower precision fails\|II-A-02 Floating point §2]] |
| FLOP, FMA, latency, throughput | [[hpc-peak-flops-and-roofline_en#2. FLOPs, FMA, latency and throughput\|II-A-03 Peak FLOP/s §2]] |
| Arithmetic intensity, machine balance, STREAM triad | [[hpc-peak-flops-and-roofline_en#4. Roofline: will the program reach the peak?\|II-A-03 Peak FLOP/s §4]] |
| Socket, CPU package, core, SMT / Hyper-Threading | [[hpc-node-hardware-hierarchy_en#2. Terms\|II-A-04 Hierarchy §2]] |
| UMA, NUMA, Sub-NUMA Clustering, NPS | [[hpc-numa-and-cache-coherence_en#2. NUMA: Non-Uniform Memory Access\|II-A-05 NUMA §2]] |
| MESI, false sharing | [[hpc-numa-and-cache-coherence_en#3. Cache coherence and false sharing\|II-A-05 NUMA §3]] |
| First touch, pinning, `numactl` | [[hpc-numa-and-cache-coherence_en#4. Working with NUMA in practice\|II-A-05 NUMA §4]] |
| MPI rank, OpenMP thread, `MPI_THREAD_FUNNELED` | [[hpc-openmp-and-mpi_en#1. Choosing a model\|II-A-06 OpenMP and MPI §1]] |
| SATA/AHCI versus NVMe queues, NVMe-oF | [[hpc-storage-devices-hdd-ssd-nvme_en#3. Why NVMe is faster than SATA\|II-A-07 Storage devices §3]] |
| Striping, metadata server, scratch tier | [[hpc-parallel-file-systems_en#1. Why parallel filesystems exist\|II-A-08 Parallel FS §1]] |
| MGS/MDS/OSS, MDT/OST, DNE, Data-on-MDT | [[hpc-parallel-file-systems_en#3. Lustre\|II-A-08 Parallel FS §3]] |
| RADOS, OSD, MON, MGR, CRUSH | [[hpc-parallel-file-systems_en#6. Ceph and CephFS\|II-A-08 Parallel FS §6]] |
