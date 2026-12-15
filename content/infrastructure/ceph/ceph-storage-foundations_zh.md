---
title: "III-E-04 存储基础"
unlisted: true
permalink: ceph/ceph_storage_foundations_zh
---

[[ceph-storage-foundations_en|III-E-04 English]] · [[infrastructure/ceph/index|III-E Ceph]] · [[ceph-overview_zh|III-E-01 Ceph 总览]]

这一篇在讲 Ceph 本身之前先交代背景。它讲 Ceph 在各种存数据的方式中处在什么位置，单台服务器上的存储层做什么，让许多台机器看到同样的文件需要什么，以及在真实应用里谁来避免写入互相打架。这一篇对应 *Ceph Overview* 海报的第 01、02、03 和 05 节。可以把存储想成一叠层，从下往上是：物理磁盘 → 每台服务器上的存储层（本地后端）→ 跨服务器管理数据的软件 → 程序使用它的方式（文件、块设备或对象）→ 应用。海报上的箭头表示谁用谁，不表示谁更快。

![III-E-08 Ceph Overview 海报第 01–05 节（英文）](ceph_storage.svg)

## 1. 五种存储栈

第 01 节比较了五种存储栈。每一种都由上到下分成四层：**程序看到的东西 → 谁管理数据 → 每台服务器上的存储层 → 物理磁盘**。

| 存储栈 | 客户端接口 | 数据管理 | 本地后端 → 磁盘 | 要点 |
|---|---|---|---|---|
| **单机 Linux** | 应用 → Linux VFS（统一的文件 API：`ls`、`cp`、`mv`） | ext4 / XFS / ZFS / Btrfs 管理本地文件和块 | SSD / NVMe / HDD，本地块设备 | `cat /home/user/test.txt` 经过 VFS。只有一台主机，没有共享。 |
| **Ceph**：文件 / 块 / 对象平台 | CephFS（共享目录）、RBD（虚拟块设备）、RGW（S3 对象接口） | RADOS / OSD：对象放置、副本或纠删码、恢复 | BlueStore → 裸块设备；元数据用 RocksDB；不是 POSIX 文件系统 | CephFS：MDS 处理元数据；客户端直接访问 OSD。MON 负责认证和集群映射，并不是每次 I/O 都要经过它。MDS 的日志和元数据也存在 RADOS 中。RBD 可以在客户端上承载 ext4 / XFS。 |
| **Lustre**：并行文件系统 | 客户端 → 共享命名空间，HPC 节点并行访问 | MDS / MDT（元数据目标）和 OSS / OST（文件数据目标） | ldiskfs 或 ZFS → 磁盘 | ldiskfs = 为 Lustre 改造的 ext4。文件条带可以跨多个 OST。保护来自底层的 RAID / ZFS。 |
| **BeeGFS**：并行文件系统 | 客户端 → 共享命名空间，供 HPC / AI 并行访问数据 | Meta 服务（元数据）和 storage 服务（文件数据） | ext4 → 磁盘（元数据），XFS → 磁盘（数据） | 这是常见搭配，但不是唯一选择；元数据和数据可以用不同后端。可选的 Buddy Mirroring 提供副本。 |
| **GlusterFS** | 客户端 → 分布式卷，共享命名空间 | Brick：服务器上的一个目录，由本地 POSIX 文件系统承载 | 通常 XFS → 磁盘 | 后端不能随意互换。本地文件系统 ≠ 分布式协议。共享命名空间 ≠ 自动复制。 |

Lustre、BeeGFS 等系统的比较，以及它们在超级计算（HPC）站点里各自承担什么工作，见 [[hpc-parallel-file-systems_zh|II-A-08 并行与分布式文件系统]]；底层的驱动器见 [[hpc-storage-devices-hdd-ssd-nvme_zh|II-A-07 存储设备]]。

## 2. 本地后端：数据在一台服务器上

第 02 节：

| 后端 | 技术 | 要点 |
|---|---|---|
| ext4 | 日志；成熟、通用 | inode 数量在格式化时确定 |
| XFS | 日志；大容量、并行 I/O | 动态 inode；不能原地缩小 |
| ZFS | 写时复制 + 校验和 + 存储池 | 快照、冗余；要规划内存 |
| Btrfs | 写时复制 + 校验和 + 子卷 | 快照、压缩；RAID 有限制 |
| ldiskfs | 源自 ext4，供 Lustre 使用 | 由 Lustre 管理；不是普通 ext4 |
| **BlueStore** | Ceph 自己的对象存储引擎 | 裸设备 + RocksDB；不是 POSIX |

- **日志（journal）：**先把你要改的东西记下来，再去改；崩溃之后，照着记录重来一遍。就像收银机的小票卷。
- **写时复制（CoW）：**从不覆盖。保留旧版本 A，把新版本 B 写到别处，把指针换到 B，然后释放 A 的空间。
- **校验和** 能发现损坏的数据；要修好它，得在别处有一份好的拷贝。
- **有日志不代表永远不丢数据。快照也不是一份独立的备份。**

## 3. 一个共享的文件视图

第 03 节。三台机器 A、B、C 打开 `/shared/project/data.bin`。一条路径意味着 **一个文件，而不是三份拷贝**。共享视图背后有两样东西：一个管理每个文件相关信息的管家（**元数据**，metadata：它的 ID、大小、权限，以及它的各块数据在哪里），以及存着这些数据块本身的许多服务器（对象、条带、块）。

共享视图要靠三项工作：

1. **名字：**一套共享的路径、文件信息，以及每个文件的数据在哪里。
2. **每台机器看到什么：**锁、缓存许可（caps 或租约），以及当某台机器本地缓存的那份过时时通知它。
3. **副本：**协调写入，以及出故障后判断哪一份才是对的。

各系统的协调方式不同：

| 系统 | 客户端缓存如何协调 |
|---|---|
| CephFS | 元数据服务器（MDS）发放 capability，说明每台机器可以缓存什么 |
| Lustre | 共享的锁系统 LDLM 处理冲突的访问 |
| BeeGFS | 锁 + 缓存超时；版本和配置很重要 |

这里的“caps”是 MDS 发放的、针对某一个文件的缓存许可。它们和 [[ceph-access-control-and-cephx_zh|III-E-07 访问控制与 CephX]] 中的 CephX 访问 caps 不是一回事。

**Ceph 怎样写三份副本（size = 3）：**机器把写请求发给 **主 OSD**，主 OSD 再转给另外两个存副本的 OSD。它们确认之后，主 OSD 才告诉机器写好了。`size=3` 是 Ceph 想要的副本数；`min_size=2` 是继续读写至少要有的副本数。它的意思不是“任意两个确认”；归置组的状态也要算进去。出故障后，剩下的副本互相核对，商定最新的版本，然后重建（[[ceph-failure-and-recovery_zh|III-E-06 故障与恢复]]）。

```mermaid
sequenceDiagram
    participant C as 客户端
    participant P as 主 OSD
    participant R1 as 副本 OSD 1
    participant R2 as 副本 OSD 2
    C->>P: 写入
    P->>R1: 复制
    P->>R2: 复制
    R1-->>P: 确认
    R2-->>P: 确认
    P-->>C: 应答
```

- 即使存储是严格一致的，两个程序同时写同一个地方，仍然可能互相覆盖；这是程序自己要解决的问题。
- 数据只有在提交了、刷到磁盘上、并且有了防故障的保护之后，才算安全。
- **到处都看到同样的文件，并不自动意味着有副本。**

## 4. 应用：谁协调什么

第 05 节：

| 场景 | 由谁协调 |
|---|---|
| **HPC / Slurm** | 由程序决定谁写哪里。在共享文件系统上用 MPI-IO 或 Parallel HDF5 时，四个进程（rank 0–3）写一个 100 GB 的文件，各自写自己那 25 GB。程序安排布局；文件系统处理共享访问（[[hpc-openmp-and-mpi_zh\|II-A-06 OpenMP 与 MPI]]）。 |
| **Kubernetes / Ceph** | 选对存储的种类。CephFS + CSI 提供很多 Pod 共享的文件夹（RWX）。RBD + CSI 提供一块虚拟磁盘，上面放 ext4 / XFS，一次只给一台机器用（RWO）。**永远不要在几台机器上以读写方式挂载同一个 ext4 RBD 镜像。**（[[ceph-csi-on-kubernetes_zh#6. 通过 CSI 使用 CephFS 和 RBD\|III-E-14 通过 CSI 使用 CephFS 和 RBD]]） |
| **挑选和检查存储** | 用你真实的文件大小、用户数和网络来测试。如果你已经有 Ceph 集群，先试试 CephFS 和 RBD，再考虑换别的。`lsblk -f` 列出磁盘；`df -Th` 列出已挂载的文件系统。 |
