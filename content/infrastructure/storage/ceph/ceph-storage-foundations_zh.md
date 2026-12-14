---
title: "III.E.04 Ceph 存储基础"
unlisted: true
permalink: ceph/ceph_storage_foundations_zh
---

[[ceph-storage-foundations_en|III.E.04 English]] · [[infrastructure/storage/ceph/index|III.E.00 Ceph]] · [[ceph-overview_zh|III.E.01 Ceph 总览]]

先不谈 Ceph 本身：它在各种存储栈中处于什么位置，本地后端在一台服务器上做什么，让许多节点看到同一个共享文件视图需要什么，以及在真实应用中谁来协调写入。本篇对应 *Ceph Overview* 海报的第 01、02、03 和 05 节。层次依次是：物理设备 → 本地后端 → 分布式数据管理 → 文件 / 块 / 对象接口 → 应用。海报上的箭头表示访问或依赖关系，不表示性能排名。

![III.E.08 Ceph Overview 海报第 01–05 节（英文）](ceph_storage.svg)

## 1. 五种存储栈

第 01 节比较了五种存储栈，每种都是**客户端接口 → 数据管理 → 本地后端 → 物理磁盘**：

| 存储栈 | 客户端接口 | 数据管理 | 本地后端 → 磁盘 | 要点 |
|---|---|---|---|---|
| **单机 Linux** | 应用 → Linux VFS（统一的文件 API：`ls`、`cp`、`mv`） | ext4 / XFS / ZFS / Btrfs 管理本地文件和块 | SSD / NVMe / HDD，本地块设备 | `cat /home/user/test.txt` 经过 VFS。只有一台主机，没有共享。 |
| **Ceph**：文件 / 块 / 对象平台 | CephFS（共享目录）、RBD（虚拟块设备）、RGW（S3 对象接口） | RADOS / OSD：对象放置、副本或纠删码、恢复 | BlueStore → 裸块设备；元数据用 RocksDB；不是 POSIX 文件系统 | CephFS：MDS 处理元数据；客户端直接访问 OSD。MON：认证和集群映射，并非每次 I/O 都经过。MDS 的日志和元数据也存在 RADOS 中。RBD 可以在客户端上承载 ext4 / XFS。 |
| **Lustre**：并行文件系统 | 客户端 → 共享命名空间，HPC 节点并行访问 | MDS / MDT（元数据目标）和 OSS / OST（文件数据目标） | ldiskfs 或 ZFS → 磁盘 | ldiskfs = 为 Lustre 改造的 ext4。文件条带可以跨多个 OST。保护来自底层的 RAID / ZFS。 |
| **BeeGFS**：并行文件系统 | 客户端 → 共享命名空间，供 HPC / AI 并行访问数据 | Meta 服务（元数据）和 storage 服务（文件数据） | ext4 → 磁盘（元数据），XFS → 磁盘（数据） | 这是常见搭配，但不是唯一选择；元数据和数据可以用不同后端。可选的 Buddy Mirroring 提供副本。 |
| **GlusterFS** | 客户端 → 分布式卷，共享命名空间 | Brick：服务器上的一个目录，由本地 POSIX 文件系统承载 | 通常 XFS → 磁盘 | 后端不能随意互换。本地文件系统 ≠ 分布式协议。共享命名空间 ≠ 自动复制。 |

Lustre、BeeGFS 以及各系统在 HPC 站点中扮演的角色，见 [[hpc-parallel-file-systems_zh|II.D.02 并行与分布式文件系统]]；底层的驱动器见 [[hpc-storage-devices-hdd-ssd-nvme_zh|II.D.01 存储设备]]。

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

- **日志（journal）：**记录事务 → 更新元数据 → 崩溃后重放。
- **写时复制（CoW）：**保留 A → 写入新的 B → 提交引用 → 回收不再使用的块。
- **校验和**能发现损坏；修复需要有效的冗余数据。
- **有日志 ≠ 零数据丢失。快照 ≠ 独立备份。**

## 3. 一个共享的文件视图

第 03 节。三个节点 A、B、C 打开 `/shared/project/data.bin`：一条路径 = **一个逻辑文件，而不是三份副本**。共享视图背后是*元数据控制*（ID、大小、权限、布局）和*分布式目标*（对象、条带、块）。

共享视图要靠三项工作：

1. **命名空间：**共享的路径、属性和数据映射。
2. **客户端视图：**锁、caps / 租约、缓存失效。
3. **副本：**协调写入，恢复权威数据。

各系统的协调方式不同：

| 系统 | 客户端缓存如何协调 |
|---|---|
| CephFS | MDS capability 协调客户端缓存 |
| Lustre | LDLM 分布式锁处理冲突访问 |
| BeeGFS | 锁 + 缓存超时；版本和配置很重要 |

这里的“caps”是 MDS 发放的、针对单个 inode 的缓存权限，并不是 [[ceph-access-control-and-cephx_zh|III.E.07 访问控制与 CephX]] 中的 CephX 访问 caps。

**一次 Ceph 副本写入（size = 3）：**客户端把写请求发给**主 OSD**，主 OSD 转发给副本 OSD 1 和 2。副本按要求确认后，主 OSD 再向客户端确认。`size=3` 是目标副本数；`min_size=2` 是允许 I/O 的门槛，而不是“任意两个 ACK”；PG 状态也要考虑。故障时：PG peering → 权威历史 → recovery / backfill（[[ceph-failure-and-recovery_zh|III.E.06 故障与恢复]]）。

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

- 强一致性并不能解决应用层的写竞争。
- 持久性 = 提交语义 + 刷盘 + 故障保护。
- **共享命名空间 ≠ 自动复制。**

## 4. 应用：谁协调什么

第 05 节：

| 场景 | 由谁协调 |
|---|---|
| **HPC / Slurm** | 由应用决定谁写哪里。在分布式文件系统上使用 MPI-IO / Parallel HDF5：对一个 100 GB 的文件，rank 0–3 各写自己的 25 GB 区域。应用协调布局；文件系统协调共享访问（[[hpc-openmp-and-mpi_zh\|II.C.01 OpenMP 与 MPI]]）。 |
| **Kubernetes / Ceph** | 选对接口。CephFS + CSI → 跨 Pod 共享的目录（RWX）。RBD + CSI → 块卷 → ext4 / XFS（RWO）。**永远不要在多台主机上以读写方式挂载同一个 ext4 RBD 镜像。**（[[ceph-csi-on-kubernetes_zh#6. 通过 CSI 使用 CephFS 和 RBD\|III.E.14 通过 CSI 使用 CephFS 和 RBD]]） |
| **选择和检查存储** | 用真实的文件大小、并发度和网络做基准测试。已有 Ceph 集群时：先集成 CephFS + RBD，再重新评估。`lsblk -f` 列出块设备；`df -Th` 列出已挂载的文件系统。 |
