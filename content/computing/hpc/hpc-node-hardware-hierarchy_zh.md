---
title: "II-A-04 节点硬件"
unlisted: true
permalink: notes/hpc/hpc_node_hardware_hierarchy_zh
---

[[hpc-node-hardware-hierarchy_en|II-A-04 English]] · [[computing/hpc/index|II-A HPC]] · [[hpc-overview_zh|II-A-01 HPC 总览]]

一个计算集群是一层一层搭起来的，就像一个国家由城市、街道和房子组成。这一篇给每一层起名字，从整个集群，一直到操作系统分派工作的最小单位：硬件线程。内存是怎么接在这些层上的，见 [[hpc-numa-and-cache-coherence_zh|II-A-05 NUMA 与缓存一致性]]。程序怎么把工作分到这些层上，见 [[hpc-openmp-and-mpi_zh|II-A-06 OpenMP 与 MPI]]。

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

网卡把每个节点和其他节点连起来。其中一种很快的连接方式是 RoCE，讲解见 [[rdma-roce-overview_zh|IV-L-01 RDMA 与 RoCE]]。

## 2. 术语

| 术语 | 含义 |
|---|---|
| 集群 | 用高速网络连起来、当作一个系统来运行的许多节点，有共用的作业队列和共用的存储。各个节点不必完全一样。 |
| 计算节点 | 一台运行自己操作系统的服务器。它是 Slurm 这类作业调度器分给用户的单位。 |
| 主板 | 主电路板，上面有处理器插槽、内存插槽和各种接口。通常每个节点一块，但紧凑型机箱（比如“2U4N”）可以装好几个节点，每个节点有自己的主板。 |
| 插槽（socket） | 放一块处理器芯片的物理插座。 |
| CPU 封装 | 你能拿在手里的那块处理器芯片：核心、缓存、内存控制器和接口。它内部可能由好几块更小的芯片组成（比如 AMD EPYC 的“chiplet”）。 |
| 核心 | 一个独立的计算单元，有自己的小而极快的存储（寄存器和 L1/L2 缓存）和自己的运算单元。 |
| 逻辑 CPU / 硬件线程 | 操作系统分派工作的对象。启用 SMT 时，好几个硬件线程轮流使用一个核心的运算单元。 |

## 3. SMT 与内存控制器

- **SMT**（同时多线程，simultaneous multithreading）让一个核心在两条或更多条工作流之间来回切换。Intel 的版本叫 **超线程**（Hyper-Threading），通常每个核心 2 个线程。一条工作流等数据时，核心就去做另一条，浪费的时间少一些。但核心的运算单元并没有变多，所以算得并不会快一倍。对于受计算速度限制的 HPC 程序，SMT 常常被关掉或不用（见 [[hpc-peak-flops-and-roofline_zh#3. 理论峰值 FLOP/s|II-A-03 FLOP/s 与 Roofline §3]]）。
- 现代处理器把 **内存控制器做在了芯片里**。以前用一块单独的“北桥”芯片管内存的设计已经成为历史。
