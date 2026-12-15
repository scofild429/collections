---
title: "II-A-04 Node Hardware"
permalink: notes/hpc/hpc_node_hardware_hierarchy_en
---

[[hpc-node-hardware-hierarchy_zh|II-A-04 中文版]] · [[computing/hpc/index|II-A HPC]] · [[hpc-overview_en|II-A-01 HPC Overview]]

A computing cluster is built in layers, like a country made of cities, streets and houses. This page names each layer, from the whole cluster down to the smallest unit of work the operating system hands out, the hardware thread. How memory is attached to these layers is in [[hpc-numa-and-cache-coherence_en|II-A-05 NUMA and Cache Coherence]]. How programs spread their work over them is in [[hpc-openmp-and-mpi_en|II-A-06 OpenMP and MPI]].

## 1. From cluster to hardware thread

```mermaid
flowchart TD
  CL["Cluster"] --> N["Node: one server, one OS instance"]
  N --> SO["Socket: CPU package, one or more dies / chiplets"]
  N --> ACC["Accelerators (GPUs) on PCIe / NVLink"]
  N --> NIC["Network interface (InfiniBand, Ethernet/RoCE) → other nodes"]
  SO --> NU["NUMA domain(s): memory controllers + local DRAM"]
  SO --> L3["Shared last-level cache (L3)"]
  SO --> CO["Core: own L1/L2 caches, vector + FMA units"]
  CO --> HT["Hardware threads (SMT), e.g. 2 per core"]
```

The network card links each node to the others. One fast kind of link, RoCE, is explained in [[rdma-roce-overview_en|IV-L-01 RDMA and RoCE]].

## 2. Terms

| Term | Meaning |
|---|---|
| Cluster | Many nodes linked by a fast network and run as one system, with a shared job queue and shared storage. The nodes don't all have to be the same. |
| Compute node | One server with its own operating system. It's the unit that a job scheduler such as Slurm hands out to users. |
| Motherboard | The main circuit board that holds the processor sockets, memory slots and connections. Usually one per node, but a compact case (for example "2U4N") can hold several nodes, each with its own board. |
| Socket | The physical slot that one processor chip sits in. |
| CPU package | The processor chip you can hold in your hand: cores, caches, memory controllers and connections. It may be made of several smaller chips inside (for example AMD EPYC "chiplets"). |
| Core | One independent calculating unit, with its own small, very fast memories (registers and L1/L2 caches) and its own math units. |
| Logical CPU / hardware thread | What the operating system hands work to. With SMT, several of them take turns on one core's math units. |

## 3. SMT and memory controllers

- **SMT** (simultaneous multithreading) lets one core switch between two or more streams of work. Intel's version is called **Hyper-Threading**, usually with 2 threads per core. When one stream waits for data, the core works on the other, so less time is wasted. But the core doesn't get more math units, so it can't calculate twice as fast. For HPC programs that are limited by calculating speed, SMT is often switched off or left unused (see [[hpc-peak-flops-and-roofline_en#3. Theoretical peak FLOP/s|II-A-03 why it adds no peak FLOP/s]]).
- Modern processors have their **memory controllers built in**. The old design with a separate "northbridge" chip for memory is history.
