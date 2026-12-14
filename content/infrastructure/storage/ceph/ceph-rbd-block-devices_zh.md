---
title: "III.E.12 Ceph RBD 块设备"
unlisted: true
permalink: ceph/ceph_rbd_block_devices_zh
---

[[ceph-rbd-block-devices_en|III.E.12 English]] · [[infrastructure/storage/ceph/index|III.E.00 Ceph]] · [[ceph-overview_zh|III.E.01 Ceph 总览]]

RBD（RADOS Block Device）把一个池变成虚拟磁盘：由 4 MiB 对象组成的精简配置镜像，支持瞬时快照和写时复制克隆。只涉及 MON 和 OSD（灾备时另加 rbd-mirror）；客户端有内核驱动 krbd、librbd（QEMU）、rbd-nbd 和 Ceph CSI 驱动。本篇介绍镜像、快照和克隆，在 Linux 主机上映射镜像，备份，以及镜像复制到第二个集群。对应 *Ceph administration* 速查表的第 11、12 节。

![III.E.15 Ceph administration 速查表第 11、12 节（英文）：RBD](ceph_commands.svg)

## 1. 什么是 RBD

- 镜像是条带化分布在一个池的 RADOS 对象上的虚拟磁盘；对象只在写入后才存在（[[ceph-data-placement_zh#2. 对象|III.E.05 对象]]）。
- 块 I/O 直接从客户端发往 OSD。
- 客户端在镜像上放置自己的文件系统（ext4、XFS）。这种文件系统不感知集群：**永远不要在多台主机上以读写方式挂载同一个 ext4 RBD 镜像。**需要共享目录时请用 CephFS。
- 通过 Kubernetes CSI，一个 PVC 变成一个镜像 `csi-vol-…`，访问模式为 RWO（[[ceph-csi-on-kubernetes_zh#6. 通过 CSI 使用 CephFS 和 RBD|III.E.14 通过 CSI 使用 CephFS 和 RBD]]）。

## 2. 镜像、快照与克隆

第 11 节：精简镜像、瞬时快照、写时复制克隆。

| 命令 | 效果 |
|---|---|
| `rbd pool init POOL` | 为 RBD 准备一个池（设置 `rbd` 应用标签） |
| `rbd create POOL/IMG --size 10G` | 精简配置的 10 GiB 镜像。`--data-pool` 指定 EC 数据池 |
| `rbd ls -l POOL` | 镜像和快照，以及大小、父镜像和锁 |
| `rbd info POOL/IMG` | 大小、特性、父镜像（克隆时）、镜像复制状态 |
| `rbd du POOL/IMG` | 配置空间与实际使用空间（有 `fast-diff` 时很快） |
| `rbd status POOL/IMG` | Watcher = 打开了该镜像的客户端。删除之前先检查 |
| `rbd resize POOL/IMG --size 20G` | 扩大镜像，然后扩大其中的分区和文件系统。缩小需要 `--allow-shrink` |
| `rbd snap create POOL/IMG@SNAP` | 瞬时快照；为保证一致性先执行 `fsfreeze` |
| `rbd snap ls POOL/IMG` | 快照及其 id、大小和保护状态。删除一个：`rbd snap rm POOL/IMG@SNAP` |
| `rbd snap rollback POOL/IMG@SNAP` | **销毁数据：**用快照覆盖镜像。先停掉客户端；之后写入的数据会丢失 |
| `rbd clone POOL/IMG@SNAP POOL/NEW` | 快照的写时复制子镜像。`rbd flatten POOL/NEW` 让它独立 |
| `rbd children POOL/IMG@SNAP` | 仍依赖此快照的克隆 |
| `rbd trash mv POOL/IMG` | 延迟删除：在回收站被清空之前，`rbd trash restore` 可以恢复 |
| `rbd rm POOL/IMG` | **销毁数据：**彻底删除；有快照或 watcher 时会被拒绝 |

EC 数据池需要先设置 `allow_ec_overwrites true`（[[ceph-osd-pool-and-pg-administration_zh#2. 池、纠删码与配额|III.E.18 池相关命令]]）。

## 3. 在 Linux 客户端上映射

| 命令 | 效果 |
|---|---|
| `sudo rbd device map POOL/IMG --id USER` | 用内核客户端把镜像接为 `/dev/rbdN`。需要 `client.USER` 的密钥环 |
| `rbd device list` | 已映射的镜像及其设备路径 |
| `sudo rbd device unmap /dev/rbdN` | 断开设备；先卸载其上的文件系统 |
| `rbd lock ls POOL/IMG` | 锁的持有者。崩溃后残留的锁：`rbd lock rm` |

`map` 之后：`mkfs` 一次，然后像普通磁盘一样 `mount`。限定于一个池的 RBD 用户用 `ceph auth get-or-create … 'profile rbd pool=POOL'` 创建（[[ceph-access-control-and-cephx_zh#8. 管理身份|III.E.07 管理身份]]）。

## 4. 用 export 和 export-diff 备份

| 命令 | 效果 |
|---|---|
| `rbd export POOL/IMG@SNAP FILE` | 把快照完整复制到文件（`-` 表示标准输出）。恢复：`rbd import FILE POOL/NEW` |
| `rbd export-diff --from-snap S1 POOL/IMG@S2 FILE` | 增量备份：只包含两个快照之间的变化。应用：`rbd import-diff` |

单独的快照不是备份：它位于同一个集群中。

## 5. 镜像复制到第二个集群

第 12 节：镜像复制（mirroring）= 异步复制到第二个集群。

| 命令 | 效果 |
|---|---|
| `ceph orch apply rbd-mirror --placement=H` | 部署从对端拉取变更的守护进程 |
| `rbd mirror pool enable POOL image` | 开启镜像复制。模式 `image` = 逐个镜像选择加入；`pool` = 所有启用日志的镜像 |
| `rbd mirror pool peer bootstrap create --site-name SITE POOL > token` | 生成连接两个集群的令牌。另一端：`… peer bootstrap import` |
| `rbd mirror image enable POOL/IMG snapshot` | 通过定期的镜像快照复制一个镜像。间隔：`rbd mirror snapshot schedule add` |
| `rbd mirror pool status POOL --verbose` | 镜像复制的健康状况和每个镜像的状态（`up+replaying` 表示正常） |
| `rbd mirror image promote POOL/IMG` | 故障切换：让本站点成为主站点。只有对端已失效时才用 `--force` |

## 6. 性能

`rbd perf image iostat POOL` 显示每个镜像的实时 IOPS、吞吐量和延迟。通过 librbd 做基准测试（`rbd bench`）见[[ceph-cluster-operations_zh#6. 监控、排障与基准测试|III.E.17 监控与基准测试]]。
