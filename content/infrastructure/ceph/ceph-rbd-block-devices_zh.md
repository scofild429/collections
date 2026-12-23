---
title: "III-E-12 RBD 块设备"
unlisted: true
permalink: ceph/ceph_rbd_block_devices_zh
---

[[ceph-rbd-block-devices_en|III-E-12 English]] · [[infrastructure/ceph/index|III-E Ceph]] · [[ceph-overview_zh|III-E-01 Ceph 总览]]

**RBD**（RADOS Block Device）把一个 Ceph 池变成虚拟磁盘，叫 **镜像**（image）。对使用它的机器来说，镜像看起来就是一块普通硬盘。在底下，它由 4 MiB 的对象组成，并且只有写入数据时才占空间（**精简配置**，thin provisioning）。你可以瞬间做出 **快照**（snapshot，某一刻冻结下来的拷贝），以及 **克隆**（clone）：克隆和它的父镜像共用数据，直到它改了这些数据为止（**写时复制**，copy-on-write）。RBD 只需要监视器（MON）和存储守护进程（OSD），做灾备时再加上 rbd-mirror。机器通过内核驱动 krbd、librbd（QEMU 虚拟机用它）、rbd-nbd 或 Kubernetes 的 Ceph CSI 驱动来使用镜像。

这一篇讲镜像、快照和克隆，怎样把镜像接到 Linux 机器上，怎样备份，以及怎样复制到第二个集群（镜像复制，mirroring）。这一篇对应 *Ceph administration* 速查表的第 11、12 节。

![III-E-15 Ceph administration 速查表第 11、12 节（英文）：RBD](ceph_commands.svg)

## 1. 什么是 RBD

- 镜像是一块分散在一个池里很多 RADOS 对象上的虚拟磁盘；一个对象只有在写进东西之后才存在（[[ceph-data-placement_zh#2. 对象|III-E-05 对象]]）。
- 读写直接从机器发到 OSD。
- 机器在镜像上放自己的文件系统（ext4、XFS）。这个文件系统不知道还有别的机器存在：**永远不要在几台机器上同时以读写方式挂载同一个 ext4 RBD 镜像**，否则它会损坏。需要共享文件夹时用 CephFS。
- 通过 Kubernetes CSI，每个 PVC 变成一个镜像 `csi-vol-…`，一次只能由一台机器使用（RWO）（[[ceph-csi-on-kubernetes_zh#6. 通过 CSI 使用 CephFS 和 RBD|III-E-14 通过 CSI 使用 CephFS 和 RBD]]）。

## 2. 镜像、快照与克隆

第 11 节：按需增长的镜像、瞬时快照、写时复制克隆。

| 命令 | 效果 |
|---|---|
| `rbd pool init POOL` | 让一个池可以给 RBD 用（给它打上 `rbd` 应用标签） |
| `rbd create POOL/IMG --size 10G` | 一个 10 GiB 的镜像，写满多少才占多少空间。`--data-pool` 把数据放进一个纠删码池 |
| `rbd ls -l POOL` | 镜像和快照，以及大小、父镜像和锁 |
| `rbd info POOL/IMG` | 大小、特性、父镜像（克隆时）、镜像复制状态 |
| `rbd du POOL/IMG` | 许诺的大小和实际用掉的空间（有 `fast-diff` 时很快） |
| `rbd status POOL/IMG` | Watcher 指打开了这个镜像的机器。删任何东西之前先看一下 |
| `rbd resize POOL/IMG --size 20G` | 把镜像变大，然后再把里面的分区和文件系统变大。缩小需要 `--allow-shrink` |
| `rbd snap create POOL/IMG@SNAP` | 瞬时快照；先运行 `fsfreeze`，让文件系统处于干净的状态 |
| `rbd snap ls POOL/IMG` | 快照及其 ID、大小和保护状态。用 `rbd snap rm POOL/IMG@SNAP` 删除一个 |
| `rbd snap rollback POOL/IMG@SNAP` | **销毁数据：**用快照覆盖镜像。先停掉在用它的机器；比快照新的东西都会丢失 |
| `rbd clone POOL/IMG@SNAP POOL/NEW` | 一个快照的写时复制子镜像。`rbd flatten POOL/NEW` 能让它脱离父镜像 |
| `rbd children POOL/IMG@SNAP` | 还依赖这个快照的克隆 |
| `rbd trash mv POOL/IMG` | 稍后再删：回收站清空之前，`rbd trash restore` 能把它找回来 |
| `rbd rm POOL/IMG` | **销毁数据：**永久删除；有快照或 watcher 时会被拒绝 |

纠删码数据池需要先设置 `allow_ec_overwrites true`（[[ceph-osd-pool-and-pg-administration_zh#2. 池、纠删码与配额|III-E-18 池相关命令]]）。

## 3. 在 Linux 客户端上映射

| 命令 | 效果 |
|---|---|
| `sudo rbd device map POOL/IMG --id USER` | 用内核客户端把镜像接成磁盘 `/dev/rbdN`。需要 `client.USER` 的密钥环 |
| `rbd device list` | 已接上的镜像和它们的磁盘名 |
| `sudo rbd device unmap /dev/rbdN` | 断开这块磁盘；先卸载它上面的文件系统 |
| `rbd lock ls POOL/IMG` | 谁持有锁。如果锁是崩溃后留下的，用 `rbd lock rm` 删掉 |

`map` 之后，运行一次 `mkfs` 格式化它，然后像任何磁盘一样 `mount`。只能用一个池的 RBD 用户用 `ceph auth get-or-create … 'profile rbd pool=POOL'` 创建（[[ceph-access-control-and-cephx_zh#8. 管理身份|III-E-07 管理身份]]）。

## 4. 用 export 和 export-diff 备份

| 命令 | 效果 |
|---|---|
| `rbd export POOL/IMG@SNAP FILE` | 把一个快照完整复制到文件（`-` 表示屏幕或管道）。用 `rbd import FILE POOL/NEW` 恢复 |
| `rbd export-diff --from-snap S1 POOL/IMG@S2 FILE` | 增量备份：只包含两个快照之间变了的部分。用 `rbd import-diff` 套用 |

单独一个快照不算备份：它和原数据在同一个集群里，集群丢失，快照也会一起丢失。

## 5. 镜像复制到第二个集群

第 12 节：镜像复制（mirroring）在第二个集群里保留一份拷贝，比原件稍晚一点更新（异步）。

| 命令 | 效果 |
|---|---|
| `ceph orch apply rbd-mirror --placement=H` | 启动那个从另一个集群取回改动的程序 |
| `rbd mirror pool enable POOL image` | 打开镜像复制。模式 `image` 表示逐个选择镜像；`pool` 表示所有记日志（journaling）的镜像 |
| `rbd mirror pool peer bootstrap create --site-name SITE POOL > token` | 生成一个把两个集群连起来的令牌。在另一边运行 `… peer bootstrap import` |
| `rbd mirror image enable POOL/IMG snapshot` | 通过定期做镜像快照来复制一个镜像。用 `rbd mirror snapshot schedule add` 设置多久一次 |
| `rbd mirror pool status POOL --verbose` | 镜像复制的健康状况和每个镜像的状态（`up+replaying` 表示正常） |
| `rbd mirror image promote POOL/IMG` | 切换过去（故障切换）：让这一边成为主站点。只有另一边已经无法恢复时才用 `--force` |

## 6. 性能

`rbd perf image iostat POOL` 显示每个镜像的实时数字：每秒操作数（IOPS）、吞吐量和延迟。通过 librbd 做速度测试（`rbd bench`）见[[ceph-cluster-operations_zh#6. 监控、排障与基准测试|III-E-17 监控与基准测试]]。
