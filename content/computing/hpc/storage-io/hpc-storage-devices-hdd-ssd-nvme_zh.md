---
title: "II.D.01 存储设备：HDD、SSD 与 NVMe"
unlisted: true
permalink: notes/hpc/hpc_storage_devices_hdd_ssd_nvme_zh
---

[[hpc-storage-devices-hdd-ssd-nvme_en|II.D.01 English]] · [[computing/hpc/storage-io/index|II.D.00 存储 I/O]] · [[hpc-overview_zh|II.A.01 HPC 总览]]

本篇讲所有存储系统都由之构成的单块驱动器：每种有多快，以及 NVMe 为什么比 SATA 快得不止链路速度那么多。许多驱动器和服务器如何组合成一个共享文件系统，见 [[hpc-parallel-file-systems_zh|II.D.02 并行文件系统]]。

## 1. 介质与接口

**HDD/SSD 是存储介质；SATA/SAS/NVMe 是接口/协议。** 一块 SSD 可以是 SATA、SAS 或 NVMe 接口。

## 2. 各类设备的速度

| 设备 | 顺序吞吐量 | 随机访问延迟 |
|---|---|---|
| HDD（7200 rpm） | ~150–280 MB/s | ~5–10 ms（≈ 100–200 随机 IOPS） |
| SATA SSD | ~550 MB/s（受 6 Gb/s 链路限制） | 数十 µs |
| NVMe SSD，PCIe 4.0 ×4 | 最高 ~7 GB/s | ~10–100 µs |
| NVMe SSD，PCIe 5.0 ×4 | 最高 ~14 GB/s | ~10–100 µs |

这些是数量级上的数字；实际数值取决于设备、队列深度和负载。

## 3. NVMe 为什么比 SATA 快

除了原始链路速度之外：

| 原因 | 说明 |
|---|---|
| **队列** | SATA/AHCI 只有 1 个 32 项的命令队列。NVMe 允许最多约 64 K 个 I/O 队列，每个最多约 64 K 项，通常每个 CPU 核心一个队列，因此各核心提交 I/O 时无需共享一把锁。 |
| **更精简的协议** | 每条命令需要的寄存器访问更少。参见 [为什么 NVMe 延迟更低](https://nvmexpress.org/faq-items/why-does-nvme-technology-have-lower-latency-than-sata-or-sas/)。 |

驱动器通过 **DMA** 传输数据，但它仍然是块存储：不能像 RAM 那样按 load/store 寻址，仍然需要驱动程序和一定的 CPU 工作。

## 4. NVMe over Fabrics

**NVMe over Fabrics（NVMe-oF）** 把同一协议承载在网络上（基于 InfiniBand 或 [[rdma-roce-overview_zh|IV.K.01 RoCE]] 的 RDMA、TCP 或光纤通道），使远程闪存的表现几乎和本地盘一样。参见 [NVM Express 规范](https://nvmexpress.org/specifications/)。

## 5. 经验法则

| 介质 | 提供 | 适用于 |
|---|---|---|
| HDD | 廉价的容量 | 归档、大块顺序数据 |
| SSD | 低延迟、高 IOPS | 元数据、小块随机 I/O、scratch |
