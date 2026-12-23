---
title: "III-E-18 OSD、池与 PG"
unlisted: true
permalink: ceph/ceph_osd_pool_and_pg_administration_zh
---

[[ceph-osd-pool-and-pg-administration_en|III-E-18 English]] · [[infrastructure/ceph/index|III-E Ceph]] · [[ceph-overview_zh|III-E-01 Ceph 总览]]

这一篇是一份命令参考，用来管理 Ceph 把数据放在哪里。它讲磁盘（OSD）、池和纠删码、归置组以及对它们的检查（scrub）和修复，还有放置地图（CRUSH）、均衡器和“磁盘满了”的各道线。最后是两份一步步的检查清单（**操作手册**，runbook）：一块磁盘坏了，以及集群满了。

这一篇对应 *Ceph administration* 速查表的第 05–08 节和四个操作手册中的两个。这些命令背后的道理见 [[ceph-data-placement_zh|III-E-05 数据放置]]和 [[ceph-failure-and-recovery_zh|III-E-06 故障与恢复]]。标为 **销毁数据** 的命令在速查表上带红色条；运行之前读两遍。

![III-E-15 Ceph administration 速查表第 1 页（英文）：第 05–08 节与状态表](ceph_commands.svg)

## 1. OSD 生命周期与设备

第 05 节。一个 OSD 是照看一块磁盘的一个程序。up/down 表示它是否在运行；in/out 表示它是否被用来存数据。

| 命令 | 效果 |
|---|---|
| `ceph osd tree` | 机器和 OSD 的布局，以及每个 OSD 的 up/down、in/out、权重和磁盘类型 |
| `ceph osd df tree` | 每个 OSD 和每台机器有多满，各有多少个 PG。%USE 高低不均时，查一查均衡器 |
| `ceph osd perf` | 每块磁盘上的写入要多久；有一块比其他慢很多，就说明它是慢盘 |
| `ceph orch device ls --wide --refresh` | 每台机器上的磁盘：能用，或者为什么不能用 |
| `ceph orch daemon add osd H:/dev/sdX` | 在一块你确认过是空的磁盘上创建一个 OSD。再核对一遍机器和路径 |
| `ceph orch apply osd --all-available-devices` | 把每块能用的磁盘都变成 OSD，现在如此，以后每出现一块新盘也如此。要停止，加上 `--unmanaged=true` |
| `ceph osd ok-to-stop N` | 问：停掉这个 OSD，会不会让某个 PG 没法读写？ |
| `ceph osd out N` | 不再往它上面放数据；它照常运行，它的 PG 搬走。用 `ceph osd in N` 撤销 |
| `ceph osd safe-to-destroy N` | 问：它的数据是不是都已经安全地复制到别处了？ |
| `ceph orch osd rm N --replace --zap` | **销毁数据：**把 OSD 清空并删除。`--replace` 把它的编号留给新盘；`--zap` 擦掉旧盘。用 `ceph orch osd rm status` 看进度 |
| `ceph orch device zap H /dev/sdX --force` | **销毁数据：**擦掉磁盘上的 LVM 和分区信息，好让它能再用 |
| `ceph osd purge N --yes-i-really-mean-it` | **销毁数据：**手动把它从 CRUSH、登录记录和 OSD map 里删掉 |
| `ceph osd metadata N` | 机器、磁盘型号和路径、网络地址、版本。只想知道它在哪里，用 `ceph osd find N` |

## 2. 池、纠删码与配额

第 06 节。size 是存几份副本；min_size 是要继续读写，至少得有几份副本。

| 命令 | 效果 |
|---|---|
| `ceph osd pool ls detail` | 各个池的 size、min_size、规则、pg_num、应用标签 |
| `ceph osd pool create POOL` | 一个带副本的池；pg_num 由自动伸缩器来挑 |
| `ceph osd pool application enable POOL rbd` | 标明谁在用这个池：`rbd`、`cephfs` 或 `rgw`。不标的话会收到警告 POOL_APP_NOT_ENABLED |
| `ceph osd pool set POOL size 3` | 存几份副本。**永远不要用 size 2 加 min_size 1**：那样坏一次就可能丢数据 |
| `ceph osd pool set POOL min_size 2` | 还允许读写的最少副本数 |
| `ceph osd pool get POOL all` | 一个池的全部设置 |
| `ceph osd erasure-code-profile set PROFILE k=4 m=2` | k 块数据 + m 块校验：可以丢 m 块，占用 (k+m)/k 倍的空间。需要 k+m 台机器 |
| `ceph osd pool create POOL erasure PROFILE` | 一个纠删码池；k 和 m 之后永远不能改 |
| `ceph osd pool set POOL allow_ec_overwrites true` | 把 RBD 或 CephFS 数据放进纠删码池之前必须设置 |
| `ceph osd pool autoscale-status` | 自动伸缩器的看法：每个池现在的和理想的 pg_num |
| `ceph osd pool set POOL bulk true` | 这个池会变得很大：一开始就给很多 PG |
| `ceph osd pool set POOL compression_mode aggressive` | 写入时压缩这个池的数据。用 `compression_algorithm` 选压缩方法 |
| `ceph osd pool set-quota POOL max_bytes 107374182400` | 100 GiB 的硬上限；设为 0 取消。到了上限写入就会失败 |
| `ceph osd pool stats POOL` | 这个池现在的读写速度和修复速度 |
| `ceph osd pool delete POOL POOL --yes-i-really-really-mean-it` | **销毁数据：**删除这个池和它 **全部** 的数据。除非 `mon_allow_pool_delete=true`，否则会被拒绝 |

## 3. 归置组：状态、scrub 与修复

第 07 节。目标是每个 PG 都是 active+clean。各种状态的意思见[[ceph-failure-and-recovery_zh#5. 集群、OSD 与 PG 状态|III-E-06 集群、OSD 与 PG 状态]]。

| 命令 | 效果 |
|---|---|
| `ceph pg stat` | 一行话总结 PG 的状态 |
| `ceph pg ls STATE` | 处于某个状态的 PG，例如 degraded、remapped、inconsistent。按池列出用 `ceph pg ls-by-pool POOL` |
| `ceph pg dump_stuck inactive` | 卡住的 PG；还可以试试 unclean、stale、undersized、degraded |
| `ceph pg map PGID` | 一个 PG 应该放在哪些 OSD 上（up set），以及实际在哪些上（acting set） |
| `ceph pg PGID query` | peering（商定）和修复过程的每个细节。`recovery_state` 说明它在等什么 |
| `ceph osd map POOL OBJ` | 顺着一个对象名找到它的 PG 和 OSD |
| `ceph pg ls-by-osd N` | 存在某个 OSD 上的 PG，以及它们的状态 |
| `ceph osd blocked-by` | 其他 OSD 正在等着的那些 OSD |
| `ceph pg deep-scrub PGID` | 马上读出每份副本并比对校验和。平常大约每周自动做一次 |
| `rados list-inconsistent-obj PGID --format=json-pretty` | 检查发现错误之后：哪个对象、哪一块坏了，为什么 |
| `ceph pg repair PGID` | 用一份好的副本重建坏的那份。先检查磁盘的健康状况（SMART、dmesg） |
| `ceph pg force-recovery PGID` | 把某个 PG 挪到修复队列的最前面 |
| `ceph pg PGID list_unfound` | 哪里都没有可读副本的对象，以及问过了哪些 OSD |
| `ceph pg PGID mark_unfound_lost revert` | **销毁数据：**放弃找不到的对象：退回旧版本（`revert`）或者当它没有过（`delete`）。只在走投无路时用 |

## 4. CRUSH、均衡器与容量

第 08 节。CRUSH 是一个公式，它根据一张集群地图决定每个 PG 放在哪些 OSD 上。几道容量警戒线分别是：nearfull 85 %、backfillfull 90 %、full 95 %。

| 命令 | 效果 |
|---|---|
| `ceph osd crush tree` | 布局（bucket）：root、机架、机器、OSD，以及权重 |
| `ceph osd crush rule dump` | 每条规则：root、副本之间要按什么隔开（故障域），以及磁盘类型 |
| `ceph osd crush class ls` | 正在用的磁盘类型：hdd、ssd、nvme |
| `ceph osd crush rule create-replicated RULE default host ssd` | 一条新规则：root 为 `default`，每台机器一份副本（`host`），只用 SSD |
| `ceph osd pool set POOL crush_rule RULE` | 把一个池换到另一条规则。准备好会有大量数据搬家 |
| `ceph osd crush add-bucket RACK rack` | 在布局里建一个机架。用 `ceph osd crush move RACK root=default` 把它放到位 |
| `ceph osd crush move H rack=RACK` | 把一台机器放到某个机架下面。数据会跟着搬 |
| `ceph osd crush set-device-class nvme osd.N` | 改磁盘类型。先运行 `ceph osd crush rm-device-class osd.N` |
| `ceph osd crush reweight osd.N 3.64` | OSD 长期的权重，通常是它以 TiB 计的大小 |
| `ceph osd reweight N 0.9` | 一个临时的 0–1 设置，把数据从太满的 OSD 上推走。均衡器是更好的工具 |
| `ceph balancer status` | 自动均衡开了没有，用的哪种模式（upmap）？用 `ceph balancer on` 打开 |
| `ceph osd getcrushmap -o crush.bin` | 把 CRUSH map 存一份备份。用 `crushtool -d crush.bin -o crush.txt` 把它变成能读的文字 |
| `ceph osd dump \| grep ratio` | 现在的 nearfull、backfillfull 和 full 线 |
| `ceph osd set-full-ratio 0.97` | 只在紧急时用：重新允许写入，好让你删数据或加磁盘。之后改回去 |

## 5. 操作手册：更换故障的 OSD 磁盘

1. 运行 `ceph osd tree`，找出 down 的 OSD 和它所在的机器。
2. `ceph orch osd rm N --replace --zap`
3. 运行 `ceph orch osd rm status`，直到它不见了。
4. 换上新的物理磁盘。
5. 如果有一条 OSD 规则（spec）对得上新盘，osd.N 会自己重建；否则运行 `ceph orch daemon add osd H:/dev/sdX`。
6. 运行 `ceph -s`，直到每个 PG 都是 active+clean。

## 6. 操作手册：集群快满了

1. `ceph df`、`ceph osd df tree`：到底是什么满了？
2. `ceph balancer status`：检查均衡器，把比其他 OSD 更满的 OSD 拉平。
3. 腾出空间：旧快照、没人用的池、`rbd trash purge POOL`。
4. 加 OSD 或机器；这是唯一长久的解决办法。
5. 写入被挡住了？先临时用 `ceph osd set-full-ratio 0.97`。
6. 永远不要手动删除 PG 文件夹或 OSD 文件。
