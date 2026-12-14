---
title: "III.E.01 Ceph 总览"
unlisted: true
permalink: ceph/ceph_overview_zh
---

[[ceph-overview_en|III.E.01 English]] · [[infrastructure/storage/ceph/index|III.E.00 Ceph]]

Ceph 是一个分布式存储系统，它在同一个对象存储 RADOS 之上提供块设备（RBD）、共享文件系统（CephFS）和 S3 对象存储（RGW）。本篇给出全局图景：三种前端、各个守护进程以及谁和谁通信、本文件夹中的三张海报及其读法，以及阅读其他 Ceph 笔记的顺序。

![III.E.08 Ceph Overview 海报第 01–14 节（英文）：存储基础、架构、访问与 Kubernetes CSI](ceph_storage.svg)

## 1. 一个集群，三种前端

*Ceph Overview* 海报第 04 节把架构画成四层：**客户端 → 访问接口 → RADOS 池与归置组 → OSD**。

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
| **RBD**，块设备 | 由 4 MiB 对象组成的精简配置镜像；通过 librbd 或内核 krbd 提供镜像和虚拟磁盘；块 I/O 直接发往 OSD | 只需 MON + OSD；灾备用 rbd-mirror | krbd、librbd（QEMU）、rbd-nbd、CSI |
| **CephFS**，共享文件系统 | 文件、目录、子卷；一个元数据池加一个或多个数据池；元数据 ↔ MDS，文件数据直接发往 OSD | 一个活动 MDS 和至少一个备用 MDS | 内核挂载、ceph-fuse、NFS、CSI |
| **RGW**，S3 对象存储 | 位于 RADOS 池前面、使用 librados 的无状态 HTTP 网关；存储桶和用户保存在某个 zone 的池中；多站点：realm → zonegroup → zone | RGW | 通过 HTTP 使用 S3 / Swift；外部 S3 客户端从不连接 MON |

这三种前端还有**三套独立的身份系统**：CephX `client.NAME` + caps（命令行、RBD、CephFS）；RGW 用户 + S3 密钥（仅对象存储）；Dashboard 用户 + 角色（Web 界面和 REST API）。CephX 见 [[ceph-access-control-and-cephx_zh|III.E.07 访问控制与 CephX]]，RGW 用户见 [[ceph-rgw-and-rados_zh|III.E.13 RGW 与 RADOS]]。

## 2. 守护进程

*Ceph administration* 速查表顶部（“Control plane”）展示了你在和谁通信、每个守护进程管理什么。管理员使用 `ceph` 命令行或 dashboard，它们需要 `ceph.conf`（MON 地址）和密钥环（`client.admin`）：`ceph …` 先询问 MON，`ceph orch …` 发往 MGR，`sudo cephadm …` 只作用于一台主机。

| 守护进程 | 作用 | 命令 |
|---|---|---|
| **MON**，集群权威 | 由法定人数保存权威的集群映射（OSDMap：池、`pg_num`、副本数、OSD up/in；CRUSH map：主机、机架、规则；MONMap、FSMap、MGRMap）、集中配置数据库以及所有 CephX 密钥和票据。端口 3300 / 6789。**不在 I/O 数据路径上。** | `ceph mon`、`ceph auth`、`ceph config` |
| **MGR**，管理模块 | 编排器、均衡器、PG 自动伸缩、dashboard、监控指标，以及管理 CephFS 子卷的 volumes 模块 | `ceph mgr`、`ceph orch`、`ceph balancer` |
| **cephadm**，部署守护进程 | 一个 MGR 模块，通过 SSH 连到主机，把每个守护进程运行在容器中；负责部署、重启和升级 | `cephadm shell`、`ls`、`logs`、`enter` |
| **OSD**，每块磁盘一个 | 用 BlueStore 存储对象；负责复制、恢复、scrub | `ceph osd` |
| **MDS**，仅 CephFS | 文件系统元数据（inode、路径、权限、inode capability）；其日志和元数据存放在 CephFS 元数据池中；每个文件系统一个活动 + 备用；执行 mds caps 和 POSIX 权限检查。RBD 和 RGW 不使用它。 | `ceph fs`、`ceph mds` |
| **RGW**，S3 和 Swift | 无状态 HTTP 网关；在负载均衡器后横向扩展 | `radosgw-admin` |
| 辅助服务 | NFS、rbd-mirror、crash、ingress、Prometheus、Grafana、告警 | `ceph orch apply …` |

每个客户端都先在 MON 登录并获取集群映射，然后**直接**与 MGR、MDS 或 OSD 通信；MON 从不在数据路径上（[[ceph-access-control-and-cephx_zh#4. 谁与哪个守护进程通信|III.E.07 谁与哪个守护进程通信]]）。对象如何找到它的 OSD，见 [[ceph-data-placement_zh|III.E.05 数据放置]]。

## 3. 三张海报

| 海报 | 文件 | 内容 |
|---|---|---|
| **Ceph at a glance** | `ceph_structure.svg`（第 1 页）、[[ceph_structure.pdf\|III.E.03 ceph_structure.pdf]]（第 1、2 页） | 第 1 页：面板 ① 数据路径、② CephFS 的三种视图、③ 副本与纠删码、④ 一台主机宕机、⑦ 访问控制。第 2 页：⑤ 后端上的 CephFS、⑥ 故障与恢复、⑧ 命名空间与 PG、⑨ 挂载、⑩ 权限、⑪–⑭ Ceph CSI、⑮ 命令参考 |
| **Ceph Overview** | `ceph_storage.svg`、[[ceph_storage.pdf\|III.E.09 ceph_storage.pdf]] | 第 1 页：第 01–05 节，存储基础与架构。第 2 页：第 06–14 节，访问、CephX 与 Kubernetes CSI |
| **Ceph administration** | `ceph_commands.svg`、[[ceph_commands.pdf\|III.E.16 ceph_commands.pdf]] | 第 1 页：第 01–08 节，集群核心与数据放置，附状态表。第 2 页：第 09–16 节，存储服务、安全与运维，另有四个操作手册 |

![III.E.02 Ceph at a glance 第 1 页（英文）：面板 ①–④ 和 ⑦](ceph_structure.svg)

*Ceph at a glance* 的 SVG 只显示第 1 页（第 2 页位于其可见区域之外）；第 2 页可在 PDF 中查看：

![[ceph_structure.pdf|III.E.03 ceph_structure.pdf]]

**怎样读管理速查表。**每一行是*命令 · 作用 · 提示或注意*。`大写` = 换成你自己的值。橙色条标记会改变集群状态的命令，红色条标记会销毁数据的命令。占位符：`H` 主机 · `N` OSD 编号 · `FS` 文件系统 · `POOL` 池 · `IMG` 镜像 · `SUB` 子卷 · `PGID` 归置组（如 `2.1f`）· `USER` 不带 `client.` 前缀的身份名 · `FSID` 集群 UUID。速查表针对 cephadm 管理的集群，Reef（18）及更新版本。各版本之间语法会有变化，请用 `COMMAND --help` 确认。来源：docs.ceph.com（cephadm、RADOS、CephFS、RBD、RGW）。

![III.E.15 Ceph administration 速查表（英文）：第 01–16 节与操作手册](ceph_commands.svg)

**海报中使用的默认值和示例名称。**对象大小 4 MB · 副本池 size 3 / min_size 2 · EC 池 min_size k+1 · OSD down 600 秒后标记为 out（`mon_osd_down_out_interval`）· 目标约每个 OSD 100 个 PG。文件系统 `labfs` / `cephfs` · 池 `labpool` · 命名空间 `team1` · Ceph 用户 `client.bb`、`client.csi-cephfs` · Linux 用户 `aa`。

## 4. 各面板在哪里讲解

| 面板或小节 | 笔记 |
|---|---|
| *Overview* 01、02、03、05 | [[ceph-storage-foundations_zh\|III.E.04 存储基础]] |
| *Overview* 04；*administration* 控制平面 | 本篇 |
| *At a glance* ①、③、⑧；*administration* 数据路径 | [[ceph-data-placement_zh\|III.E.05 数据放置]] |
| *At a glance* ④、⑥；*administration* 状态表 | [[ceph-failure-and-recovery_zh\|III.E.06 故障与恢复]] |
| *At a glance* ⑦；*Overview* 06、07、08、09 A、14；*administration* 14 | [[ceph-access-control-and-cephx_zh\|III.E.07 访问控制与 CephX]] |
| *At a glance* ②、⑤；*administration* 09、10 | [[cephfs-structure-and-subvolumes_zh\|III.E.10 CephFS 结构与子卷]] |
| *At a glance* ⑨、⑩、⑮（挂载）；*Overview* 09 B | [[cephfs-mounting-and-permissions_zh\|III.E.11 CephFS 挂载与权限]] |
| *Administration* 11、12 | [[ceph-rbd-block-devices_zh\|III.E.12 RBD 块设备]] |
| *Administration* 13 | [[ceph-rgw-and-rados_zh\|III.E.13 RGW 与 RADOS]] |
| *At a glance* ⑪–⑮；*Overview* 10–13 | [[ceph-csi-on-kubernetes_zh\|III.E.14 Kubernetes 上的 Ceph CSI]] |
| *Administration* 01–04、15、16；两个操作手册 | [[ceph-cluster-operations_zh\|III.E.17 集群运维]] |
| *Administration* 05–08；两个操作手册 | [[ceph-osd-pool-and-pg-administration_zh\|III.E.18 OSD、池与 PG 管理]] |

## 5. 阅读顺序

1. [[ceph-storage-foundations_zh|III.E.04 存储基础]]：Ceph 在各种存储栈、本地后端和共享文件系统中的位置。
2. [[ceph-data-placement_zh|III.E.05 数据放置]]：对象、池、归置组、CRUSH 和 OSD。
3. [[ceph-failure-and-recovery_zh|III.E.06 故障与恢复]]：磁盘或主机故障时发生什么。
4. [[ceph-access-control-and-cephx_zh|III.E.07 访问控制与 CephX]]：身份、caps 和登录协议。
5. [[cephfs-structure-and-subvolumes_zh|III.E.10 CephFS 结构与子卷]]和 [[cephfs-mounting-and-permissions_zh|III.E.11 CephFS 挂载与权限]]：共享文件系统。
6. [[ceph-rbd-block-devices_zh|III.E.12 RBD 块设备]]和 [[ceph-rgw-and-rados_zh|III.E.13 RGW 与 RADOS]]：另外两种前端。
7. [[ceph-csi-on-kubernetes_zh|III.E.14 Kubernetes 上的 Ceph CSI]]：为 Pod 提供 CephFS 和 RBD 卷。
8. [[ceph-cluster-operations_zh|III.E.17 集群运维]]和 [[ceph-osd-pool-and-pg-administration_zh|III.E.18 OSD、池与 PG 管理]]：日常运行集群。

Kubernetes 一侧的 PV、PVC 和 StorageClass（Ceph CSI 接入的就是它们）的一般概念，见 [[k8s-volumes-and-persistent-storage_zh|III.C.13 Kubernetes 卷与持久存储]]。一个人的身份如何在 Linux、Slurm 和 Kubernetes 中成为 CephFS 上的 UID/GID，见 [[identity-across-kubernetes-hpc-cephfs_zh#7. CephFS 与共享家目录|VI.I.03 跨 Kubernetes、HPC 与 CephFS 的身份]]。CephFS 与 HPC scratch 常用的并行文件系统（Lustre、IBM Storage Scale、BeeGFS）相比如何，见[[hpc-parallel-file-systems_zh#7. 对比|II.D.02 并行与分布式文件系统第 7 节]]。
