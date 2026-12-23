---
title: "III-E-05 Ceph 数据放置"
unlisted: true
permalink: ceph/ceph_data_placement_zh
---

[[ceph-data-placement_en|III-E-05 English]] · [[infrastructure/ceph/index|III-E Ceph]] · [[ceph-overview_zh|III-E-01 Ceph 总览]]

不管你在 Ceph 里存的是文件、虚拟磁盘还是 S3 对象，它们都会被切成叫 **RADOS 对象** 的小块。每个对象都经过同一条链到达磁盘：**对象 → 池 → 归置组 → CRUSH → OSD → BlueStore → 磁盘**。

**池**（pool）定规矩（存几份副本之类）。**归置组**（placement group，PG）是 Ceph 当作一个单位来管理的一捆对象。**CRUSH** 是决定一个 PG 放在哪些磁盘上的公式。**OSD** 是照看一块磁盘的程序。

这一篇一步一步讲清楚。这一篇对应 *Ceph at a glance* 海报的面板 ①、③、⑧，以及 *Ceph administration* 速查表的“Data path”条带。

![III-E-02 Ceph at a glance（英文）：面板 ① 数据路径与面板 ③ 副本与纠删码](ceph_structure.svg)

## 1. 数据路径

```mermaid
flowchart TD
    I["接口：CephFS · RBD · RGW（用户看到的）"] -->|"切分为 RADOS 对象，默认每个 4 MB"| O["RADOS 对象（数据单位）"]
    O -->|"存入一个池，由接口 / 布局决定"| P["池（策略）"]
    P -->|"hash(对象名) mod pg_num → 恰好一个 PG"| G["归置组（管理单位）"]
    G -->|"CRUSH(PG id, 池的规则) → 有序的 OSD 集合"| C["CRUSH（放置算法）"]
    C -->|"每个 OSD 存一份完整副本（副本池）或一个分片（EC）"| D["OSD → BlueStore → 磁盘（硬件）"]
```

用 `ceph osd map POOL OBJ` 可以跟踪任何一个对象：它会打印出对象所在的 PG 和那个 PG 的 OSD。

## 2. 对象

- 每种使用 Ceph 的方式看到的东西不一样：**CephFS** 看到卷 → 组 → 子卷 → 文件；**RBD** 看到镜像（虚拟机磁盘、Kubernetes 卷）；**RGW** 看到 S3 / Swift 存储桶和里面的对象。
- 它们都会被切成 **RADOS 对象**，默认每个 4 MiB。对象是 Ceph 放置、复制、检查和修复的最小单位。它有一个名字，并且只属于一个池。
- 对象的名字：在 CephFS 里形如 `10000000abc.00000001`，也就是 `<文件 inode>.<分片>`（inode 是文件的编号）；在 RBD 里是 `rbd_data.<image-id>.<分片>`，只有写进数据之后才会存在（镜像按需增长）。
- 对象按文件编号或镜像 ID 命名，而不是按路径，所以 **给文件改名不会搬动任何数据**。
- RADOS 对象是一个逻辑上的块，不是磁盘上的某个物理位置。

## 3. 池

池是一个有名字的容器，带着自己的保护规则，通常一种用途一个：

- **副本**（`size` / `min_size`）或 **纠删码**（k+m），见第 6 节；
- 一条 **CRUSH 规则**：什么东西上绝不能放两份副本（**故障域**，failure domain：一台机器、一个机架），以及用哪种磁盘；
- **`pg_num`**：PG 数量，由 PG 自动伸缩器调整；
- 一个**应用**标签：`rbd`、`cephfs` 或 `rgw`。

所有池共用全部 OSD；池并不把硬件分开。*Ceph Overview* 海报（第 04 节）在同样的六个 OSD 上并排画了四个示例池：`rgw.buckets.data`（RGW 数据池）、`rbd`（RBD 池）、`cephfs_metadata`（只能是副本池）和 `cephfs_data`。每个池都有自己的 PG（池 1 中的 PG 1.0、1.1 …，池 2 中的 PG 2.0 …，以此类推）、自己的 PG 数量、策略和 CRUSH 规则。创建和调整池的命令见 [[ceph-osd-pool-and-pg-administration_zh#2. 池、纠删码与配额|III-E-18 池相关命令]]。

## 4. 归置组

- PG 是一个池里的一个桶。Ceph 把对象名变成一个数字（**哈希**，hash），再除以 PG 的个数取余数：`hash(对象名) mod pg_num`。这样就选出恰好一个 PG。它的 ID 是 `<池>.<pg>`，比如 `4.1f` 或 `2.1f`。
- 一个 PG 装着许多文件或镜像的对象，但只来自它自己的池。
- **商定内容（peering）、修复、复制和检查，都是一个 PG 一个 PG 地做**，由 PG 的 **主 OSD** 带头。
- 目标是每个 OSD 大约 100 个 PG。

各部分之间是几对几的关系（海报上没有画成箭头）：

| 关系 | 数量 |
|---|---|
| OSD → PG | 1 → 多：约 100 个 PG，来自多个池 |
| 池 ↔ OSD | 多 ↔ 多：池共享所有 OSD |
| 文件 / 目录 ↔ PG | 多 ↔ 多，限于同一个池 |

## 5. CRUSH

- CRUSH 根据池的规则和一张集群地图（OSDMap）算出一个 PG 放在哪些 OSD 上。**没有查找表**，也没有可以去问的中心服务器：每台机器都能自己算。这是 Ceph 能长得这么大的一个重要原因。
- 每份副本放进不同的故障域（比如不同的机器）。例：`PG 4.1f → [osd.1 (primary), osd.9, osd.14]`。
- 结果是 PG 的 **up set**，比如 `[3, 7, 12]`。通常它也就是 **acting set**，也就是实际在为这个 PG 服务的 OSD：主 OSD 处理读写，并复制给其他 OSD。数据搬家的时候两者可能不一样，PG 就显示为 `remapped`（[[ceph-failure-and-recovery_zh#5. 集群、OSD 与 PG 状态|III-E-06 PG 状态]]）；`ceph pg map PGID` 会同时列出两者。
- CRUSH 是一种计算；数据从不经过它。
- 每个 OSD 是一个照看一块磁盘的程序，使用 BlueStore。OSD 程序负责复制、纠删码、peering、修复和检查。BlueStore（只管这一块磁盘）存储对象、它们的校验和与压缩。磁盘是机械硬盘、SSD 或 NVMe，以 4 KiB 为单位使用。所以 1 个 OSD = 1 块磁盘 + 1 个程序，一台机器运行很多个 OSD。
- **位衰减**（bit rot，数据在磁盘上慢慢变坏）：BlueStore 发现它，RADOS 用另一份副本修好它。

编辑规则、bucket 和设备类别的命令见 [[ceph-osd-pool-and-pg-administration_zh#4. CRUSH、均衡器与容量|III-E-18 CRUSH 相关命令]]。

## 6. 副本与纠删码

保护数据有两种办法。**副本**（replication）保留完整的拷贝。**纠删码**（erasure coding）把数据切成 k 块，再根据它们算出 m 块额外的“校验”块；k+m 块里随便有 k 块，就足以重建全部数据，有点像知道总和就能算出缺的那个数。两者都是池的设置，都以 PG 为单位工作。面板 ③ 画了以副本方式存放在 osd.1、osd.9 和 osd.14 上的 PG 4.1f（每个都保存 A B C），以及以纠删码方式存放的 PG 7.2a：数据块 D1–D4 在 osd.2、5、8、11 上，校验块 P1、P2 在 osd.13 和 osd.16 上。

| | 副本（size 3） | 纠删码（k=4, m=2） |
|---|---|---|
| 每个 OSD 存储 | PG 的一份完整副本 | PG 的一块（分片） |
| 用掉的磁盘空间 | 3× | 1.5× = (k+m) / k |
| 可以丢掉 | 2 份副本 | m = 2 块 |
| 读写继续的条件 | 至少 min_size = 2 份副本 | 至少 min_size = k+1 = 5 块 |
| 取舍 | 简单，修复快 | CPU 负担更重，写得更慢 |
| 典型用途 | RBD、元数据、小文件 | 大容量数据、归档、RGW |

## 7. 命名空间与归置组

*Ceph at a glance* 第 2 页（`ceph_structure.pdf`）的面板 ⑧。两者都对池做划分，但目的不同：

| | 命名空间 | PG |
|---|---|---|
| 是什么 | 池里一个有名字的分区 | Ceph 自己在池里给对象分的组 |
| 用来做什么 | 把数据隔开，控制谁能进来 | 把数据分散到各个 OSD（磁盘）上 |
| 由谁选 | 你 | Ceph 自动选 |
| 是否用于权限 | 是，例如 `allow rw pool=x namespace=team1` | 否 |

**命名空间说明 *谁* 可以使用数据。PG 说明数据存在 *哪里*。**两者毫不相干：一个命名空间的对象分散在许多 PG 里，一个 PG 也装着许多命名空间的对象。在面板里的池 `labpool` 中，命名空间 `team1`、`team2` 和默认命名空间在 PG 4.0–4.4 里都有对象。Kubernetes 命名空间又是另一回事，不是 Ceph/RADOS 命名空间。CephFS 用 RADOS 命名空间把子卷隔开（[[cephfs-structure-and-subvolumes_zh#2. 后端上的 CephFS|III-E-10 后端上的 CephFS]]）。
