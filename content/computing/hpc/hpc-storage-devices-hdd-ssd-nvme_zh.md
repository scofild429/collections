---
title: "II-A-07 HDD、SSD 与 NVMe"
unlisted: true
permalink: notes/hpc/hpc_storage_devices_hdd_ssd_nvme_zh
---

[[hpc-storage-devices-hdd-ssd-nvme_en|II-A-07 English]] · [[computing/hpc/index|II-A HPC]] · [[hpc-overview_zh|II-A-01 HPC 总览]]

不管多大的存储系统，都是用一块块单独的硬盘搭起来的。这一篇比较各种硬盘有多快，并解释为什么 NVMe 硬盘比 SATA 硬盘快的程度，远不止它更快的连接所能解释的。很多块硬盘和服务器是怎么组合成一个共享文件系统的，见 [[hpc-parallel-file-systems_zh|II-A-08 并行文件系统]]。

## 1. 介质与接口

有两件不同的事情很容易搞混。**HDD 和 SSD 说的是用什么来存数据**：HDD（机械硬盘）里面是旋转的磁盘，SSD（固态硬盘）用的是闪存芯片，没有会动的部件。**SATA、SAS 和 NVMe 说的是硬盘怎么和电脑对话**：也就是连接方式和它的规则。所以一块 SSD 可以是 SATA、SAS 或 NVMe 的。

## 2. 各类设备的速度

有两个数字最重要。**吞吐量**（throughput）是硬盘在一长串连续读取中每秒能读多少数据。**延迟**（latency）是从一个随机位置取出一小块数据要花多长时间。**IOPS**（每秒输入/输出操作数）数的是它每秒能完成多少次这样的小读写。

| 设备 | 顺序吞吐量 | 随机访问延迟 |
|---|---|---|
| HDD（7200 rpm） | ~150–280 MB/s | ~5–10 ms（≈ 100–200 随机 IOPS） |
| SATA SSD | ~550 MB/s（被 6 Gb/s 的连接卡住） | 数十 µs |
| NVMe SSD，PCIe 4.0 ×4 | 最高 ~7 GB/s | ~10–100 µs |
| NVMe SSD，PCIe 5.0 ×4 | 最高 ~14 GB/s | ~10–100 µs |

这些都是大概的数字。实际数字取决于硬盘本身、同时排队等着的请求有多少（队列深度），以及在做什么样的工作。（1 ms 是千分之一秒；1 µs 是百万分之一秒。）

## 3. NVMe 为什么比 SATA 快

不只是因为连接更快：

| 原因 | 说明 |
|---|---|
| **队列** | SATA（用它的 AHCI 规则）只有一条请求队伍，长 32 个位置。NVMe 允许最多约 64 K 条队伍，每条最多约 64 K 个位置，通常每个处理器核心一条。所以各个核心交请求时不用互相等。 |
| **更简单的规则** | 每个请求需要和硬盘来回沟通的次数更少。参见 [为什么 NVMe 延迟更低](https://nvmexpress.org/faq-items/why-does-nvme-technology-have-lower-latency-than-sata-or-sas/)。 |

硬盘自己就能把数据直接复制进内存，不需要处理器帮忙（**DMA**，直接内存访问）。但它仍然是 **块存储**（block storage）：数据按固定大小的块来读写，而不是像内存那样一个数一个数地读写。它也仍然需要驱动程序，以及处理器做一些工作。

## 4. NVMe over Fabrics

**NVMe over Fabrics（NVMe-oF）** 把同样的 NVMe 请求通过网络发送，而不是通过电脑里面的线缆。这个网络可以是基于 InfiniBand 或 [[rdma-roce-overview_zh|IV-L-01 RoCE]] 的 RDMA、TCP 或光纤通道。这样另一台服务器上的闪存盘用起来几乎就像你自己电脑里的一样。参见 [NVM Express 规范](https://nvmexpress.org/specifications/)。

## 5. 经验法则

| 介质 | 能给你什么 | 用在哪里 |
|---|---|---|
| HDD | 花很少的钱得到很多空间 | 归档、从头读到尾的大文件 |
| SSD | 响应快，每秒能做很多次操作 | 文件列表和文件信息（元数据）、大量小读写、临时工作空间（scratch） |
