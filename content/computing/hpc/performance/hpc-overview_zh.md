---
title: "II.A.01 HPC 总览：计算、内存与存储"
unlisted: true
permalink: notes/hpc/hpc_overview_zh
---

[[hpc-overview_en|II.A.01 English]] · [[computing/hpc/performance/index|II.A.00 计算性能]] · [[computing/hpc/index|II.A–D.– HPC]]

一台 HPC 系统实际能跑多快，取决于三件事：核心每秒能发出多少浮点运算（**计算**）、内存能否足够快地供给数据（**内存**）、以及能否大规模地读写数据（**存储**）。本篇把每个限制对应到讲解它的笔记，并给出阅读顺序。这些笔记讲的是通用体系结构，不针对任何具体的 HPC 中心。

## 1. 限制速度的三个因素

```mermaid
flowchart LR
  ST["存储<br/>磁盘、并行文件系统"] -->|"读入输入、写出结果"| ME["内存<br/>DRAM、缓存、NUMA 域"]
  ME -->|"每秒字节数"| CO["计算<br/>核心、SIMD 与 FMA 单元"]
  CO -->|"FLOP/s"| AP["应用的实际速度"]
```

最慢的一环决定速度。大多数程序受限于内存带宽，而不是算力（见 [[hpc-peak-flops-and-roofline_zh#4. Roofline：程序能达到峰值吗？|II.A.03 Roofline 模型]]）。

| 限制 | 要回答的问题 | 讲解位置 |
|---|---|---|
| 计算 | 核心每秒能发出多少次浮点运算？ | [[hpc-peak-flops-and-roofline_zh\|II.A.03 峰值 FLOP/s 与 Roofline]]、[[hpc-floating-point-precision_zh\|II.A.02 浮点精度]] |
| 内存 | 内存能否足够快地送来操作数？数据从哪里来？ | [[hpc-node-hardware-hierarchy_zh\|II.B.01 节点硬件层次]]、[[hpc-numa-and-cache-coherence_zh\|II.B.02 NUMA 与缓存一致性]] |
| 存储 | 成千上万个进程能否同时读写？ | [[hpc-storage-devices-hdd-ssd-nvme_zh\|II.D.01 存储设备]]、[[hpc-parallel-file-systems_zh\|II.D.02 并行文件系统]] |
| 分配工作 | 线程和进程如何共享整台机器？ | [[hpc-openmp-and-mpi_zh\|II.C.01 OpenMP 与 MPI]] |

## 2. 阅读顺序

1. [[hpc-floating-point-precision_zh|II.A.02 浮点精度]]：FP64、FP32、FP16 和 BF16，以及低精度如何出错。
2. [[hpc-peak-flops-and-roofline_zh|II.A.03 峰值 FLOP/s 与 Roofline]]：SIMD、FMA、一个峰值计算实例，以及为什么带宽通常才是瓶颈。
3. [[hpc-node-hardware-hierarchy_zh|II.B.01 节点硬件层次]]：集群、节点、插槽、核心和硬件线程。
4. [[hpc-numa-and-cache-coherence_zh|II.B.02 NUMA 与缓存一致性]]：本地与远程内存、伪共享、`numactl`。
5. [[hpc-openmp-and-mpi_zh|II.C.01 OpenMP 与 MPI]]：共享内存与分布式内存，以及一个混合 Slurm 作业。
6. [[hpc-storage-devices-hdd-ssd-nvme_zh|II.D.01 存储设备]]：HDD、SATA SSD、NVMe，以及 NVMe over Fabrics。
7. [[hpc-parallel-file-systems_zh|II.D.02 并行文件系统]]：Lustre、Storage Scale、BeeGFS 和 CephFS 的比较。

## 3. 术语索引

| 术语 | 所在笔记与章节 |
|---|---|
| SIMD、向量通道、AVX-512、SVE | [[hpc-peak-flops-and-roofline_zh#1. SIMD 与向量宽度\|II.A.03 峰值 §1]] |
| 机器精度、吸收、相消、混合精度 | [[hpc-floating-point-precision_zh#2. 低精度的失效方式\|II.A.02 浮点 §2]] |
| FLOP、FMA、延迟、吞吐量 | [[hpc-peak-flops-and-roofline_zh#2. FLOP、FMA、延迟与吞吐量\|II.A.03 峰值 §2]] |
| 算术强度、机器平衡点、STREAM triad | [[hpc-peak-flops-and-roofline_zh#4. Roofline：程序能达到峰值吗？\|II.A.03 峰值 §4]] |
| 插槽、CPU 封装、核心、SMT / 超线程 | [[hpc-node-hardware-hierarchy_zh#2. 术语\|II.B.01 层次 §2]] |
| UMA、NUMA、Sub-NUMA Clustering、NPS | [[hpc-numa-and-cache-coherence_zh#2. NUMA：非一致内存访问\|II.B.02 NUMA §2]] |
| MESI、伪共享 | [[hpc-numa-and-cache-coherence_zh#3. 缓存一致性与伪共享\|II.B.02 NUMA §3]] |
| 首次访问（first touch）、绑核、`numactl` | [[hpc-numa-and-cache-coherence_zh#4. 实践中的 NUMA\|II.B.02 NUMA §4]] |
| MPI rank、OpenMP 线程、`MPI_THREAD_FUNNELED` | [[hpc-openmp-and-mpi_zh#1. 选择编程模型\|II.C.01 OpenMP 与 MPI §1]] |
| SATA/AHCI 与 NVMe 队列、NVMe-oF | [[hpc-storage-devices-hdd-ssd-nvme_zh#3. NVMe 为什么比 SATA 快\|II.D.01 存储设备 §3]] |
| 条带化、元数据服务器、scratch 层 | [[hpc-parallel-file-systems_zh#1. 为什么需要并行文件系统\|II.D.02 并行文件系统 §1]] |
| MGS/MDS/OSS、MDT/OST、DNE、Data-on-MDT | [[hpc-parallel-file-systems_zh#3. Lustre\|II.D.02 并行文件系统 §3]] |
| RADOS、OSD、MON、MGR、CRUSH | [[hpc-parallel-file-systems_zh#6. Ceph 与 CephFS\|II.D.02 并行文件系统 §6]] |
