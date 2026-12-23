---
title: "III-E-01 Ceph 总览"
unlisted: true
permalink: ceph/ceph_overview_zh
---

[[ceph-overview_en|III-E-01 English]] · [[infrastructure/ceph/index|III-E Ceph]]

**Ceph** 把许多普通服务器上的磁盘变成一个大的、会自己修复的存储池。一块磁盘甚至一整台服务器坏了，你的数据也还在，因为 Ceph 在别的机器上存着副本。它底下是一个对象存储，叫 **RADOS**；在它上面，Ceph 提供三种用这些空间的方式：虚拟磁盘（**RBD**）、许多机器可以同时用的共享文件系统（**CephFS**），以及通过网络访问的 S3 式对象存储（**RGW**）。

这一篇给出全局图景：三种入口、后台程序（**守护进程**，daemon）以及谁和谁打交道、这个文件夹里的三张海报和它们的读法，以及读其他 Ceph 笔记的顺序。

![III-E-08 Ceph Overview 海报第 01–14 节（英文）：存储基础、架构、访问与 Kubernetes CSI](ceph_storage.svg)

## 1. 一个集群，三种前端

*Ceph Overview* 海报第 04 节把整体设计画成四层：**使用存储的机器 → 三种入口 → RADOS 池和归置组 → OSD（每块磁盘一个）**。

```mermaid
flowchart TD
    C1["S3 / Swift 应用"] -->|HTTPS| RGW["RGW · RADOS 网关"]
    C2["虚拟机 / 数据库"] --> RBD["RBD · RADOS 块设备"]
    C3["Kubernetes CSI"] --> RBD
    C3 --> FS["CephFS · POSIX 文件系统"]
    C4["POSIX / HPC 客户端"] --> FS
    FS <-->|元数据| MDS["MDS（仅 CephFS）"]
    RGW --> P["RADOS 池 → 归置组"]
    RBD --> P
    FS -->|文件数据| P
    MDS -->|日志 + 元数据| P
    P -->|CRUSH| O["OSD：SSD / HDD / NVMe 上的 BlueStore"]
    MON["MON 法定人数：集群映射 + CephX"] -.-> C1
    MON -.-> FS
```

| 前端 | 是什么 | 守护进程 | 客户端 |
|---|---|---|---|
| **RBD**，虚拟磁盘 | 由 4 MiB 对象组成的镜像，写满多少才占多少空间；通过 librbd 或内核的 krbd 使用；读写直接发给 OSD | 只要 MON + OSD；灾备用 rbd-mirror | krbd、librbd（QEMU）、rbd-nbd、CSI |
| **CephFS**，共享文件系统 | 文件、文件夹、子卷；一个池存文件的相关信息（元数据），再加一个或多个池存数据；文件信息走 MDS，文件内容直接发给 OSD | 一个活动 MDS，外加至少一个备用 | 内核挂载、ceph-fuse、NFS、CSI |
| **RGW**，S3 对象存储 | 挡在 RADOS 池前面的网关，自己什么都不存，用 librados；存储桶和用户存在一个 zone 的池里；跨站点时按 realm → zonegroup → zone 分层 | RGW | 通过 HTTP 用 S3 / Swift；外面的 S3 用户从不和 MON 打交道 |

这三种入口还有 **三套各自独立的用户系统**：CephX `client.NAME` 加它的权限（caps），用于命令行、RBD 和 CephFS；RGW 用户加 S3 密钥，只用于对象存储；dashboard 用户加角色，用于网页界面和它的 API。CephX 见 [[ceph-access-control-and-cephx_zh|III-E-07 访问控制与 CephX]]，RGW 用户见 [[ceph-rgw-and-rados_zh|III-E-13 RGW 与 RADOS]]。

## 2. 守护进程

*Ceph administration* 速查表顶部（“Control plane”）展示你在和谁打交道、每个守护进程照看什么。管理员用 `ceph` 命令或网页 dashboard，它们需要 `ceph.conf`（监视器在哪里）和一个密钥环（`client.admin` 的密码文件）。`ceph …` 先问一个监视器，`ceph orch …` 交给管理器（MGR），`sudo cephadm …` 只在一台机器上动手。

| 守护进程 | 作用 | 命令 |
|---|---|---|
| **MON**（监视器），集群的记录员 | 保管集群的正式地图、集中的设置，以及所有 CephX 密钥和票据。端口 3300 / 6789 | `ceph mon`、`ceph auth`、`ceph config` |
| **MGR**（管理器），附加模块 | 编排器、均衡器、PG 自动伸缩、dashboard、监控数字，以及管理 CephFS 子卷的 volumes 模块 | `ceph mgr`、`ceph orch`、`ceph balancer` |
| **cephadm**，安装守护进程 | 一个 MGR 模块，通过 SSH 登录每台机器，把每个守护进程放在容器里运行；负责安装、重启和升级它们 | `cephadm shell`、`ls`、`logs`、`enter` |
| **OSD**，每块磁盘一个 | 用 BlueStore 存对象；保存副本、修复、检查 | `ceph osd` |
| **MDS**（元数据服务器），只用于 CephFS | 保管关于文件的信息（inode 编号、路径、权限、谁可以缓存什么）。RBD 和 RGW 不用它 | `ceph fs`、`ceph mds` |
| **RGW**，S3 和 Swift | 自己什么都不存的网关；要扛更多流量，就在负载均衡器后面多加几个 | `radosgw-admin` |
| 辅助服务 | NFS、rbd-mirror、崩溃报告、ingress、Prometheus、Grafana、告警 | `ceph orch apply …` |

**关于监视器。** 几个监视器组成一组，必须意见一致（**法定人数**，quorum）。它们保管的地图有 OSDMap（池、`pg_num`、副本数、哪些 OSD 是 up/in）、CRUSH map（机器、机架、规则）、MONMap、FSMap 和 MGRMap。**你的数据从不经过监视器。**

**关于 MDS。** 每个文件系统有一个活动 MDS，另有备用。它的日志和记录存在 CephFS 元数据池里。它负责执行 mds caps 和普通的文件权限。

每台机器都先在一个监视器上登录、拿到地图，然后 **直接** 和 MGR、MDS 或 OSD 打交道；数据从不经过监视器（[[ceph-access-control-and-cephx_zh#4. 谁与哪个守护进程通信|III-E-07 谁与哪个守护进程通信]]）。对象如何找到它的 OSD，见 [[ceph-data-placement_zh|III-E-05 数据放置]]。

## 3. 三张海报

| 海报 | 文件 | 内容 |
|---|---|---|
| **Ceph at a glance** | `ceph_structure.svg`（第 1 页）、[[ceph_structure.pdf\|III-E-03 ceph_structure.pdf]]（第 1、2 页） | 第 1 页：面板 ① 数据路径、② CephFS 的三种视图、③ 副本与纠删码、④ 一台主机停机、⑦ 访问控制。第 2 页：⑤ 后端上的 CephFS、⑥ 故障与恢复、⑧ 命名空间与 PG、⑨ 挂载、⑩ 权限、⑪–⑭ Ceph CSI、⑮ 命令参考 |
| **Ceph Overview** | `ceph_storage.svg`、[[ceph_storage.pdf\|III-E-09 ceph_storage.pdf]] | 第 1 页：第 01–05 节，存储基础与架构。第 2 页：第 06–14 节，访问、CephX 与 Kubernetes CSI |
| **Ceph administration** | `ceph_commands.svg`、[[ceph_commands.pdf\|III-E-16 ceph_commands.pdf]] | 第 1 页：第 01–08 节，集群核心与数据放置，附状态表。第 2 页：第 09–16 节，存储服务、安全与运维，另有四个操作手册 |

![III-E-02 Ceph at a glance 第 1 页（英文）：面板 ①–④ 和 ⑦](ceph_structure.svg)

*Ceph at a glance* 的 SVG 只显示第 1 页（第 2 页在它的可见区域之外）；第 2 页在 PDF 里能看到：

![[ceph_structure.pdf|III-E-03 ceph_structure.pdf]]

**怎样读管理速查表。**每一行是 *命令 · 它做什么 · 提示或警告*。橙色条标出会改动集群的命令，红色条标出会销毁数据的命令。`大写` 的部分要换成你自己的值：

| 占位符 | 代表 |
|---|---|
| `H` | 机器（主机） |
| `N` | OSD 编号 |
| `FS`、`POOL`、`IMG`、`SUB` | 文件系统、池、镜像、子卷 |
| `PGID` | 归置组，比如 `2.1f` |
| `USER` | 不带 `client.` 前缀的用户名 |
| `FSID` | 集群独一无二的 ID |

速查表针对 cephadm 管理的集群，适用于 Reef（18）及更新的版本。命令细节在各版本之间会变，所以用 `COMMAND --help` 查一下。来源：docs.ceph.com（cephadm、RADOS、CephFS、RBD、RGW）。

![III-E-15 Ceph administration 速查表（英文）：第 01–16 节与操作手册](ceph_commands.svg)

**海报上的默认值：**

- 对象大小是 4 MB。
- 每份数据有 3 份副本（size 3），至少要有 2 份才能继续工作（min_size 2）。使用纠删码时，min_size 是 k+1。
- 停掉的 OSD 会在 600 秒后被移出（`mon_osd_down_out_interval`）。
- 目标是每个 OSD 大约 100 个 PG。

**海报上的示例名字：**文件系统 `labfs` / `cephfs`，池 `labpool`，命名空间 `team1`，Ceph 用户 `client.bb` 和 `client.csi-cephfs`，Linux 用户 `aa`。

## 4. 各面板在哪里讲解

| 面板或小节 | 笔记 |
|---|---|
| *Overview* 01、02、03、05 | [[ceph-storage-foundations_zh\|III-E-04 存储基础]] |
| *Overview* 04；*administration* 控制平面 | 本篇 |
| *At a glance* ①、③、⑧；*administration* 数据路径 | [[ceph-data-placement_zh\|III-E-05 数据放置]] |
| *At a glance* ④、⑥；*administration* 状态表 | [[ceph-failure-and-recovery_zh\|III-E-06 故障与恢复]] |
| *At a glance* ⑦；*Overview* 06、07、08、09 A、14；*administration* 14 | [[ceph-access-control-and-cephx_zh\|III-E-07 访问控制与 CephX]] |
| *At a glance* ②、⑤；*administration* 09、10 | [[cephfs-structure-and-subvolumes_zh\|III-E-10 CephFS 结构与子卷]] |
| *At a glance* ⑨、⑩、⑮（挂载）；*Overview* 09 B | [[cephfs-mounting-and-permissions_zh\|III-E-11 CephFS 挂载与权限]] |
| *Administration* 11、12 | [[ceph-rbd-block-devices_zh\|III-E-12 RBD 块设备]] |
| *Administration* 13 | [[ceph-rgw-and-rados_zh\|III-E-13 RGW 与 RADOS]] |
| *At a glance* ⑪–⑮；*Overview* 10–13 | [[ceph-csi-on-kubernetes_zh\|III-E-14 Kubernetes 上的 Ceph CSI]] |
| *Administration* 01–04、15、16；两个操作手册 | [[ceph-cluster-operations_zh\|III-E-17 集群运维]] |
| *Administration* 05–08；两个操作手册 | [[ceph-osd-pool-and-pg-administration_zh\|III-E-18 OSD、池与 PG 管理]] |

## 5. 阅读顺序

1. [[ceph-storage-foundations_zh|III-E-04 存储基础]]：Ceph 在其他各种存储、单台服务器存储和共享文件系统之间处在什么位置。
2. [[ceph-data-placement_zh|III-E-05 数据放置]]：对象、池、归置组、CRUSH 和 OSD：数据怎样找到它的磁盘。
3. [[ceph-failure-and-recovery_zh|III-E-06 故障与恢复]]：磁盘或机器坏了会发生什么。
4. [[ceph-access-control-and-cephx_zh|III-E-07 访问控制与 CephX]]：用户、他们的权限，以及怎样登录。
5. [[cephfs-structure-and-subvolumes_zh|III-E-10 CephFS 结构与子卷]]和 [[cephfs-mounting-and-permissions_zh|III-E-11 CephFS 挂载与权限]]：共享文件系统。
6. [[ceph-rbd-block-devices_zh|III-E-12 RBD 块设备]]和 [[ceph-rgw-and-rados_zh|III-E-13 RGW 与 RADOS]]：另外两种入口。
7. [[ceph-csi-on-kubernetes_zh|III-E-14 Kubernetes 上的 Ceph CSI]]：为 Pod 提供 CephFS 和 RBD 卷。
8. [[ceph-cluster-operations_zh|III-E-17 集群运维]]和 [[ceph-osd-pool-and-pg-administration_zh|III-E-18 OSD、池与 PG 管理]]：日复一日地照看集群。

Kubernetes 那边的 PV、PVC 和 StorageClass（Ceph CSI 插进去的就是它们）的一般概念，见 [[k8s-volumes-and-persistent-storage_zh|III-C-13 Kubernetes 卷与持久存储]]。一个人的身份怎样在 Linux、Slurm 和 Kubernetes 之间变成 CephFS 上的 UID/GID，见 [[identity-across-kubernetes-hpc-cephfs_zh#7. CephFS 与共享家目录|VI-I-03 跨 Kubernetes、HPC 与 CephFS 的身份]]。CephFS 和超级计算机上常用来做高速临时空间（scratch）的并行文件系统（Lustre、IBM Storage Scale、BeeGFS）比起来怎样，见[[hpc-parallel-file-systems_zh#7. 对比|II-A-08 并行与分布式文件系统第 7 节]]。
