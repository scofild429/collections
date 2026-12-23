---
title: "III-E-17 集群运维"
unlisted: true
permalink: ceph/ceph_cluster_operations_zh
---

[[ceph-cluster-operations_en|III-E-17 English]] · [[infrastructure/ceph/index|III-E Ceph]] · [[ceph-overview_zh|III-E-01 Ceph 总览]]

这一篇是一份命令参考，用来日复一日地照看一个 Ceph 集群；这个集群用 **cephadm**（Ceph 自带的安装工具，把每个服务放在容器里运行）安装和管理。内容包括：检查集群健康；每台机器上的 `cephadm` 工具；监视器、管理器和集中设置；机器以及分布在上面的服务；维护开关和升级；监控和速度测试。最后是两份一步步的检查清单（**操作手册**，runbook）。

这一篇对应 *Ceph administration* 速查表的第 01–04、15、16 节和四个操作手册中的两个。在速查表上，橙色条表示这条命令会改动集群，红色条表示它会销毁数据（下文写作 **销毁数据**）。占位符的含义见[[ceph-overview_zh#3. 三张海报|III-E-01 总览]]。磁盘、池、PG 和 CRUSH 另有专门的笔记：[[ceph-osd-pool-and-pg-administration_zh|III-E-18 OSD、池与 PG 管理]]。

![III-E-15 Ceph administration 速查表（英文）：控制平面与第 01–04 节（第 1 页），第 15–16 节与操作手册（第 2 页）](ceph_commands.svg)

## 1. 健康、状态与初步查看

第 01 节：先看，再改。

| 命令 | 效果 |
|---|---|
| `ceph -s` | 从这里开始：健康状态、有多少服务在跑、PG 状态、读写和修复流量。给脚本用就加 `-f json` |
| `ceph health detail` | 现在的每一条健康警告，以及牵涉到的服务或 PG。改任何东西之前先读它 |
| `ceph -w` | 实时看着集群日志。Ctrl+C 停止 |
| `ceph df detail` | 总空间，以及每个池的 STORED、USED 和 MAX AVAIL。MAX AVAIL 已经算上了副本 |
| `ceph versions` | 每种服务跑的是哪个版本。版本混在一起只在升级过程中才算正常 |
| `ceph progress` | 修复、数据重新平衡和 PG 自动伸缩的进度 |
| `ceph log last 50` | 最新的集群日志行。通道：cluster、audit、cephadm |
| `ceph crash ls-new` | 还没人看过的服务崩溃。`ceph crash info ID` 显示它崩在哪里（调用栈） |
| `ceph crash archive-all` | 把所有崩溃标为已看过；清掉 RECENT_CRASH 警告 |
| `ceph health mute CODE 4h` | 让某一条健康警告（比如 OSD_NEARFULL）安静一会儿。问题变严重时它会自己回来 |
| `ceph report > report.json` | 一份完整的诊断数据，用于向支持人员求助。分享之前查查有没有敏感信息 |
| `ceph fsid` | 集群独一无二的 ID：它出现在服务名、数据路径和 CSI 设置里 |
| `ceph time-sync-status` | 监视器之间的时钟差多少。超过 0.05 秒监视器就会警告 |

健康状态和 PG 状态的含义：[[ceph-failure-and-recovery_zh#5. 集群、OSD 与 PG 状态|III-E-06 集群、OSD 与 PG 状态]]。

## 2. 主机上的 cephadm

第 02 节：装好第一台机器（bootstrap）和本地工具；这些只在当前这台机器上起作用。

| 命令 | 效果 |
|---|---|
| `sudo cephadm bootstrap --mon-ip IP` | 在第一台机器上建一个 **新** 集群：监视器、管理器、SSH 密钥、dashboard。千万别为了加机器再运行它 |
| `sudo cephadm shell` | 一个带着 `ceph` 命令、`ceph.conf` 和管理员密钥环的容器。只跑一条命令：`cephadm shell -- ceph -s` |
| `sudo cephadm ls` | 这台机器上的服务：状态、版本、容器镜像 |
| `sudo cephadm logs --name osd.N` | 本机某个服务的系统日志（journald）。加 `-- -f` 一直跟着看 |
| `journalctl -u ceph-FSID@osd.N` | 直接从 systemd 读同样的日志；服务名的格式是 `ceph-FSID@TYPE.ID` |
| `sudo systemctl restart ceph-FSID@osd.N` | 编排器不灵的时候，重启本机的一个服务 |
| `sudo cephadm enter --name osd.N` | 在一个正在运行的服务的容器里开一个 shell，比如用来执行 `ceph daemon` 管理套接字命令 |
| `sudo cephadm ceph-volume lvm list` | 这台机器上每个 OSD 背后是哪些逻辑卷和物理磁盘 |
| `sudo cephadm check-host` | 检查机器需要的东西：容器引擎、LVM、时间同步、主机名 |
| `sudo cephadm install ceph-common` | 直接在机器上装 `ceph`、`rbd` 和 `mount.ceph` 工具。先运行 `cephadm add-repo --release NAME` |
| `sudo cephadm adopt --style legacy --name mon.H` | 把用老办法（软件包）装的服务搬进 cephadm 容器 |
| `sudo cephadm rm-cluster --fsid FSID --force --zap-osds` | **销毁数据：**抹掉这台机器上那个集群的每个服务和 **全部** 数据。没有后悔药 |

## 3. MON、MGR 与集中配置

第 03 节。监视器必须组成 **法定人数**（quorum），也就是超过一半的监视器意见一致。管理器（MGR）运行附加模块，集中设置数据库保存每个服务的配置。

| 命令 | 效果 |
|---|---|
| `ceph mon stat` | 一行显示监视器、谁在领头，以及法定人数。运行 3 或 5 个监视器，坏一个时多数还在 |
| `ceph mon dump` | 监视器地图：名字、v1/v2 地址、版本号（epoch）。选举细节：`ceph quorum_status` |
| `ceph mon ok-to-stop H` | 停掉这个监视器，法定人数还保得住吗？在 cephadm 下，监视器以它所在的机器命名 |
| `ceph mgr fail` | 交给备用管理器。常常能让卡住的编排器或 dashboard 动起来 |
| `ceph mgr module enable MODULE` | 打开一个管理器模块，比如 `snap_schedule`。`ceph mgr module ls` 列出全部 |
| `ceph mgr services` | 各模块提供的网址：dashboard、Prometheus exporter |
| `ceph config dump` | 集中数据库里改过默认值的设置（不是每个正在用的值） |
| `ceph config get WHO OPTION` | 某个范围的取值：`global`、`osd`、`osd.3`、`client.rgw` … |
| `ceph config show osd.N` | 一个正在运行的服务实际用的值，以及每个值从哪里来 |
| `ceph config set WHO OPTION VALUE` | 长久保存一个设置；可以用掩码缩小范围：`osd/class:ssd`、`osd/host:H`。用 `ceph config rm WHO OPTION` 撤销 |
| `ceph config help OPTION` | 解释一个设置：类型、默认值、能不能在运行时改 |
| `ceph config log 10` | 改动历史；用 `ceph config reset NUM` 撤销其中一次 |
| `ceph tell osd.N config set OPTION VALUE` | 对一个正在运行的服务临时改一下；它一重启，这个改动就失效 |

## 4. 主机与编排服务

第 04 节：你描述想要什么（一份 **spec**：哪些服务、放在哪些机器上），cephadm 就会一直调整集群，直到和它一致。

| 命令 | 效果 |
|---|---|
| `ceph orch status` | 编排器（cephadm）在正常工作吗？用 `ceph -W cephadm` 看它在做什么 |
| `ceph orch host ls` | 它知道的机器：地址、标签、状态 |
| `ceph cephadm get-pub-key > ceph.pub` | 把集群的 SSH 密钥存到文件里。然后 `ssh-copy-id -f -i ceph.pub root@H` |
| `ceph orch host add H IP` | 加一台准备好的机器：SSH 密钥、容器引擎、时间同步 |
| `ceph orch host label add H LABEL` | 标签决定什么在哪里运行。贴了 `_admin` 的机器还会拿到 `ceph.conf` 和管理员密钥环 |
| `ceph orch ls` | 服务：应该在哪里跑，和实际在跑的对比。`--export` 把每份 spec 以 YAML 打印出来 |
| `ceph orch ps --hostname H` | 单个服务：状态、版本、内存。也可以用 `--daemon-type osd` 筛选 |
| `ceph orch apply -i spec.yaml --dry-run` | 预览一份 spec；去掉 `--dry-run` 就真的应用 |
| `ceph orch apply mon --placement="H1,H2,H3"` | 说明一个服务在哪里跑。也可以写数量（`"3"`）或 `label:mon` |
| `ceph orch daemon restart osd.N` | 重启一个服务实例。整个服务：`ceph orch restart SERVICE` |
| `ceph orch host maintenance enter H` | 停掉这台机器上的一切，并对它设 noout。做完后：`… maintenance exit H` |
| `ceph orch host drain H` | 把这台机器上的一切搬走；它的 OSD 被清空并删掉。然后 `ceph orch host rm H` |
| `ceph orch rm SERVICE` | 删掉一个服务和它正在跑的实例（OSD 不受影响） |

## 5. 维护标志、恢复与升级

第 15 节：打开开关，完成维护，再把开关关上。

| 命令 | 效果 |
|---|---|
| `ceph osd set noout` | 停掉的 OSD 不会被移出，所以短时间维护期间不会搬数据。用 `ceph osd unset noout` 撤销 |
| `ceph osd set-group noout H` | 同样的事，只对一台机器、一个 OSD 或一个 CRUSH bucket。用 `ceph osd unset-group noout H` 撤销 |
| `ceph osd set norebalance` | 暂停数据搬家。相关的还有：`nobackfill`、`norecover`。`pause` 会停掉 **所有** 读写 |
| `ceph osd set noscrub` | 负载很重或在修复时，暂停定期检查（scrub）。深度检查：`nodeep-scrub` |
| `ceph osd dump \| grep flags` | 现在对整个集群设了哪些开关（`ceph -s` 里也能看到） |
| `ceph config set osd osd_mclock_profile high_recovery_ops` | 让修复优先于平常的流量。默认是 `balanced`；另外还有 `high_client_ops` |
| `ceph config set osd osd_scrub_begin_hour 22` | 只在夜里检查，和 `osd_scrub_end_hour` 一起用 |
| `ceph orch host ok-to-stop H` | 停掉这台机器，会不会让某个 PG 没法用？ |
| `ceph orch upgrade check --ceph-version VERSION` | 新镜像能不能下载，哪些服务会变？ |
| `ceph orch upgrade start --ceph-version VERSION` | 一次升级一个服务，按安全的顺序：MGR、MON、OSD、MDS、RGW。每一个都等到可以安全停下时才动 |
| `ceph orch upgrade status` | 目标版本、进度和还剩多少。更多细节：`ceph -W cephadm` |
| `ceph orch upgrade pause` | 暂停；用 `resume` 继续，用 `stop` 取消 |
| `ceph orch ls --export > specs.yaml` | 备份所有服务的 spec。和 `ceph config dump`、CRUSH map 放在一起 |

为什么 `noout` 很重要：[[ceph-failure-and-recovery_zh#1. 故障的时间线|III-E-06 故障的时间线]]。

## 6. 监控、排障与基准测试

第 16 节：改设置之前先测量。

| 命令 | 效果 |
|---|---|
| `ceph osd status` | 每个 OSD：机器、用掉的空间、正在进行的操作、状态 |
| `ceph device ls` | 磁盘、用着它们的服务，以及它们预计还能用多久。磁盘健康（SMART）：`ceph device get-health-metrics DEVID` |
| `ceph tell osd.N dump_ops_in_flight` | 此刻卡在某个 OSD 里的请求：查 SLOW_OPS 时第一个看的地方。之前的请求：`dump_historic_ops` |
| `ceph tell osd.N config set debug_osd 10` | 让一个服务记更详细的日志。之后改回去（默认 1/5） |
| `ceph config set global log_to_file true` | cephadm 把日志写进 journald；这条命令让它同时在 `/var/log/ceph` 下写日志文件 |
| `ceph orch apply prometheus` | 监控工具；还有 grafana、alertmanager、node-exporter。bootstrap 会装好它们 |
| `ceph tell osd.N bench` | 直接对一个 OSD 做写入测试（1 GiB）。比较各个 OSD 找出慢盘；会增加负载 |
| `rados bench -p POOL 30 write --no-cleanup` | 30 秒的写入速度测试。然后用 `rados bench -p POOL 30 seq` 测读取。只在测试池上用 |
| `rados -p POOL cleanup` | 测完后删掉测试对象 |
| `rbd bench --io-type write POOL/IMG --io-total 1G` | 通过 librbd 测速度。它会覆盖数据，所以用一个可以扔掉的镜像 |
| `ceph tell osd.N compact` | 在 OSD 运行时整理它内部的数据库（RocksDB）；对因为删了大量数据而变慢的 OSD 可能有帮助 |
| `ceph-bluestore-tool fsck --path /var/lib/ceph/osd/ceph-N` | 检查一个 **已经停掉** 的 OSD。在 `cephadm shell --name osd.N` 里运行 |

## 7. 操作手册：给一台主机打补丁或重启

1. 开始之前，`ceph -s` 必须显示 HEALTH_OK。
2. `ceph orch host ok-to-stop H`
3. `ceph orch host maintenance enter H`
4. 装更新、重启，然后检查时钟同步和网络。
5. `ceph orch host maintenance exit H`
6. 等到每个 PG 都是 active+clean，再去下一台机器。

## 8. 操作手册：用 cephadm 升级 Ceph

1. 确认 `ceph -s` 显示 HEALTH_OK，并读一读版本说明。
2. `ceph orch upgrade check --ceph-version X.Y.Z`
3. `ceph orch upgrade start --ceph-version X.Y.Z`
4. 用 `ceph orch upgrade status` 跟着看。
5. `ceph versions`：每个服务现在都应该是新版本。
6. `ceph health detail`：处理所有新冒出来的警告。
