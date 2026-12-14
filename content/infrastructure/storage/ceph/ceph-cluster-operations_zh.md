---
title: "III.E.17 Ceph 集群运维"
unlisted: true
permalink: ceph/ceph_cluster_operations_zh
---

[[ceph-cluster-operations_en|III.E.17 English]] · [[infrastructure/storage/ceph/index|III.E.00 Ceph]] · [[ceph-overview_zh|III.E.01 Ceph 总览]]

日常运行一个由 cephadm 管理的集群：读取健康状态，主机本地的 `cephadm` 工具，监视器、管理器和集中配置，主机与编排服务，维护标志与升级，以及监控和基准测试，另附两个操作手册。对应 *Ceph administration* 速查表的第 01–04、15、16 节和四个操作手册中的两个。速查表上每条命令都有标记：橙色条 = 改变集群状态，红色条 = 销毁数据（下文写作 **销毁数据**）。占位符的含义见[[ceph-overview_zh#3. 三张海报|III.E.01 总览]]。磁盘、池、PG 和 CRUSH 另有专门的笔记：[[ceph-osd-pool-and-pg-administration_zh|III.E.18 OSD、池与 PG 管理]]。

![III.E.15 Ceph administration 速查表（英文）：控制平面与第 01–04 节（第 1 页），第 15–16 节与操作手册（第 2 页）](ceph_commands.svg)

## 1. 健康、状态与初步查看

第 01 节：先读，后改。

| 命令 | 效果 |
|---|---|
| `ceph -s` | 从这里开始：健康状态、守护进程数量、PG 状态、客户端和恢复 I/O。脚本中加 `-f json` |
| `ceph health detail` | 所有生效的健康检查及涉及的守护进程或 PG。修改任何东西之前先读它 |
| `ceph -w` | 实时跟踪集群日志。Ctrl+C 停止 |
| `ceph df detail` | 原始容量，以及每个池的 STORED、USED 和 MAX AVAIL。MAX AVAIL 已考虑副本 |
| `ceph versions` | 每类守护进程运行的版本。只有在升级过程中，版本混杂才算正常 |
| `ceph progress` | 恢复、再平衡和 PG 自动伸缩事件的进度 |
| `ceph log last 50` | 最新的集群日志行。通道：cluster、audit、cephadm |
| `ceph crash ls-new` | 尚未被确认的守护进程崩溃。`ceph crash info ID` 显示调用栈 |
| `ceph crash archive-all` | 确认所有崩溃；清除 RECENT_CRASH 告警 |
| `ceph health mute CODE 4h` | 暂时屏蔽某个健康代码，例如 OSD_NEARFULL。问题加重时会自动解除 |
| `ceph report > report.json` | 用于支持工单的完整诊断转储。分享之前检查是否含敏感信息 |
| `ceph fsid` | 集群 UUID：出现在 unit 名、数据路径和 CSI 配置中 |
| `ceph time-sync-status` | 监视器之间的时钟偏差。超过 0.05 秒 MON 会告警 |

健康状态和 PG 状态的含义：[[ceph-failure-and-recovery_zh#5. 集群、OSD 与 PG 状态|III.E.06 集群、OSD 与 PG 状态]]。

## 2. 主机上的 cephadm

第 02 节：引导和本地工具；它们只作用于当前主机。

| 命令 | 效果 |
|---|---|
| `sudo cephadm bootstrap --mon-ip IP` | 在第一台主机上创建一个**新**集群：MON、MGR、SSH 密钥、dashboard。不要为了添加主机而重新运行它 |
| `sudo cephadm shell` | 带有 Ceph 命令行、`ceph.conf` 和管理员密钥环的容器。一次性命令：`cephadm shell -- ceph -s` |
| `sudo cephadm ls` | 本主机上的守护进程：状态、版本、镜像 |
| `sudo cephadm logs --name osd.N` | 某个本地守护进程的 journald 日志。加 `-- -f` 持续跟踪 |
| `journalctl -u ceph-FSID@osd.N` | 直接从 systemd 读取同样的日志；unit 名为 `ceph-FSID@TYPE.ID` |
| `sudo systemctl restart ceph-FSID@osd.N` | 编排器不可用时重启本地守护进程 |
| `sudo cephadm enter --name osd.N` | 进入运行中守护进程的容器 shell，例如执行 `ceph daemon` 管理套接字命令 |
| `sudo cephadm ceph-volume lvm list` | 本主机上每个 OSD ID 背后的 LV 和物理磁盘 |
| `sudo cephadm check-host` | 检查容器引擎、LVM、时间同步和主机名等前提条件 |
| `sudo cephadm install ceph-common` | 在主机上安装原生的 `ceph`、`rbd` 和 `mount.ceph` 工具。先执行：`cephadm add-repo --release NAME` |
| `sudo cephadm adopt --style legacy --name mon.H` | 把用软件包安装的（旧式）守护进程转换为 cephadm 容器 |
| `sudo cephadm rm-cluster --fsid FSID --force --zap-osds` | **销毁数据：**清除本主机上该集群的所有守护进程和全部数据。不可逆 |

## 3. MON、MGR 与集中配置

第 03 节。法定人数 = MON 的多数。

| 命令 | 效果 |
|---|---|
| `ceph mon stat` | 一行显示监视器、leader 和法定人数。运行 3 或 5 个，故障时才能保住多数 |
| `ceph mon dump` | 监视器映射：名字、v1/v2 地址、epoch。选举详情：`ceph quorum_status` |
| `ceph mon ok-to-stop H` | 停掉这个监视器后法定人数还能保住吗？在 cephadm 下 MON ID 就是主机名 |
| `ceph mgr fail` | 切换到备用 MGR。常能让卡住的编排器或 dashboard 恢复 |
| `ceph mgr module enable MODULE` | 启用一个管理器模块，例如 `snap_schedule`。`ceph mgr module ls` 列出全部 |
| `ceph mgr services` | 各模块发布的 URL：dashboard、Prometheus exporter |
| `ceph config dump` | 集中配置数据库中保存的覆盖值（并不是每个实际生效的值） |
| `ceph config get WHO OPTION` | 某个范围的取值：`global`、`osd`、`osd.3`、`client.rgw` … |
| `ceph config show osd.N` | 运行中的守护进程实际使用的值，以及来源 |
| `ceph config set WHO OPTION VALUE` | 持久保存一个覆盖值；可用掩码缩小范围：`osd/class:ssd`、`osd/host:H`。撤销：`ceph config rm WHO OPTION` |
| `ceph config help OPTION` | 解释一个选项：类型、默认值、能否运行时修改 |
| `ceph config log 10` | 修改历史；用 `ceph config reset NUM` 撤销 |
| `ceph tell osd.N config set OPTION VALUE` | 只在运行时修改一个守护进程；重启后失效 |

## 4. 主机与编排服务

第 04 节：声明一个 spec，cephadm 会向它收敛。

| 命令 | 效果 |
|---|---|
| `ceph orch status` | 编排器后端（cephadm）是否可用？实时活动：`ceph -W cephadm` |
| `ceph orch host ls` | 已知主机：地址、标签、状态 |
| `ceph cephadm get-pub-key > ceph.pub` | 导出集群 SSH 公钥。然后 `ssh-copy-id -f -i ceph.pub root@H` |
| `ceph orch host add H IP` | 添加一台准备好的主机：SSH 密钥、容器引擎、时间同步 |
| `ceph orch host label add H LABEL` | 标签决定放置。`_admin` 标签的主机还会得到 `ceph.conf` 和管理员密钥环 |
| `ceph orch ls` | 服务：期望的放置与实际运行的守护进程。`--export` 以 YAML 输出所有 spec |
| `ceph orch ps --hostname H` | 单个守护进程：状态、版本、内存。也可用 `--daemon-type osd` 过滤 |
| `ceph orch apply -i spec.yaml --dry-run` | 预览一个服务 spec；去掉 `--dry-run` 即应用 |
| `ceph orch apply mon --placement="H1,H2,H3"` | 声明服务在哪里运行。也可以写数量（`"3"`）或 `label:mon` |
| `ceph orch daemon restart osd.N` | 重启一个守护进程。整个服务：`ceph orch restart SERVICE` |
| `ceph orch host maintenance enter H` | 停止该主机上所有守护进程，并对它设置 noout。完成后：`… maintenance exit H` |
| `ceph orch host drain H` | 迁走所有守护进程；其 OSD 会被排空并删除。然后 `ceph orch host rm H` |
| `ceph orch rm SERVICE` | 删除一个服务及其守护进程（OSD 保留） |

## 5. 维护标志、恢复与升级

第 15 节：设置标志，做维护，取消标志。

| 命令 | 效果 |
|---|---|
| `ceph osd set noout` | down 的 OSD 保持 in：短时维护期间不做再平衡。撤销：`ceph osd unset noout` |
| `ceph osd set-group noout H` | 只对一台主机、一个 OSD 或一个 CRUSH bucket 生效。撤销：`ceph osd unset-group noout H` |
| `ceph osd set norebalance` | 暂停数据迁移。相关的还有：`nobackfill`、`norecover`。`pause` 会停止**所有**客户端 I/O |
| `ceph osd set noscrub` | 在高负载或恢复期间暂停 scrub。深度 scrub：`nodeep-scrub` |
| `ceph osd dump \| grep flags` | 当前设置的集群级标志（`ceph -s` 中也有） |
| `ceph config set osd osd_mclock_profile high_recovery_ops` | 让恢复优先于客户端 I/O。默认 `balanced`；另有 `high_client_ops` |
| `ceph config set osd osd_scrub_begin_hour 22` | 只在夜间 scrub，配合 `osd_scrub_end_hour` 使用 |
| `ceph orch host ok-to-stop H` | 停掉这台主机会让某些 PG 不可用吗？ |
| `ceph orch upgrade check --ceph-version VERSION` | 目标镜像能否拉取，哪些守护进程会变化？ |
| `ceph orch upgrade start --ceph-version VERSION` | 按安全顺序滚动升级：MGR、MON、OSD、MDS、RGW。每个守护进程都等到可以安全停止时才升级 |
| `ceph orch upgrade status` | 目标、进度和剩余工作。详情：`ceph -W cephadm` |
| `ceph orch upgrade pause` | 暂停；用 `resume` 继续，用 `stop` 中止 |
| `ceph orch ls --export > specs.yaml` | 备份所有服务 spec。与 `ceph config dump` 和 CRUSH map 一起保存 |

为什么 `noout` 很重要：[[ceph-failure-and-recovery_zh#1. 故障的时间线|III.E.06 故障的时间线]]。

## 6. 监控、排障与基准测试

第 16 节：先测量，再调优。

| 命令 | 效果 |
|---|---|
| `ceph osd status` | 每个 OSD：主机、已用空间、当前 I/O 操作数、状态 |
| `ceph device ls` | 驱动器、对应的守护进程和预期寿命。SMART：`ceph device get-health-metrics DEVID` |
| `ceph tell osd.N dump_ops_in_flight` | 此刻卡在某个 OSD 内的请求：排查 SLOW_OPS 的第一站。历史请求：`dump_historic_ops` |
| `ceph tell osd.N config set debug_osd 10` | 让某个守护进程输出更详细的日志。完成后改回默认值（1/5） |
| `ceph config set global log_to_file true` | cephadm 默认把日志写入 journald；这条命令让它同时写入 `/var/log/ceph` 下的文件 |
| `ceph orch apply prometheus` | 监控栈；还有 grafana、alertmanager、node-exporter。bootstrap 时会自动部署 |
| `ceph tell osd.N bench` | 直接对一个 OSD 做写入测试（1 GiB）。比较各 OSD 找出慢盘；会增加负载 |
| `rados bench -p POOL 30 write --no-cleanup` | 30 秒写入基准测试。接着测读取：`rados bench -p POOL 30 seq`。只用于测试池 |
| `rados -p POOL cleanup` | 删除基准测试产生的对象 |
| `rbd bench --io-type write POOL/IMG --io-total 1G` | 通过 librbd 做基准测试。它会覆盖数据：请用临时镜像 |
| `ceph tell osd.N compact` | 在线压缩 RocksDB；对因大量删除而变慢的 OSD 可能有帮助 |
| `ceph-bluestore-tool fsck --path /var/lib/ceph/osd/ceph-N` | 离线检查一个**已停止**的 OSD。在 `cephadm shell --name osd.N` 中运行 |

## 7. 操作手册：给一台主机打补丁或重启

1. 开始之前 `ceph -s` 必须显示 HEALTH_OK。
2. `ceph orch host ok-to-stop H`
3. `ceph orch host maintenance enter H`
4. 打补丁、重启，然后检查时间同步和网络。
5. `ceph orch host maintenance exit H`
6. 等到 active+clean，再处理下一台主机。

## 8. 操作手册：用 cephadm 升级 Ceph

1. `ceph -s` 为 HEALTH_OK；阅读版本说明。
2. `ceph orch upgrade check --ceph-version X.Y.Z`
3. `ceph orch upgrade start --ceph-version X.Y.Z`
4. 用 `ceph orch upgrade status` 跟踪进度。
5. `ceph versions`：所有守护进程都已是新版本。
6. `ceph health detail`：处理所有新出现的告警。
