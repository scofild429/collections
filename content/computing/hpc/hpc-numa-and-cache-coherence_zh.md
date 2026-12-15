---
title: "II-A-05 NUMA 与缓存"
unlisted: true
permalink: notes/hpc/hpc_numa_and_cache_coherence_zh
---

[[hpc-numa-and-cache-coherence_en|II-A-05 English]] · [[computing/hpc/index|II-A HPC]] · [[hpc-overview_zh|II-A-01 HPC 总览]]

在一台大服务器里，并不是所有内存离每个处理器核心都一样近。有的内存就在核心旁边，有的挨着另一块处理器芯片，远的那些访问起来更慢。这一篇讲一个核心的数据实际放在哪里，各个核心手里的数据副本怎么保持一致，以及在 Linux 上怎么让工作和数据待在一起。这里提到的部件（插槽、核心、SMT）的解释见 [[hpc-node-hardware-hierarchy_zh|II-A-04 节点硬件层次]]。为什么内存速度这么重要，见 [[hpc-peak-flops-and-roofline_zh#4. Roofline：程序能达到峰值吗？|II-A-03 Roofline 模型]]。

## 1. UMA：一致内存访问

在 **UMA** 设计里，每个核心访问内存的任何部分，**等待时间（延迟）和速度（带宽）都差不多**。以前所有处理器共用一条通往内存的连接（总线）的多处理器电脑，就是这样工作的。

不要把 UMA 和“统一内存”搞混。统一内存指处理器和显卡芯片共用一池内存（比如 Apple silicon 或 CUDA Unified Memory），那是另一回事。

## 2. NUMA：非一致内存访问

在 **NUMA** 设计里，内存被分成几个区域，叫 **NUMA 节点**，每个区域连着自己的一组核心。访问自己的区域（本地内存）比访问别的组的区域（远程内存）快。这就像一个有好几个分馆的图书馆：在自己的分馆借书很快，从别的分馆调一本书就要久一些。参见 [Linux NUMA 文档](https://docs.kernel.org/mm/numa.html)。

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

- 在一台典型的有两块处理器芯片（两个插槽）的服务器里，每块芯片有自己的内存控制器和自己的内存（DRAM）。远程访问要经过芯片之间的连接（Intel UPI、AMD Infinity Fabric）。这是硬件自己完成的，不需要另一块芯片上的程序帮忙转数据。数据甚至可能来自另一个核心的缓存，而不是来自内存。
- **一个插槽不一定就是一个 NUMA 节点。** Intel 的 *Sub-NUMA Clustering* 和 AMD EPYC 的 *NPS2/NPS4* 会把一块芯片分成好几个节点。
- 反过来，有些 NUMA 节点**只有内存、没有核心**。通过 CXL 接上的内存，或者 flat 模式下的 HBM（非常快的堆叠内存），就会表现成这样。

## 3. 缓存一致性与伪共享

每个核心都会把最近用过的数据复制一份，放在自己小而快的内存里，也就是它的 **缓存**（cache）。缓存按一块块的 **缓存行**（cache line）来工作。如果两个核心都有同一行的副本，其中一个改了它，另一份副本就过时了。**缓存一致性**（cache coherence）就是硬件让所有副本保持一致的办法。在常见的设计里（MESI 及其变体），一次写会 **作废**（invalidate）其他核心的副本，它们下次读的时候再重新取这一行。

这带来两个实际的结果：

| 结果 | 说明 |
|---|---|
| **伪共享（false sharing）** | 一致性是以整个缓存行为单位的，通常是 64 字节。如果两个线程写的是*不同*的变量，但它们碰巧在同一行里，这一行就会在两个缓存之间来回跳，程序慢得像爬一样。解决办法是把每个线程的数据隔开，让它独占自己的一行（填充或对齐）。 |
| 一致性**不是同步** | 它不能让一连串步骤像一个不可打断的步骤那样完成，也不能保证它们按固定顺序进行。要做到这些，得用原子操作、锁，以及你所用编程语言的规则（见 [[c-posix-threads_zh\|V-A-04 POSIX 线程]]）。 |

## 4. 实践中的 NUMA

1. **让线程靠近它的数据。** Linux 按页来分配内存。默认情况下，它把一页放在第一个写它的线程所在的 NUMA 节点上（**首次访问**，first touch）。所以填充数据时要并行地填，而且要由之后处理这些数据的那批线程来填。参见 [Linux NUMA 内存策略](https://docs.kernel.org/admin-guide/mm/numa_memory_policy.html)。
2. **绑定线程。** 如果首次访问之后 Linux 把一个线程挪到了别的核心上，它的数据一下子就变成远程的了。绑定（把每个线程固定在一个核心上）只有在内存也放到对应位置时才有用。
3. **看看机器真实的布局**，不要靠猜：

```bash
lscpu                                # 插槽、核心、线程、缓存、NUMA 节点
lscpu -e=CPU,CORE,SOCKET,NODE        # 每个逻辑 CPU 属于哪里
numactl --hardware                   # 节点、各自的内存和距离矩阵
numastat                             # 各节点的分配命中/未命中
```

`numactl` 和 `numastat` 来自 `numactl` 软件包。要选择一个程序在哪里运行、它的内存放在哪里：

```bash
numactl --cpunodebind=0 --membind=0 ./app    # 在节点 0 上运行，只用节点 0 的内存
numactl --interleave=all ./app               # 把内存页分散到各节点（适合受带宽限制的共享数据）

# OpenMP：每核一个线程，紧凑排布
export OMP_PLACES=cores OMP_PROC_BIND=close
```

参见 [`numactl(8)`](https://man7.org/linux/man-pages/man8/numactl.8.html)。在 Slurm 下，怎么给一个混合 MPI 和 OpenMP 的作业绑核，见 [[hpc-openmp-and-mpi_zh#2. 混合 MPI + OpenMP 示例（Slurm）|II-A-06 OpenMP 与 MPI §2]]。
