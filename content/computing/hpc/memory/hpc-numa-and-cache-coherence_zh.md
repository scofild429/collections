---
title: "II.B.02 NUMA 与缓存一致性"
unlisted: true
permalink: notes/hpc/hpc_numa_and_cache_coherence_zh
---

[[hpc-numa-and-cache-coherence_en|II.B.02 English]] · [[computing/hpc/memory/index|II.B.00 节点内存]] · [[hpc-overview_zh|II.A.01 HPC 总览]]

本篇说明核心要用的数据在物理上位于哪里、为什么有些内存比另一些更慢、缓存如何保持一致，以及在 Linux 上怎样放置线程和内存页。文中的层次（插槽、核心、SMT）定义见 [[hpc-node-hardware-hierarchy_zh|II.B.01 节点硬件层次]]；带宽为什么如此重要，见 [[hpc-peak-flops-and-roofline_zh#4. Roofline：程序能达到峰值吗？|II.A.03 Roofline 模型]]。

## 1. UMA：一致内存访问

每个核心访问全部内存的**延迟和带宽大致相同**。经典的单总线对称多处理器就是 UMA。

不要把 UMA 和“统一内存”（CPU 与 GPU 共享同一内存池，如 Apple silicon 或 CUDA Unified Memory）混为一谈，那是另一个概念。

## 2. NUMA：非一致内存访问

内存被划分为若干**局部性域**（NUMA 节点）。访问本地节点比访问远程节点更快。参见 [Linux NUMA 文档](https://docs.kernel.org/mm/numa.html)。

```mermaid
flowchart LR
  subgraph S0["插槽 0 = NUMA 节点 0"]
    C0["核心 + 缓存"] --- M0["内存控制器"] --- D0["本地 DRAM"]
  end
  subgraph S1["插槽 1 = NUMA 节点 1"]
    C1["核心 + 缓存"] --- M1["内存控制器"] --- D1["本地 DRAM"]
  end
  C0 <-->|"插槽互连（UPI / Infinity Fabric）：远程访问"| C1
```

- 在典型的双路服务器中，每个插槽有自己的内存控制器和 DRAM。远程访问经过插槽互连（Intel UPI、AMD Infinity Fabric）。这由硬件处理，不需要另一颗 CPU 上的软件转发数据；缓存行甚至可能来自另一个核心的缓存，而不是 DRAM。
- **一个插槽不一定就是一个 NUMA 节点。** Intel *Sub-NUMA Clustering* 和 AMD EPYC *NPS2/NPS4* 会把一个插槽划分成多个节点。
- 反过来，CXL 挂接的内存或 flat 模式下的 HBM 会表现为**只有内存的 NUMA 节点**（没有 CPU）。

## 3. 缓存一致性与伪共享

缓存一致性保证每个核心看到的缓存行内容一致。在常见的基于失效的协议（MESI 及其变体）中，一次写会使其他核心中的副本**失效**；它们下次读取时再重新获取该缓存行。

两个实际后果：

| 后果 | 说明 |
|---|---|
| **伪共享（false sharing）** | 一致性以整个缓存行（通常 64 字节）为单位。如果两个线程写的是位于同一缓存行中的*不同*变量，该缓存行会在它们的缓存之间来回传递，性能急剧下降。解决办法是把每个线程的数据填充或对齐到缓存行大小。 |
| 一致性**不是同步** | 它不能让一系列操作变成原子的或有序的；为此要使用原子操作、锁和语言的内存模型（见 [[c-posix-threads_zh\|V.A.04 POSIX 线程]]）。 |

## 4. 实践中的 NUMA

1. **让线程靠近它的数据。** 在 Linux 默认策略下，内存页被放在第一次写它的线程所在的 NUMA 节点上（**首次访问，first touch**）。所以要用之后使用这些数据的同一批线程，并行地初始化数据。参见 [Linux NUMA 内存策略](https://docs.kernel.org/admin-guide/mm/numa_memory_policy.html)。
2. **绑定线程。** 如果线程在首次访问之后迁移，它的数据就变成了远程数据。反过来，只绑核而不配合相应的内存放置，同样没有帮助。
3. **查看真实拓扑**，不要凭假设：

```bash
lscpu                                # 插槽、核心、线程、缓存、NUMA 节点
lscpu -e=CPU,CORE,SOCKET,NODE        # 每个逻辑 CPU 属于哪里
numactl --hardware                   # 节点、各自的内存和距离矩阵
numastat                             # 各节点的分配命中/未命中
```

`numactl` 和 `numastat` 来自 `numactl` 软件包。控制放置的方法：

```bash
numactl --cpunodebind=0 --membind=0 ./app    # 在节点 0 上运行，只用节点 0 的内存
numactl --interleave=all ./app               # 把内存页分散到各节点（适合受带宽限制的共享数据）

# OpenMP：每核一个线程，紧凑排布
export OMP_PLACES=cores OMP_PROC_BIND=close
```

参见 [`numactl(8)`](https://man7.org/linux/man-pages/man8/numactl.8.html)。Slurm 下混合 MPI + OpenMP 作业的绑核示例见 [[hpc-openmp-and-mpi_zh#2. 混合 MPI + OpenMP 示例（Slurm）|II.C.01 OpenMP 与 MPI §2]]。
