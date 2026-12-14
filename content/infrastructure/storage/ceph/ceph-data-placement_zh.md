---
title: "III.E.05 Ceph 数据放置"
unlisted: true
permalink: ceph/ceph_data_placement_zh
---

[[ceph-data-placement_en|III.E.05 English]] · [[infrastructure/storage/ceph/index|III.E.00 Ceph]] · [[ceph-overview_zh|III.E.01 Ceph 总览]]

Ceph 的每种接口最终都落到 RADOS 对象上，而每个对象都经由同一条链落到磁盘：**对象 → 池 → 归置组 → CRUSH → OSD → BlueStore → 磁盘**。池设定策略，PG 是管理单位，RADOS 对象是数据单位，OSD 把数据存到磁盘上。本篇对应 *Ceph at a glance* 海报的面板 ①、③、⑧，以及 *Ceph administration* 速查表的“Data path”条带。

![III.E.02 Ceph at a glance（英文）：面板 ① 数据路径与面板 ③ 副本与纠删码](ceph_structure.svg)

## 1. 数据路径

```mermaid
flowchart TD
    I["接口：CephFS · RBD · RGW（用户看到的）"] -->|"切分为 RADOS 对象，默认每个 4 MB"| O["RADOS 对象（数据单位）"]
    O -->|"存入一个池，由接口 / 布局决定"| P["池（策略）"]
    P -->|"hash(对象名) mod pg_num → 恰好一个 PG"| G["归置组（管理单位）"]
    G -->|"CRUSH(PG id, 池的规则) → 有序的 OSD 集合"| C["CRUSH（放置算法）"]
    C -->|"每个 OSD 存一份完整副本（副本池）或一个分片（EC）"| D["OSD → BlueStore → 磁盘（硬件）"]
```

用 `ceph osd map POOL OBJ` 可以追踪任何对象：它会打印对象所在的 PG 及其 OSD。

## 2. 对象

- 各接口看到的东西不同：**CephFS** 卷 → 组 → 子卷 → 文件；**RBD** 镜像（虚拟机磁盘、Kubernetes 卷）；**RGW** S3 / Swift 存储桶及其中的对象。
- 它们都被切分为 **RADOS 对象**，默认每个 4 MiB。对象是 Ceph 放置、复制、scrub 和修复的最小单位。它有一个名字，并且只属于一个池。
- 命名：CephFS `10000000abc.00000001` = `<文件 inode>.<分片>`；RBD `rbd_data.<image-id>.<分片>`，写入后才存在（镜像是精简配置的）。
- 对象按 inode 或镜像 ID 命名，而不是按路径命名，所以**重命名不会移动任何数据**。
- RADOS 对象是逻辑单位，不是磁盘扇区。

## 3. 池

池是一个逻辑容器加一套保护策略，每种用途一个：

- **副本**（`size` / `min_size`）或**纠删码**（k+m），见第 6 节；
- 一条 **CRUSH 规则**：故障域（主机、机架）和设备类别；
- **`pg_num`**：PG 数量，由 PG 自动伸缩器调整；
- 一个**应用**标签：`rbd`、`cephfs` 或 `rgw`。

所有池共享全部 OSD；池并不划分硬件。*Ceph Overview* 海报（第 04 节）在同样的六个 OSD 上并排画了四个示例池：`rgw.buckets.data`（RGW 数据池）、`rbd`（RBD 池）、`cephfs_metadata`（只能是副本池）和 `cephfs_data`，每个池都有自己的 PG（池 1 中的 PG 1.0、1.1 …，池 2 中的 PG 2.0 …，以此类推）、自己的 PG 数量、策略和 CRUSH 规则。创建和调整池：[[ceph-osd-pool-and-pg-administration_zh#2. 池、纠删码与配额|III.E.18 池相关命令]]。

## 4. 归置组

- PG 是一个池内的哈希桶：`hash(对象名) mod pg_num` 选出恰好一个 PG。它的 ID 是 `<池>.<pg>`，例如 `4.1f` 或 `2.1f`。
- 一个 PG 包含许多文件或镜像的对象，但只来自同一个池。
- **Peering、recovery、backfill 和 scrub 都以 PG 为单位进行**，由 PG 的**主 OSD** 驱动。
- 目标约为每个 OSD 100 个 PG。

海报上没有画成箭头的数量关系：

| 关系 | 数量 |
|---|---|
| OSD → PG | 1 → 多：约 100 个 PG，来自多个池 |
| 池 ↔ OSD | 多 ↔ 多：池共享所有 OSD |
| 文件 / 目录 ↔ PG | 多 ↔ 多，限于同一个池 |

## 5. CRUSH

- CRUSH 根据池的规则和集群拓扑（OSDMap）计算 PG → OSD；**没有查找表**，也没有中心服务器。客户端自己计算放置位置。
- 每份副本落在不同的故障域（例如主机）。例：`PG 4.1f → [osd.1 (primary), osd.9, osd.14]`。
- 结果是 PG 的 **up set**，例如 `[3, 7, 12]`。通常它也就是 **acting set**，即实际为这个 PG 服务的 OSD：主 OSD 处理客户端 I/O，并复制给其余 OSD。数据迁移期间两者可能不同，PG 显示为 `remapped`（[[ceph-failure-and-recovery_zh#5. 集群、OSD 与 PG 状态|III.E.06 PG 状态]]）；`ceph pg map PGID` 会同时列出两者。
- CRUSH 是一种计算，而不是 I/O 代理。
- 每个 OSD 是一块磁盘上的一个守护进程，使用 BlueStore：OSD 守护进程（RADOS）负责复制、EC、peering、recovery 和 scrub；BlueStore（仅限这块磁盘）存储对象、校验和与压缩数据；磁盘是 HDD、SSD 或 NVMe，以 4 KiB 为单位分配。1 个 OSD = 1 块磁盘 + 1 个守护进程；一台主机运行多个 OSD。
- **静默损坏（bit rot）：**由 BlueStore 发现，由 RADOS 从另一份副本修复。

编辑规则、bucket 和设备类别：[[ceph-osd-pool-and-pg-administration_zh#4. CRUSH、均衡器与容量|III.E.18 CRUSH 相关命令]]。

## 6. 副本与纠删码

两者都是池的设置，都以 PG 为单位工作。面板 ③ 画了以副本方式存放在 osd.1、osd.9 和 osd.14 上的 PG 4.1f（每个都保存 A B C），以及以纠删码方式存放的 PG 7.2a：数据块 D1–D4 在 osd.2、5、8、11 上，校验块 P1、P2 在 osd.13 和 osd.16 上。

| | 副本（size 3） | 纠删码（k=4, m=2） |
|---|---|---|
| 每个 OSD 存储 | PG 的一份完整副本 | PG 的一个分片 |
| 占用的原始空间 | 3× | 1.5× = (k+m) / k |
| 可承受丢失 | 2 份副本 | m = 2 个分片 |
| I/O 持续的条件 | ≥ min_size = 2 份副本 | ≥ min_size = k+1 = 5 |
| 权衡 | 简单，恢复快 | CPU 开销更大，写入更慢 |
| 典型用途 | RBD、元数据、小文件 | 大容量数据、归档、RGW |

## 7. 命名空间与归置组

*Ceph at a glance* 第 2 页（`ceph_structure.pdf`）的面板 ⑧。两者都对池做划分，但目的不同：

| | 命名空间 | PG |
|---|---|---|
| 是什么 | 池的一个逻辑分区 | 池内部的一组对象 |
| 目的 | 隔离数据、控制访问 | 把数据分散到各个 OSD（磁盘） |
| 由谁选择 | 你 | Ceph 自动选择 |
| 是否用于权限 | 是，例如 `allow rw pool=x namespace=team1` | 否 |

**命名空间说明*谁*可以使用数据，PG 说明数据存在*哪里*。**两者相互独立：一个命名空间的对象分布在许多 PG 中，一个 PG 也包含许多命名空间的对象。在面板中的池 `labpool` 里，命名空间 `team1`、`team2` 和默认命名空间在 PG 4.0–4.4 中都有对象。Kubernetes 命名空间不是 Ceph/RADOS 命名空间。CephFS 用 RADOS 命名空间来隔离子卷（[[cephfs-structure-and-subvolumes_zh#2. 后端上的 CephFS|III.E.10 后端上的 CephFS]]）。
