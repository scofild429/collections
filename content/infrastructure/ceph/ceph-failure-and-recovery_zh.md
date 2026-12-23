---
title: "III-E-06 故障恢复"
unlisted: true
permalink: ceph/ceph_failure_and_recovery_zh
---

[[ceph-failure-and-recovery_en|III-E-06 English]] · [[infrastructure/ceph/index|III-E Ceph]] · [[ceph-overview_zh|III-E-01 Ceph 总览]]

Ceph 把你的数据在不同的机器上存好几份。一块磁盘或一整台机器坏掉时，Ceph 用剩下的副本继续读写，并悄悄地在别处做出新的副本。所有修复工作都是一个 **归置组**（placement group，PG，一组对象的集合）一个归置组地做。

这一篇讲故障之后依次会发生什么、一个 PG 需要几份副本才能继续工作、为什么一台机器坏了只影响它自己的 PG、每类事件修复什么，以及集群、OSD 和 PG 各种状态的意思。这一篇对应 *Ceph at a glance* 海报的面板 ④、⑥ 和 *Ceph administration* 速查表中的状态表。放置相关的概念（PG、CRUSH、size、min_size）见 [[ceph-data-placement_zh|III-E-05 数据放置]]。

![III-E-02 Ceph at a glance 面板 ④（英文）：一台主机宕机，只影响它的 PG](ceph_structure.svg)

## 1. 故障的时间线

面板 ⑥（`ceph_structure.pdf` 第 2 页）：

```mermaid
flowchart LR
    A["OSD / 主机宕机"] --> B["PG 降级：I/O 继续"] --> C["10 分钟后：标记为 out"] --> D["backfill：在别处重建副本"]
```

这 10 分钟来自 `mon_osd_down_out_interval`（600 秒）。一块停了的磁盘（OSD）在这段时间里仍被算作 *in*，所以一次快速重启不会引发完整的重建。在幕后，剩下的副本会互相核对一遍（**peering**），商定最新的版本，然后复制缺失的部分（recovery 或 backfill）。

## 2. 剩余副本数与 PG 状态

对一个 size 3、min_size 2 的池：

| 剩余副本 | PG 状态 | 影响 |
|---:|---|---|
| 3 | active+clean | 正常 |
| 2 | active+degraded | 读写照常；缺的那份副本正在重建 |
| 1 | inactive | 这个 PG 的读写停下，直到有副本回来 |
| 0 | down / incomplete | 这个 PG 里的数据都读不到。只有这些 OSD 一个也恢复不了时，数据才真的丢失 |

## 3. 一台主机宕机：只影响它的 PG

面板 ④：三份副本（size 3），同一台机器上绝不放两份（故障域 = 主机），机器 B（osd.3、osd.4）坏了。图里画的五个 PG 中，PG 2.0a、2.0c 和 5.1d 在机器 B 上有副本，变成 **degraded · I/O OK**；PG 2.0b 和 5.1c 在那里没有副本，保持 **active+clean**。

每个 PG 在每台机器上最多一份副本，所以丢了机器 B 还剩 3 份中的 2 份。这些 PG 以 **active+degraded** 运行，用户察觉不到。其他所有 PG 完全不受影响。大约 10 分钟后，丢失的副本会在机器 A、C 或 D 上重建。

## 4. 修复或迁移什么

| 事件 | 修复 / 迁移的内容 |
|---|---|
| 定期检查（scrub）或读取时发现错误 | 只有那一个对象 |
| 一块磁盘（OSD）短暂 down | 只有这段时间里改过的对象（recovery） |
| 一块磁盘 out 或坏了 | 它的所有 PG，在其他磁盘上重建；只复制真实的数据 |
| 加了一块磁盘，或放置规则变了 | 整个 PG 搬家（backfill = 再平衡） |

## 5. 集群、OSD 与 PG 状态

摘自 *Ceph administration* 速查表第 1 页：

| 集群与 OSD | 含义 |
|---|---|
| `HEALTH_WARN` | 有东西降级了或有风险，但读写仍然正常 |
| `HEALTH_ERR` | 数据访问不到或处于危险中：马上处理 |
| up / down | OSD 程序是否在运行、能不能连上 |
| in / out | OSD 是否被用来存数据 |
| nearfull / full | 用到 85 % 时警告；到 95 % 时挡住所有写入 |
| noout | 一个开关：停了的 OSD 仍算 “in”，所以什么都不搬 |

| PG 健康或正在迁移 | 含义 |
|---|---|
| active | PG 正在处理读写 |
| clean | 每一份副本都在，而且都在正确的 OSD 上 |
| peering | OSD 们正在商定这个 PG 里装的是什么；读写短暂等待 |
| degraded | 缺了一些副本；读写继续 |
| undersized | 副本数少于池要求的数量 |
| remapped | PG 还不在放置规则（CRUSH）想要的位置；数据正在搬 |

| PG 正在恢复或已损坏 | 含义 |
|---|---|
| backfilling | 把整个 PG 复制到一个新的或回来的 OSD 上 |
| recovering | 把一份过时的副本补上最近的写入 |
| backfill_toofull | 目标 OSD 太满：加磁盘或腾出空间 |
| inconsistent | 检查发现副本之间对不上：修复它 |
| stale | 没有 OSD 报告这个 PG 的情况；持有它的 OSD 可能已经 down 了 |
| incomplete / down | 它需要的 OSD 不见了：把它们弄回来 |

目标是所有 PG 都处于 **active+clean**。列出、查询和修复 PG 的命令见 [[ceph-osd-pool-and-pg-administration_zh#3. 归置组：状态、scrub 与修复|III-E-18 PG 管理]]。

## 6. 设计规则

- **维护之前：**`ceph osd set noout`，这样重启不会引发重建（[[ceph-cluster-operations_zh#5. 维护标志、恢复与升级|III-E-17 维护标志]]）。
- **机器要比副本多**（size 3 至少 4 台，纠删码要多于 k+m 台），这样坏掉的机器上的副本才有地方去。
- **池** 的设置决定保护 *什么*。**OSD 和集群** 的设置决定修复 *多快*。
- 重建时很多 OSD 同时参与，所以比重建一个 RAID 阵列快得多。
