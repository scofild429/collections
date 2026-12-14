---
title: "II.B.01 HPC 节点硬件层次"
unlisted: true
permalink: notes/hpc/hpc_node_hardware_hierarchy_zh
---

[[hpc-node-hardware-hierarchy_en|II.B.01 English]] · [[computing/hpc/memory/index|II.B.00 节点内存]] · [[hpc-overview_zh|II.A.01 HPC 总览]]

本篇说明从整个集群到操作系统调度的硬件线程之间有哪些层次，以及每个名称的含义。内存如何挂在这些层次上，见 [[hpc-numa-and-cache-coherence_zh|II.B.02 NUMA 与缓存一致性]]；程序如何分布到这些层次上，见 [[hpc-openmp-and-mpi_zh|II.C.01 OpenMP 与 MPI]]。

## 1. 从集群到硬件线程

```mermaid
flowchart TD
  CL["集群"] --> N["节点：一台服务器，一个操作系统实例"]
  N --> SO["插槽：CPU 封装，含一个或多个 die / chiplet"]
  N --> ACC["加速器（GPU），经 PCIe / NVLink 连接"]
  N --> NIC["网络接口（InfiniBand、Ethernet/RoCE）→ 其他节点"]
  SO --> NU["NUMA 域：内存控制器 + 本地 DRAM"]
  SO --> L3["共享末级缓存（L3）"]
  SO --> CO["核心：独占 L1/L2 缓存、向量 + FMA 单元"]
  CO --> HT["硬件线程（SMT），例如每核 2 个"]
```

网络接口把节点连接起来；RoCE 的讲解见 [[rdma-roce-overview_zh|IV.K.01 RDMA 与 RoCE]]。

## 2. 术语

| 术语 | 含义 |
|---|---|
| 集群 | 由高速网络连接、统一管理（调度器、共享文件系统）的许多节点。各节点不必完全相同。 |
| 计算节点 | 运行自己操作系统的一台服务器；Slurm 等批处理调度器分配资源的单位。 |
| 主板 | 承载插槽、内存插槽和 I/O 的电路板。通常每节点一块；高密度机箱（如“2U4N”）装有多个节点，每个节点有自己的主板。 |
| 插槽（socket） | 安装一个 CPU 封装的物理插座。 |
| CPU 封装 | 物理处理器：核心、缓存、内存控制器和 I/O。可能包含多个 die（例如 AMD EPYC 的 chiplet）。 |
| 核心 | 独立的执行单元，有自己的寄存器、L1/L2 缓存和向量单元。 |
| 逻辑 CPU / 硬件线程 | 操作系统调度的对象。启用 SMT 时，多个硬件线程共享一个核心的执行单元。 |

## 3. SMT 与内存控制器

- Intel **超线程（Hyper-Threading）** 是 SMT 的一种实现，通常每核 2 个线程。SMT 有助于掩盖停顿，但不会让算力翻倍；对受 FLOP 限制的 HPC 代码，常常关闭或不使用（见 [[hpc-peak-flops-and-roofline_zh#3. 理论峰值 FLOP/s|II.A.03 为什么它不增加峰值 FLOP/s]]）。
- 现代 CPU 采用**集成内存控制器**。过去由独立“北桥”承担内存控制器的设计已成为历史。
