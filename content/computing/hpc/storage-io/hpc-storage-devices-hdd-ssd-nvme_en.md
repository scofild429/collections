---
title: "II.D.01 Storage Devices: HDD, SSD and NVMe"
permalink: notes/hpc/hpc_storage_devices_hdd_ssd_nvme_en
---

[[hpc-storage-devices-hdd-ssd-nvme_zh|II.D.01 中文版]] · [[computing/hpc/storage-io/index|II.D.00 Storage I/O]] · [[hpc-overview_en|II.A.01 HPC Overview]]

The single drives that every storage system is built from: how fast each kind is, and why NVMe beats SATA by more than its link speed. How many drives and servers are combined into one shared filesystem is in [[hpc-parallel-file-systems_en|II.D.02 Parallel File Systems]].

## 1. Medium versus interface

**HDD/SSD is the storage medium; SATA/SAS/NVMe is the interface/protocol.** An SSD can be SATA, SAS, or NVMe.

## 2. Device speeds

| Device | Sequential throughput | Random-access latency |
|---|---|---|
| HDD (7200 rpm) | ~150–280 MB/s | ~5–10 ms (≈ 100–200 random IOPS) |
| SATA SSD | ~550 MB/s (capped by the 6 Gb/s link) | tens of µs |
| NVMe SSD, PCIe 4.0 ×4 | up to ~7 GB/s | ~10–100 µs |
| NVMe SSD, PCIe 5.0 ×4 | up to ~14 GB/s | ~10–100 µs |

These are order-of-magnitude figures; real numbers depend on the device, queue depth, and workload.

## 3. Why NVMe is faster than SATA

Beyond raw link speed:

| Reason | Detail |
|---|---|
| **Queues** | SATA/AHCI has 1 command queue of 32 entries. NVMe allows up to ~64 K I/O queues of up to ~64 K entries each, typically one per CPU core, so cores submit I/O without sharing a lock. |
| **Leaner protocol** | Fewer register accesses per command. See [why NVMe has lower latency](https://nvmexpress.org/faq-items/why-does-nvme-technology-have-lower-latency-than-sata-or-sas/). |

The drive transfers data by **DMA**, but it is still block storage: it is not load/store-addressable like RAM, and it still needs a driver and some CPU work.

## 4. NVMe over Fabrics

**NVMe over Fabrics (NVMe-oF)** carries the same protocol over a network (RDMA over InfiniBand or [[rdma-roce-overview_en|IV.K.01 RoCE]], TCP, or Fibre Channel), so remote flash behaves almost like a local drive. See [NVM Express specifications](https://nvmexpress.org/specifications/).

## 5. Rule of thumb

| Medium | Gives | Use for |
|---|---|---|
| HDD | Cheap capacity | Archives, large sequential data |
| SSD | Low latency and high IOPS | Metadata, small random I/O, scratch |
