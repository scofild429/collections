---
title: "III.E.06 Ceph 故障与恢复"
unlisted: true
permalink: ceph/ceph_failure_and_recovery_zh
---

[[ceph-failure-and-recovery_en|III.E.06 English]] · [[infrastructure/storage/ceph/index|III.E.00 Ceph]] · [[ceph-overview_zh|III.E.01 Ceph 总览]]

当磁盘或主机发生故障时，Ceph 用剩余的副本继续提供 I/O，并在别处重建缺失的副本。所有修复工作都以归置组为单位、在 RADOS 层完成。本篇说明故障的时间线、一个 PG 需要多少份副本、为什么一台主机故障只影响它自己的 PG、每类事件会修复什么，以及集群、OSD 和 PG 各种状态的含义。对应 *Ceph at a glance* 海报的面板 ④、⑥ 和 *Ceph administration* 速查表中的状态表。放置相关的概念（PG、CRUSH、size、min_size）见 [[ceph-data-placement_zh|III.E.05 数据放置]]。

![III.E.02 Ceph at a glance 面板 ④（英文）：一台主机宕机，只影响它的 PG](ceph_structure.svg)

## 1. 故障的时间线

面板 ⑥（`ceph_structure.pdf` 第 2 页）：

```mermaid
flowchart LR
    A["OSD / 主机宕机"] --> B["PG 降级：I/O 继续"] --> C["10 分钟后：标记为 out"] --> D["backfill：在别处重建副本"]
```

这 10 分钟就是 `mon_osd_down_out_interval`（600 秒）：down 的 OSD 在这段时间内仍然留在（*in*）数据放置中，所以一次快速重启不会触发完整重建。幕后的过程是：PG peering → 权威历史 → recovery / backfill。

## 2. 剩余副本数与 PG 状态

对于 size 3、min_size 2 的池：

| 剩余副本 | PG 状态 | 影响 |
|---:|---|---|
| 3 | active+clean | 正常 |
| 2 | active+degraded | I/O 正常，副本正在重建 |
| 1 | inactive | 该 PG 的 I/O 阻塞 |
| 0 | down / incomplete | 该 PG 中的数据丢失 |

## 3. 一台主机宕机：只影响它的 PG

面板 ④：size 3，故障域 = 主机，主机 B（osd.3、osd.4）故障。图中画的五个 PG 里，PG 2.0a、2.0c 和 5.1d 在主机 B 上有副本，变为 **degraded · I/O OK**；PG 2.0b 和 5.1c 在主机 B 上没有副本，保持 **active+clean**。

每个 PG 在每台主机上最多一份副本，所以主机 B 宕机后还剩 3 份中的 2 份：这些 PG 以 **active+degraded** 运行，客户端照常工作。其他 PG 完全不受影响。大约 10 分钟后，丢失的副本会在主机 A、C 或 D 上重建。

## 4. 修复或迁移什么

| 事件 | 修复 / 迁移的内容 |
|---|---|
| Scrub / 读取错误 | 只有那一个对象 |
| OSD 短暂 down | 只有在此期间被修改的对象（recovery） |
| OSD out / 损坏 | 它的 PG，在其他 OSD 上重建：只复制真实数据 |
| 新增 OSD、CRUSH 变更 | 整个 PG 迁移（backfill = 再平衡） |

## 5. 集群、OSD 与 PG 状态

摘自 *Ceph administration* 速查表第 1 页：

| 集群与 OSD | 含义 |
|---|---|
| `HEALTH_WARN` | 已降级或有风险，但 I/O 仍然可用 |
| `HEALTH_ERR` | 数据不可用或处于危险中：立即处理 |
| up / down | OSD 守护进程是否在运行且可达 |
| in / out | OSD 是否参与数据放置 |
| nearfull / full | OSD 用到 85 % 告警；95 % 阻止所有写入 |
| noout | 标志：down 的 OSD 仍保持 in；不做再平衡 |

| PG 健康或正在迁移 | 含义 |
|---|---|
| active | PG 正在处理客户端 I/O |
| clean | 所有副本都存在，并位于正确的 OSD 上 |
| peering | OSD 正在就 PG 内容达成一致；I/O 短暂等待 |
| degraded | 缺少部分副本；I/O 继续 |
| undersized | 副本数少于池的 size |
| remapped | acting set ≠ CRUSH 目标；数据正在迁移 |

| PG 正在恢复或已损坏 | 含义 |
|---|---|
| backfilling | 把整个 PG 复制到新的或重新加入的 OSD |
| recovering | 把最近的写入重放到过时的副本上 |
| backfill_toofull | 目标 OSD 太满：增加或腾出空间 |
| inconsistent | scrub 发现副本之间不一致：需要修复 |
| stale | 没有 OSD 上报该 PG；持有它的 OSD 可能已经 down |
| incomplete / down | 缺少必需的 OSD：让它们重新上线 |

目标是所有 PG 都处于 **active+clean**。列出、查询和修复 PG 的命令见 [[ceph-osd-pool-and-pg-administration_zh#3. 归置组：状态、scrub 与修复|III.E.18 PG 管理]]。

## 6. 设计规则

- **维护：**`ceph osd set noout` → 重启期间不重建（[[ceph-cluster-operations_zh#5. 维护标志、恢复与升级|III.E.17 维护标志]]）。
- **主机数要多于 size**（size 3 至少 4 台，EC 要多于 k+m 台），这样故障主机上的副本才有地方可去。
- **池**的设置 = 保护*什么*。**OSD / 集群**的设置 = 修复*多快*。
- 许多 OSD 并行重建 → 比 RAID 重建快得多。
