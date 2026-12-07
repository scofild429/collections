---
title: "HPC Node Hardware Hierarchy"
---

# HPC Node Hardware Hierarchy

中文版：[[HPC_Node_Hardware_Hierarchy_ZH]] · Overview: [[HPC_Overview_EN|HPC Overview]]

The layers between a whole cluster and the hardware thread the OS schedules, and what each name means. How memory is attached to these layers is in [[HPC_NUMA_and_Cache_Coherence_EN|NUMA and Cache Coherence]]; how programs spread over them is in [[HPC_OpenMP_and_MPI_EN|OpenMP and MPI]].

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

The network interface connects nodes; RoCE is explained in [[RDMA_RoCE_Overview_EN|RDMA and RoCE]].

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

- Intel **Hyper-Threading** is one SMT implementation, usually 2 threads per core. SMT helps hide stalls but does not double compute; for FLOP-bound HPC codes it is often disabled or left unused (see [[HPC_Peak_FLOPS_and_Roofline_EN#3. Theoretical peak FLOP/s|why it adds no peak FLOP/s]]).
- Modern CPUs have **integrated memory controllers**. The old design with a separate "northbridge" memory controller is historical.
