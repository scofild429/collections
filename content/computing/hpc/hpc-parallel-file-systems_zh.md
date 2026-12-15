---
title: "II-A-08 并行文件系统"
unlisted: true
permalink: notes/hpc/hpc_parallel_file_systems_zh
---

[[hpc-parallel-file-systems_en|II-A-08 English]] · [[computing/hpc/index|II-A HPC]] · [[hpc-overview_zh|II-A-01 HPC 总览]]

在计算集群上，可能有成千上万个程序在同一时刻读写同一批文件，普通的文件服务器根本跟不上。这一篇讲 **并行文件系统**（parallel file system）是怎么应付这种情况的，计算中心通常提供哪几种存储空间，以及四种常见系统的比较：Lustre、IBM Storage Scale（GPFS）、BeeGFS 和 CephFS。底层的硬盘见 [[hpc-storage-devices-hdd-ssd-nvme_zh|II-A-07 存储设备]]。

## 1. 为什么需要并行文件系统

NFS 是从一台服务器通过网络共享文件的常用办法。当成千上万个程序同时读写时，这一台服务器就成了瓶颈，就像繁忙的超市只开了一个收银台。并行文件系统用两个思路解决这个问题：

1. **把文件信息和文件内容分开。** 名称、文件夹、权限，以及每一块存在哪里，这些信息叫 **元数据**（metadata）。元数据服务器负责管它们，而文件内容放在许多台独立的存储服务器上。
2. **把每个文件分散到很多台服务器上（条带化，striping）。** 一个大文件被切成块，存放在许多存储目标上。这样许多台电脑，或者一台电脑同时开很多个数据流，就能用上所有服务器加起来的速度。

```mermaid
flowchart LR
  CL["客户端<br/>（计算节点）"] -->|"1. 打开：名称、权限、布局"| MD["元数据服务器"]
  CL -->|"2. 读/写条带 1"| S1["存储目标 1"]
  CL -->|"2. 读/写条带 2"| S2["存储目标 2"]
  CL -->|"2. 读/写条带 N"| SN["存储目标 N"]
```

## 2. HPC 站点的典型存储层级

计算中心通常提供好几种存储空间，每种的规则不一样：

| 层级 | 用途 | 典型特性 |
|---|---|---|
| Home | 源代码、设置、小文件 | 空间上限小、有备份，常用 NFS |
| Project / work | 课题组共享的数据 | 空间更大，有时有备份 |
| Scratch | 正在运行的作业读写数据 | 最快的并行文件系统。不备份，旧文件会被自动删除 |
| Archive | 把数据保存好几年 | 磁带或对象存储，取回数据很慢 |

哪种存储空间用哪个文件系统，由每个计算中心自己决定。

## 3. Lustre

Lustre（不是“Luster”）是大型超级计算机上用得最多的免费开源并行文件系统。在使用它的电脑看来，它就是一个普通的文件系统（POSIX 文件系统）。它有三种服务器，每种都有自己的存储（它的“目标”）：

| 服务 | 目标（存储） | 作用 |
|---|---|---|
| MGS：管理服务器 | MGT | 集群配置 |
| MDS：元数据服务器 | MDT | 命名空间：目录、名称、权限、文件布局 |
| OSS：对象存储服务器 | OST | 文件内容，条带化分布在各 OST 上 |

- **更多元数据容量**：*DNE*（Distributed Namespace，分布式命名空间）把文件夹分散到好几个 MDT 上。
- **小文件**：*Data-on-MDT*（DoM）可以把文件的开头部分放在 MDT 上，所以数据和元数据并不总是完全分开的。
- 服务器在 Linux 内核里运行，用 ldiskfs（基于 ext4）或 ZFS 存数据。它们和特定的内核版本绑得很紧。Lustre 很强大，但运维起来很费劲。

在使用 Lustre 的电脑上常用的命令：

```bash
lfs df -h                          # 每个 MDT 和 OST 的容量
lfs getstripe file                 # 文件是怎样条带化的
lfs setstripe -c 8 -S 4M dir/      # dir/ 中的新文件：8 个 OST，4 MiB 条带
```

把一个文件分散到更多 OST 上，对很多程序同时读的大文件有好处；如果你有一大堆小文件，反而有坏处。参见 [Lustre 架构](https://wiki.lustre.org/Lustre_Architecture_for_Admins)。

## 4. IBM Storage Scale（GPFS）

Storage Scale 是一个收费的并行文件系统，在 HPC 和大公司里都很常见。和 Lustre 不同，它 **没有单独的元数据服务器**。元数据分散在各台服务器上，哪台电脑正在用某个文件，就由它来照管这个文件的元数据。它把数据条带化到所有磁盘上，还能按你定的规则把文件挪到别的存储上（比如挪到磁带）。

## 5. BeeGFS

BeeGFS 也用同样的方式分工：**管理**、**元数据**和 **存储** 服务，再加上每台使用它的电脑上的一个 **客户端**。它也把文件条带化到各个存储目标上。参见 [BeeGFS 架构](https://doc.beegfs.io/latest/architecture/overview.html)。

人们常说它“比 Lustre 简单”。它的服务器是在后台运行的普通程序（**用户态守护进程**），跑在普通的文件系统（ext4、XFS、ZFS）之上，只有客户端是内核的一部分（内核模块）。这让安装和升级更简单。不过它到底有多简单，还是要看规模，以及在服务器出故障时你怎么让它继续运行（高可用）。

## 6. Ceph 与 CephFS

Ceph 是一个通用的存储系统，把数据分散到很多台服务器上。它的基础是 **RADOS**，一个可靠存放 **对象**（带名字的一块块数据）的地方。在 RADOS 之上，它提供三种用法：对象存储（**RGW**，用起来像 Amazon S3）、虚拟磁盘（**RBD**，块存储）和共享文件系统（**CephFS**）。参见 [Ceph 架构](https://docs.ceph.com/en/latest/architecture/)。

| 组件 | 作用 |
|---|---|
| OSD | 在一块磁盘上存放对象。保管额外的副本（副本机制）或修复用的数据（纠删码），出故障后重建数据 |
| MON | 保管集群的总地图；好几个 MON 必须意见一致（仲裁） |
| MGR | 监控和管理的附加模块 |
| MDS | 只用于 CephFS：记录文件夹和文件名，并在本机存一份元数据（缓存） |

- 在 CephFS 里，元数据和文件内容都作为对象存放在 **RADOS 池**（有名字的一组对象）里。MDS 服务器管理元数据，但它们没有自己的磁盘。
- **CRUSH** 规则决定哪些 OSD 存放每个池的数据，并把副本分开放，这样一次故障（一块磁盘、一台服务器、一个机架）不会把它们全毁掉。Ceph 不会自己把元数据放到 SSD 上。你可以给元数据池指定一条挑选 SSD 或 NVMe OSD 的规则，Ceph 也建议元数据用快的存储。参见 [创建 CephFS 文件系统](https://docs.ceph.com/en/latest/cephfs/createfs/) 和 [CRUSH 映射](https://docs.ceph.com/en/latest/rados/operations/crush-map/)。
- 优点：能自己修复，保护数据的方式很灵活，一个集群同时提供对象、块和文件存储。人们选它更多是看重灵活和抗故障，而不是最高的连续读写速度。一些计算中心用 CephFS 做 home 或 project 空间，scratch 空间更常用 Lustre、Storage Scale 或 BeeGFS。

Ceph 笔记详细讲解了这些内容，从 [[ceph-overview_zh|III-E-01 Ceph 总览]] 开始：各个服务、存储池与 PG、CephFS 子卷与挂载，以及在 Kubernetes 上使用 Ceph（Ceph CSI）。

## 7. 对比

“内核态”是说服务器软件在操作系统的核心里运行；“用户态”是说它作为普通程序运行。

| | Lustre | Storage Scale（GPFS） | BeeGFS | CephFS | NFS |
|---|---|---|---|---|---|
| 元数据 | 专用 MDS/MDT；DNE 横向扩展 | 分布在各节点 | 专用元数据服务 | MDS 守护进程；存于 RADOS | 单台服务器 |
| 数据 | 条带化到各 OST | 条带化到所有磁盘 | 条带化到各存储目标 | 由 CRUSH 放置的对象 | 单台服务器 |
| 服务器软件 | 内核态 | 内核态 | 用户态 | 用户态 | 内核态或用户态 |
| 典型 HPC 角色 | 大规模 scratch | scratch、project、企业 | 中小集群的 scratch | home/project、云存储 | home、软件目录 |
