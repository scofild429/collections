---
title: "II-A-07 HDD, SSD and NVMe"
permalink: notes/hpc/hpc_storage_devices_hdd_ssd_nvme_en
---

[[hpc-storage-devices-hdd-ssd-nvme_zh|II-A-07 中文版]] · [[computing/hpc/index|II-A HPC]] · [[hpc-overview_en|II-A-01 HPC Overview]]

Every storage system, however big, is built from single drives. This page compares how fast each kind of drive is, and explains why NVMe drives beat SATA drives by more than their faster connection alone would suggest. How many drives and servers are combined into one shared file system is in [[hpc-parallel-file-systems_en|II-A-08 Parallel File Systems]].

## 1. Medium versus interface

Two separate things are easy to mix up. **HDD and SSD describe what stores the data**: an HDD (hard disk drive) has spinning magnetic disks, and an SSD (solid-state drive) uses flash memory chips with no moving parts. **SATA, SAS and NVMe describe how the drive talks to the computer**: the connection and its rules. So an SSD can be a SATA, SAS or NVMe drive.

## 2. Device speeds

Two numbers matter. **Throughput** is how much data per second the drive can read in one long stream. **Latency** is how long it takes to fetch one small piece from a random place. **IOPS** (input/output operations per second) counts how many such small reads or writes it can do per second.

| Device | Sequential throughput | Random-access latency |
|---|---|---|
| HDD (7200 rpm) | ~150–280 MB/s | ~5–10 ms (≈ 100–200 random IOPS) |
| SATA SSD | ~550 MB/s (capped by the 6 Gb/s link) | tens of µs |
| NVMe SSD, PCIe 4.0 ×4 | up to ~7 GB/s | ~10–100 µs |
| NVMe SSD, PCIe 5.0 ×4 | up to ~14 GB/s | ~10–100 µs |

These numbers are rough. Real ones depend on the drive, on how many requests are waiting at once (the queue depth) and on the work being done. (1 ms is a thousandth of a second; 1 µs is a millionth.)

## 3. Why NVMe is faster than SATA

It's not just the faster connection:

| Reason | Detail |
|---|---|
| **Queues** | SATA (with its AHCI rules) has a single line of requests, 32 places long. NVMe allows up to ~64 K lines with up to ~64 K places each, usually one line per processor core. So the cores don't have to wait for each other to hand in requests. |
| **Simpler rules** | Each request needs less back-and-forth with the drive. See [why NVMe has lower latency](https://nvmexpress.org/faq-items/why-does-nvme-technology-have-lower-latency-than-sata-or-sas/). |

The drive copies data straight into memory by itself, without the processor's help (**DMA**, direct memory access). But it's still **block storage**: data is read and written in fixed-size blocks, not one number at a time like RAM. It also still needs a driver and some work from the processor.

## 4. NVMe over Fabrics

**NVMe over Fabrics (NVMe-oF)** sends the same NVMe requests over a network instead of a cable inside the computer. The network can be RDMA over InfiniBand or [[rdma-roce-overview_en|IV-L-01 RoCE]], TCP or Fibre Channel. A flash drive in another server then behaves almost like one inside your own. See [NVM Express specifications](https://nvmexpress.org/specifications/).

## 5. Rule of thumb

| Medium | Gives | Use for |
|---|---|---|
| HDD | Lots of space for little money | Archives, big files read from start to end |
| SSD | Fast answers and many operations per second | File lists and details (metadata), many small reads and writes, temporary working space (scratch) |
