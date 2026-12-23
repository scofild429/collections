---
title: "II-A-01 HPC 总览"
unlisted: true
permalink: notes/hpc/hpc_overview_zh
---

[[hpc-overview_en|II-A-01 English]] · [[computing/hpc/index|II-A HPC]]

**HPC**（高性能计算，high-performance computing）就是把很多台强大的电脑放在一起，解决很大的计算问题，比如天气预报、物理模拟或者训练 AI 模型。这样一套系统叫 **集群**（cluster），里面的每台电脑叫一个 **节点**（node）。一个集群实际能跑多快，取决于三件事。**计算**：处理器核心每秒能做多少次运算。**内存**：内存能不能足够快地把数据送给它们。**存储**：成千上万个程序能不能同时读写文件。

这一篇把每个限制对应到讲解它的笔记，并建议一个阅读顺序。这些笔记讲的是这类系统一般怎么工作，不针对任何一个具体的计算中心。

## 1. 限制速度的三个因素

```mermaid
flowchart LR
  ST["存储<br/>磁盘、并行文件系统"] -->|"读入输入、写出结果"| ME["内存<br/>DRAM、缓存、NUMA 域"]
  ME -->|"每秒字节数"| CO["计算<br/>核心、SIMD 与 FMA 单元"]
  CO -->|"FLOP/s"| AP["应用的实际速度"]
```

数据从左往右流动，最慢的那一环决定速度，就像水管最细的地方决定水流。大多数程序慢，是被内存送数据的速度（**带宽**，bandwidth）拖住了，而不是因为核心算得不够快（见 [[hpc-peak-flops-and-roofline_zh#4. Roofline：程序能达到峰值吗？|II-A-03 Roofline 模型]]）。一个 **FLOP** 是对一个小数做的一次运算（浮点运算），所以 FLOP/s 衡量的是计算速度。

| 限制 | 要回答的问题 | 讲解位置 |
|---|---|---|
| 计算 | 核心每秒能做多少次运算（FLOP）？ | [[hpc-peak-flops-and-roofline_zh\|II-A-03 峰值 FLOP/s 与 Roofline]]、[[hpc-floating-point-precision_zh\|II-A-02 浮点精度]] |
| 内存 | 内存能不能足够快地送来数字？要从多远的地方送来？ | [[hpc-node-hardware-hierarchy_zh\|II-A-04 节点硬件层次]]、[[hpc-numa-and-cache-coherence_zh\|II-A-05 NUMA 与缓存一致性]] |
| 存储 | 成千上万个进程能不能同时读写？ | [[hpc-storage-devices-hdd-ssd-nvme_zh\|II-A-07 存储设备]]、[[hpc-parallel-file-systems_zh\|II-A-08 并行文件系统]] |
| 分配工作 | 很多个程序，或者一个程序的很多部分，怎样共用这些机器？ | [[hpc-openmp-and-mpi_zh\|II-A-06 OpenMP 与 MPI]] |

## 2. 阅读顺序

如果你刚接触这个主题，就按这个顺序读：

1. [[hpc-floating-point-precision_zh|II-A-02 浮点精度]]：FP64、FP32、FP16 和 BF16，以及低精度如何出错。
2. [[hpc-peak-flops-and-roofline_zh|II-A-03 峰值 FLOP/s 与 Roofline]]：SIMD、FMA、一个峰值计算实例，以及为什么带宽通常才是瓶颈。
3. [[hpc-node-hardware-hierarchy_zh|II-A-04 节点硬件层次]]：集群、节点、插槽、核心和硬件线程。
4. [[hpc-numa-and-cache-coherence_zh|II-A-05 NUMA 与缓存一致性]]：本地与远程内存、伪共享、`numactl`。
5. [[hpc-openmp-and-mpi_zh|II-A-06 OpenMP 与 MPI]]：共享内存与分布式内存，以及一个混合 Slurm 作业。
6. [[hpc-storage-devices-hdd-ssd-nvme_zh|II-A-07 存储设备]]：HDD、SATA SSD、NVMe，以及 NVMe over Fabrics。
7. [[hpc-parallel-file-systems_zh|II-A-08 并行文件系统]]：Lustre、Storage Scale、BeeGFS 和 CephFS 的比较。

## 3. 术语索引

如果遇到不熟悉的术语，就在这里查，然后跟着链接去看它的解释。

| 术语 | 所在笔记与章节 |
|---|---|
| SIMD、向量通道、AVX-512、SVE | [[hpc-peak-flops-and-roofline_zh#1. SIMD 与向量宽度\|II-A-03 峰值 §1]] |
| 机器精度、吸收、相消、混合精度 | [[hpc-floating-point-precision_zh#2. 低精度的失效方式\|II-A-02 浮点 §2]] |
| FLOP、FMA、延迟、吞吐量 | [[hpc-peak-flops-and-roofline_zh#2. FLOP、FMA、延迟与吞吐量\|II-A-03 峰值 §2]] |
| 算术强度、机器平衡点、STREAM triad | [[hpc-peak-flops-and-roofline_zh#4. Roofline：程序能达到峰值吗？\|II-A-03 峰值 §4]] |
| 插槽、CPU 封装、核心、SMT / 超线程 | [[hpc-node-hardware-hierarchy_zh#2. 术语\|II-A-04 层次 §2]] |
| UMA、NUMA、Sub-NUMA Clustering、NPS | [[hpc-numa-and-cache-coherence_zh#2. NUMA：非一致内存访问\|II-A-05 NUMA §2]] |
| MESI、伪共享 | [[hpc-numa-and-cache-coherence_zh#3. 缓存一致性与伪共享\|II-A-05 NUMA §3]] |
| 首次访问（first touch）、绑核、`numactl` | [[hpc-numa-and-cache-coherence_zh#4. 实践中的 NUMA\|II-A-05 NUMA §4]] |
| MPI rank、OpenMP 线程、`MPI_THREAD_FUNNELED` | [[hpc-openmp-and-mpi_zh#1. 选择编程模型\|II-A-06 OpenMP 与 MPI §1]] |
| SATA/AHCI 与 NVMe 队列、NVMe-oF | [[hpc-storage-devices-hdd-ssd-nvme_zh#3. NVMe 为什么比 SATA 快\|II-A-07 存储设备 §3]] |
| 条带化、元数据服务器、scratch 层 | [[hpc-parallel-file-systems_zh#1. 为什么需要并行文件系统\|II-A-08 并行文件系统 §1]] |
| MGS/MDS/OSS、MDT/OST、DNE、Data-on-MDT | [[hpc-parallel-file-systems_zh#3. Lustre\|II-A-08 并行文件系统 §3]] |
| RADOS、OSD、MON、MGR、CRUSH | [[hpc-parallel-file-systems_zh#6. Ceph 与 CephFS\|II-A-08 并行文件系统 §6]] |
