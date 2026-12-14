---
title: "III.E.10 CephFS 结构与子卷"
unlisted: true
permalink: ceph/cephfs_structure_and_subvolumes_zh
---

[[cephfs-structure-and-subvolumes_en|III.E.10 English]] · [[infrastructure/storage/ceph/index|III.E.00 Ceph]] · [[ceph-overview_zh|III.E.01 Ceph 总览]]

CephFS 是一个 POSIX 文件系统：元数据由 MDS 守护进程提供，文件内容是 RADOS 对象。同一样东西可以从三个角度描述：卷和子卷（管理视角）、目录树（文件系统视角）、池和对象（RADOS 存储视角）。本篇把这三种视图对齐，展示卷如何拥有它的池、路径如何变成对象，逐步跟踪一次写入，并列出文件系统、MDS 守护进程、子卷和快照的相关命令。对应 *Ceph at a glance* 的面板 ②、⑤ 和 *Ceph administration* 速查表的第 09、10 节。挂载见 [[cephfs-mounting-and-permissions_zh|III.E.11 CephFS 挂载与权限]]。

![III.E.02 Ceph at a glance 面板 ②（英文）：CephFS 的三种视图，以及一次写入的步骤](ceph_structure.svg)

## 1. CephFS 的三种视图

面板 ② 把相同或相互对应的项目对齐排列；每个箭头都标明了多少对多少。

| 视图 1 · 管理（MGR volumes 模块；管理员、ceph-csi） | 视图 2 · 文件系统（POSIX 树；元数据由 MDS 提供） | 视图 3 · RADOS 存储（字节实际所在） |
|---|---|---|
| **卷（volume）**：`ceph fs volume create FS` = 1 个文件系统 + 它的池 + 它的 MDS 守护进程 | = **CephFS 文件系统**：从根 `/` 开始的一棵 POSIX 树；≥ 1 个活动 MDS + 备用 | 使用 1 → 多个 **RADOS 池**（1 个元数据池 + ≥ 1 个数据池；一个池只服务一个文件系统）。MGR 把它们命名为 `cephfs.FS.meta` / `cephfs.FS.data` |
| 1 → 多个**子卷组**：存放子卷的文件夹，默认 `_nogroup` | = **目录** `/volumes/<group>/`：子卷组就只是这个目录 | — |
| 1 → 多个**子卷**：配额、快照、访问 = 1 个 PV（ceph-csi）或 1 个 Manila 共享 | = **目录** `/volumes/<group>/<subvol>/<uuid>/`：客户端挂载的就是它；配额和布局在这里设置 | 布局可以选择 0 或 1 个**池命名空间**（`--namespace-isolated` → `fsvolumens_<subvol>`），即数据池中的一个分区，用于 CephX caps |
| 子卷以下，视图 1 就不再涉及：应用看到的只是普通目录和文件 | **子目录和文件**，元数据：名字、大小、属主、权限、布局（= inode），由 MDS 拥有并缓存 | MDS 把它们存在**元数据池**中：副本池，最好放在 SSD 上；每个目录分片一个对象 `<dir ino>.<frag>`，目录项以 omap 存储，另有每个 MDS 的日志。1 个目录 → 1+ 个对象 |
| — | **文件内容**，数据：字节按文件布局切成对象（默认每个 4 MB）；每个文件是一条字节流 | 客户端把它们条带化写入**数据池**：默认是副本池，也可以添加 EC 池；对象名 `<file ino>.<chunk>`，例如 `10000000abc.00000000` = 前 4 MB。1 个文件 → 0..n 个对象 |

池以下，视图 3 沿着[[ceph-data-placement_zh#1. 数据路径|III.E.05 数据路径]]继续：RADOS 对象（名字 + 字节 + xattr + omap；RADOS 只认识对象，不认识文件和目录）→ PG → OSD → BlueStore → 磁盘。

**每种视图由谁负责：**

| 守护进程 | 作用 |
|---|---|
| MGR | 运行 volumes 模块（视图 1） |
| MDS | 提供元数据（视图 2）；从不传输文件字节 |
| OSD | 每块磁盘一个；存储所有对象（视图 3） |
| MON | 保存集群映射：OSDMap、CRUSH map、FSMap |
| 客户端 | 向 MDS 询问名字，与 OSD 交换字节 |

## 2. 后端上的 CephFS

面板 ⑤（`ceph_structure.pdf` 第 2 页）：卷拥有池；目录和文件变成对象。

```mermaid
flowchart LR
    V["卷 vol1<br/>= 一个文件系统"] --> M["元数据池 · 恰好 1 个<br/>cephfs.vol1.meta · 副本池，SSD"]
    V --> D["默认数据池 · 1 个<br/>cephfs.vol1.data · 保持为副本池"]
    V -.-> E["额外数据池 · 0..n 个<br/>EC / SSD · ceph fs add_data_pool"]
    V -.-> S["MDS 守护进程（不是池）<br/>提供目录树、锁、日志"]
```

示例：`/volumes/grp1/sub1/<uuid>/report.pdf`（10 MB）：

| 用户视图（路径） | 后端：池 · RADOS 对象 |
|---|---|
| `/volumes` | meta · 目录对象 `<ino>.00000000` |
| └ `/grp1`（子卷组） | meta · 目录对象 |
| &nbsp;&nbsp;└ `/sub1`（子卷） | meta · 目录对象 |
| &nbsp;&nbsp;&nbsp;&nbsp;└ `/<uuid>/` | meta · 目录对象 |
| &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ `report.pdf` | data · `10000000abc.0000000[0-2]`（三个 4 MB 对象） |

- **组 / 子卷** = 目录 + 配额、快照、权限。
- `--pool_layout`：数据写入另一个数据池——这是唯一会改变数据物理去向的设置。
- `--namespace-isolated`：在同一个池中使用自己的 RADOS 命名空间，用于访问控制（CephX）；PG 不变（[[ceph-data-placement_zh#7. 命名空间与归置组|III.E.05 命名空间与 PG]]）。
- `ceph fs volume create` 会自动创建池和 MDS；`ceph fs new` 要求池事先已存在。

## 3. 一次写入的步骤

这些编号也标在面板 ② 的图上：

1. 客户端（内核挂载或 ceph-fuse）从 MON 获取集群映射：池、CRUSH 规则、OSD 和 MDS。
2. `open("…/<uuid>/report.pdf")` → MDS 返回 inode、它的布局和 capability（caps）。
3. 客户端自己把字节切成对象：`<inode 十六进制>.<偏移 ÷ 4 MB>`。数据路径上没有 MDS。
4. 用 CRUSH 计算 对象 → PG → OSD：没有查找表，也没有中心服务器。
5. 把每个对象发给主 OSD，主 OSD 用 BlueStore 写入，复制到副本，然后确认。
6. 新的大小 / mtime 发回 MDS：MDS 把它们记入元数据池中的日志，然后更新目录对象。

```mermaid
sequenceDiagram
    participant C as 客户端
    participant MON as MON
    participant MDS as MDS
    participant P as 主 OSD
    participant R as 副本 OSD
    C->>MON: 1. 获取映射
    C->>MDS: 2. open(report.pdf)
    MDS-->>C: inode、布局、caps
    Note over C: 3. 把字节切成对象<br/>4. CRUSH：对象 → PG → OSD
    C->>P: 5. 写入对象
    P->>R: 复制
    R-->>P: 确认
    P-->>C: 确认
    C->>MDS: 6. 新的大小 / mtime（记入日志）
```

## 4. 文件系统与 MDS 守护进程

*Ceph administration* 第 09 节。每个 rank：一个活动 MDS + 一个备用。

| 命令 | 效果 |
|---|---|
| `ceph fs ls` | 文件系统及其元数据池和数据池 |
| `ceph fs status FS` | MDS rank 及其状态、备用、客户端数量、池用量 |
| `ceph fs volume create FS` | 一次性创建池、文件系统和 MDS 服务 |
| `ceph orch apply mds FS --placement="2"` | 运行两个 MDS 守护进程：一个活动，一个备用 |
| `ceph fs set FS max_mds 2` | 活动 MDS rank 的数量，用于分摊元数据负载。至少保留一个备用。 |
| `ceph fs set FS allow_standby_replay true` | 备用 MDS 持续跟读活动 MDS 的日志，故障切换更快 |
| `ceph mds fail FS:0` | 强制 rank 0 切换到备用 |
| `ceph tell mds.FS:0 client ls` | 已连接的客户端：id、地址、挂载根、持有的 caps |
| `ceph tell mds.FS:0 client evict id=ID` | 驱逐并拉黑一个挂起的客户端；它必须重新挂载 |
| `ceph tell mds.FS:0 scrub start / recursive` | 校验整棵树的元数据。结果：`ceph tell mds.FS:0 damage ls` |
| `ceph fs add_data_pool FS POOL` | 挂接另一个数据池（EC、SSD …）。为目录指定：`setfattr -n ceph.dir.layout.pool` |
| `cephfs-top` | 按客户端的实时指标，类似 top。需要 `stats` MGR 模块和 `client.fstop` |
| `ceph fs set FS down true` | 平滑停止：刷写日志，然后停止 MDS rank。撤销：`down false` |
| `ceph fs fail FS` | 立即让文件系统下线；客户端会挂起。恢复：`ceph fs set FS joinable true` |
| `ceph fs volume rm FS --yes-i-really-mean-it` | **销毁数据：**删除文件系统及其池。需要 `mon_allow_pool_delete=true` |

## 5. 子卷、快照与配额

*Ceph administration* 第 10 节。子卷 = 目录 + 配额。

| 命令 | 效果 |
|---|---|
| `ceph fs subvolumegroup create FS GROUP` | 子卷组：每个租户一个，或者给 Kubernetes 用的 `csi` |
| `ceph fs subvolume create FS SUB --size 10737418240` | 带 10 GiB 配额的受管目录。非默认组用 `--group_name GROUP` |
| `ceph fs subvolume info FS SUB` | 路径、配额、用量。全部列出：`ceph fs subvolume ls FS` |
| `ceph fs subvolume getpath FS SUB` | 用于挂载或 `fs authorize` 的绝对路径 |
| `ceph fs subvolume resize FS SUB 21474836480` | 以字节为单位的新配额（20 GiB）。`--no_shrink` 拒绝缩到当前用量以下 |
| `ceph fs subvolume snapshot create FS SUB SNAP` | 某一时刻的快照。它位于同一个集群中：**不是备份** |
| `ceph fs subvolume snapshot clone FS SUB SNAP NEW` | 把快照复制成新的子卷。进度：`ceph fs clone status FS NEW` |
| `ceph fs subvolume rm FS SUB` | 删除子卷；存在快照时会被拒绝 |
| `ceph fs snap-schedule add / 1h` | 每小时给某个路径做快照（`snap_schedule` 模块）。保留 24 个：`… retention add / h 24` |
| `mkdir /mnt/DIR/.snap/SNAP` | 给任意目录做快照；需要 `rws` cap |
| `setfattr -n ceph.quota.max_bytes -v 10737418240 /mnt/DIR` | 给任意目录设 10 GiB 配额。由客户端自行执行 |
