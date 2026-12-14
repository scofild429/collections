---
title: "III.E.18 Ceph OSD、池与 PG 管理"
unlisted: true
permalink: ceph/ceph_osd_pool_and_pg_administration_zh
---

[[ceph-osd-pool-and-pg-administration_en|III.E.18 English]] · [[infrastructure/storage/ceph/index|III.E.00 Ceph]] · [[ceph-overview_zh|III.E.01 Ceph 总览]]

管理数据存放位置的命令：OSD 及其磁盘，池和纠删码，归置组及其 scrub 和修复，CRUSH map、均衡器和容量阈值，另附更换故障磁盘和集群快满两个操作手册。对应 *Ceph administration* 速查表的第 05–08 节和四个操作手册中的两个。这些命令背后的概念见 [[ceph-data-placement_zh|III.E.05 数据放置]]和 [[ceph-failure-and-recovery_zh|III.E.06 故障与恢复]]；标为 **销毁数据** 的命令在速查表上带红色条。

![III.E.15 Ceph administration 速查表第 1 页（英文）：第 05–08 节与状态表](ceph_commands.svg)

## 1. OSD 生命周期与设备

第 05 节。up/down = 是否在运行 · in/out = 是否承载数据。

| 命令 | 效果 |
|---|---|
| `ceph osd tree` | CRUSH 层级，以及每个 OSD 的 up/down、in/out、权重和设备类别 |
| `ceph osd df tree` | 每个 OSD 和主机的使用率、偏差和 PG 数。%USE 不均匀时检查均衡器 |
| `ceph osd perf` | 提交 / 应用延迟；离群值意味着慢盘 |
| `ceph orch device ls --wide --refresh` | 所有主机上的磁盘：可用，或被拒绝的原因 |
| `ceph orch daemon add osd H:/dev/sdX` | 在一块已确认的空盘上创建一个 OSD。仔细核对主机和路径 |
| `ceph orch apply osd --all-available-devices` | 把每块符合条件的磁盘变成 OSD，现在以及将来出现新盘时都会如此。停止：加 `--unmanaged=true` |
| `ceph osd ok-to-stop N` | 停掉这个 OSD 会让某些 PG 无法提供 I/O 吗？ |
| `ceph osd out N` | 不再往它上面放数据；它继续运行，PG 迁走。撤销：`ceph osd in N` |
| `ceph osd safe-to-destroy N` | 它的数据是否都已在别处安全恢复？ |
| `ceph orch osd rm N --replace --zap` | **销毁数据：**排空并删除。`--replace` 为新盘保留 ID；`--zap` 擦除旧盘。跟踪：`ceph orch osd rm status` |
| `ceph orch device zap H /dev/sdX --force` | **销毁数据：**擦除 LVM 和分区数据，以便重新使用该磁盘 |
| `ceph osd purge N --yes-i-really-mean-it` | **销毁数据：**手动从 CRUSH、auth 和 OSD map 中删除 |
| `ceph osd metadata N` | 主机、设备型号和路径、网络地址、版本。只看位置：`ceph osd find N` |

## 2. 池、纠删码与配额

第 06 节。size = 副本数 · min_size = 允许 I/O 所需的副本数。

| 命令 | 效果 |
|---|---|
| `ceph osd pool ls detail` | 各池的 size、min_size、规则、pg_num、应用标签 |
| `ceph osd pool create POOL` | 副本池；pg_num 由自动伸缩器决定 |
| `ceph osd pool application enable POOL rbd` | 标记谁在使用这个池：`rbd`、`cephfs` 或 `rgw`。否则会告警 POOL_APP_NOT_ENABLED |
| `ceph osd pool set POOL size 3` | 副本数。**永远不要用 size 2 加 min_size 1** |
| `ceph osd pool set POOL min_size 2` | 仍接受 I/O 的最少副本数 |
| `ceph osd pool get POOL all` | 一个池的全部设置 |
| `ceph osd erasure-code-profile set PROFILE k=4 m=2` | k 个数据块 + m 个校验块：以 (k+m)/k 的空间代价承受 m 个故障。需要 k+m 台主机 |
| `ceph osd pool create POOL erasure PROFILE` | 纠删码池；k 和 m 一经设定不能更改 |
| `ceph osd pool set POOL allow_ec_overwrites true` | RBD 或 CephFS 数据放到 EC 池之前必须设置 |
| `ceph osd pool autoscale-status` | 自动伸缩器视图：每个池当前和理想的 pg_num |
| `ceph osd pool set POOL bulk true` | 池将会很大：一开始就分配大量 PG |
| `ceph osd pool set POOL compression_mode aggressive` | 为该池启用 BlueStore 内联压缩。算法：`compression_algorithm` |
| `ceph osd pool set-quota POOL max_bytes 107374182400` | 100 GiB 的硬上限；设为 0 取消。达到后写入失败 |
| `ceph osd pool stats POOL` | 一个池此刻的客户端 I/O 和恢复速率 |
| `ceph osd pool delete POOL POOL --yes-i-really-really-mean-it` | **销毁数据：**删除该池及其**全部**数据。除非 `mon_allow_pool_delete=true`，否则会被阻止 |

## 3. 归置组：状态、scrub 与修复

第 07 节。目标：每个 PG 都是 active+clean。各状态的含义见[[ceph-failure-and-recovery_zh#5. 集群、OSD 与 PG 状态|III.E.06 集群、OSD 与 PG 状态]]。

| 命令 | 效果 |
|---|---|
| `ceph pg stat` | 一行汇总 PG 状态 |
| `ceph pg ls STATE` | 处于某个状态的 PG，例如 degraded、remapped、inconsistent。按池：`ceph pg ls-by-pool POOL` |
| `ceph pg dump_stuck inactive` | 卡住的 PG；还可以查 unclean、stale、undersized、degraded |
| `ceph pg map PGID` | 一个 PG 的 up set 和 acting set |
| `ceph pg PGID query` | 完整的 peering 和恢复详情。`recovery_state` 说明它在等什么 |
| `ceph osd map POOL OBJ` | 追踪一个对象名对应的 PG 和 OSD |
| `ceph pg ls-by-osd N` | 存放在某个 OSD 上的 PG 及其状态 |
| `ceph osd blocked-by` | 其他 OSD 正在等待其完成 peering 的 OSD |
| `ceph pg deep-scrub PGID` | 立即读取并校验每个副本。正常情况下大约每周自动运行一次 |
| `rados list-inconsistent-obj PGID --format=json-pretty` | scrub 报错之后：哪个对象、哪个分片坏了，原因是什么 |
| `ceph pg repair PGID` | 用权威副本重建损坏的副本。先检查磁盘（SMART、dmesg） |
| `ceph pg force-recovery PGID` | 把某个 PG 移到恢复队列的最前面 |
| `ceph pg PGID list_unfound` | 没有可读副本的对象，以及探测过的 OSD |
| `ceph pg PGID mark_unfound_lost revert` | **销毁数据：**放弃找不到的对象：回退（`revert`）或遗忘（`delete`）。最后手段 |

## 4. CRUSH、均衡器与容量

第 08 节。阈值：nearfull 85 % · backfillfull 90 % · full 95 %。

| 命令 | 效果 |
|---|---|
| `ceph osd crush tree` | bucket：root、rack、host、OSD，以及权重 |
| `ceph osd crush rule dump` | 每条规则：root、故障域、设备类别 |
| `ceph osd crush class ls` | 正在使用的设备类别：hdd、ssd、nvme |
| `ceph osd crush rule create-replicated RULE default host ssd` | 新规则：root 为 `default`，故障域为 `host`，只用 SSD 类别 |
| `ceph osd pool set POOL crush_rule RULE` | 把池切换到另一条规则。预计会有大量数据迁移 |
| `ceph osd crush add-bucket RACK rack` | 创建一个机架 bucket。放置它：`ceph osd crush move RACK root=default` |
| `ceph osd crush move H rack=RACK` | 把一台主机放到某个机架下。数据会随之迁移 |
| `ceph osd crush set-device-class nvme osd.N` | 修改设备类别。先执行：`ceph osd crush rm-device-class osd.N` |
| `ceph osd crush reweight osd.N 3.64` | 永久的 CRUSH 权重，通常等于以 TiB 计的容量 |
| `ceph osd reweight N 0.9` | 临时的 0–1 覆盖值，把数据从过满的 OSD 推走。均衡器是更好的工具 |
| `ceph balancer status` | 自动均衡是否开启，处于哪种模式（upmap）？启用：`ceph balancer on` |
| `ceph osd getcrushmap -o crush.bin` | 备份二进制 CRUSH map。反编译：`crushtool -d crush.bin -o crush.txt` |
| `ceph osd dump \| grep ratio` | 当前的 nearfull、backfillfull 和 full 阈值 |
| `ceph osd set-full-ratio 0.97` | 仅限紧急情况：恢复写入，以便删除数据或增加容量。之后改回原值 |

## 5. 操作手册：更换故障的 OSD 磁盘

1. `ceph osd tree` 找出 down 的 OSD 及其主机。
2. `ceph orch osd rm N --replace --zap`
3. `ceph orch osd rm status` 直到它被删除。
4. 更换物理磁盘。
5. 有匹配的 OSD spec 时会自动重建 osd.N；否则执行 `ceph orch daemon add osd H:/dev/sdX`。
6. `ceph -s` 直到所有 PG 都是 active+clean。

## 6. 操作手册：集群快满了

1. `ceph df`、`ceph osd df tree`：什么满了？
2. `ceph balancer status`：把不均衡的 OSD 拉平。
3. 释放空间：旧快照、不用的池、`rbd trash purge POOL`。
4. 增加 OSD 或主机；这是唯一持久的解决办法。
5. 写入被阻塞？暂时执行 `ceph osd set-full-ratio 0.97`。
6. 永远不要手动删除 PG 目录或 OSD 文件。
