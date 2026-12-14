---
title: "II.B.01 HPC Node Hardware Hierarchy"
permalink: notes/hpc/hpc_node_hardware_hierarchy_en
---

[[hpc-node-hardware-hierarchy_zh|II.B.01 中文版]] · [[computing/hpc/memory/index|II.B.00 Node memory]] · [[hpc-overview_en|II.A.01 HPC Overview]]

The layers between a whole cluster and the hardware thread the OS schedules, and what each name means. How memory is attached to these layers is in [[hpc-numa-and-cache-coherence_en|II.B.02 NUMA and Cache Coherence]]; how programs spread over them is in [[hpc-openmp-and-mpi_en|II.C.01 OpenMP and MPI]].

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

The network interface connects nodes; RoCE is explained in [[rdma-roce-overview_en|IV.K.01 RDMA and RoCE]].

## 2. Terms

| Term | Meaning |
|---|---|
| Cluster | Many nodes connected by a fast network and managed together (scheduler, shared filesystems). Nodes need not be identical. |
| Compute node | One server running its own OS; the unit a batch scheduler such as Slurm allocates. |
| Motherboard | Board holding the sockets, memory slots, and I/O. Usually one per node; a dense chassis (e.g. "2U4N") holds several nodes, each with its own board. |
| Socket | Physical slot for one CPU package. |
| CPU package | The physical processor: cores, caches, memory controllers, and I/O. May contain several dies (e.g. AMD EPYC chiplets). |
| Core | An independent execution unit with its own registers, L1/L2 caches, and vector units. |
| Logical CPU / hardware thread | What the OS schedules. With SMT, several share one core's execution units. |

## 3. SMT and memory controllers

- Intel **Hyper-Threading** is one SMT implementation, usually 2 threads per core. SMT helps hide stalls but does not double compute; for FLOP-bound HPC codes it is often disabled or left unused (see [[hpc-peak-flops-and-roofline_en#3. Theoretical peak FLOP/s|II.A.03 why it adds no peak FLOP/s]]).
- Modern CPUs have **integrated memory controllers**. The old design with a separate "northbridge" memory controller is historical.
