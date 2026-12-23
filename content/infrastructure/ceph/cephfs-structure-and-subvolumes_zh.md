---
title: "III-E-10 CephFS 子卷"
unlisted: true
permalink: ceph/cephfs_structure_and_subvolumes_zh
---

[[cephfs-structure-and-subvolumes_en|III-E-10 English]] · [[infrastructure/ceph/index|III-E Ceph]] · [[ceph-overview_zh|III-E-01 Ceph 总览]]

**CephFS** 是 Ceph 的共享文件系统。它用起来像普通的 Linux 文件系统（遵循 **POSIX** 标准），但每个文件的相关信息（它的 **元数据**：名字、大小、属主）由元数据服务器（**MDS**）处理，文件内容则存成 RADOS 对象。同一样东西可以用三种方式描述：卷和子卷（管理员怎么管它）、一棵文件夹树（用户看到什么），以及池和对象（Ceph 怎么存它）。

这一篇先把三种视图对齐，再展示一个卷怎样拥有它的池、一条路径怎样变成对象，然后一步步跟踪一次写入，最后列出文件系统、MDS 守护进程、子卷和快照的命令。这一篇对应 *Ceph at a glance* 的面板 ②、⑤ 和 *Ceph administration* 速查表的第 09、10 节。挂载见 [[cephfs-mounting-and-permissions_zh|III-E-11 CephFS 挂载与权限]]。

![III-E-02 Ceph at a glance 面板 ②（英文）：CephFS 的三种视图，以及一次写入的步骤](ceph_structure.svg)

## 1. CephFS 的三种视图

面板 ② 把三种视图里相同或互相对应的东西对齐排好；每个箭头都标出两者之间是几对几的关系。

| 视图 1 · 管理（MGR volumes 模块；管理员和 ceph-csi 用它） | 视图 2 · 文件系统（文件夹树；元数据由 MDS 提供） | 视图 3 · RADOS 存储（字节真正住的地方） |
|---|---|---|
| **卷（volume）**：`ceph fs volume create FS` = 1 个文件系统 + 它的池 + 它的 MDS 守护进程 | = **CephFS 文件系统**：一棵从 `/` 开始的文件夹树；至少 1 个活动 MDS，外加备用 | 使用 1 → 多个 **RADOS 池**（1 个元数据池 + 至少 1 个数据池；一个池只属于一个文件系统）。MGR 把它们命名为 `cephfs.FS.meta` / `cephfs.FS.data` |
| 1 → 多个 **子卷组**：放子卷的文件夹，默认 `_nogroup` | = **文件夹** `/volumes/<group>/`：子卷组就只是这么一个文件夹 | — |
| 1 → 多个 **子卷**：一个带大小上限（配额）、快照和访问规则的文件夹 = 1 个 Kubernetes 卷（PV，通过 ceph-csi）或 1 个 OpenStack Manila 共享 | = **文件夹** `/volumes/<group>/<subvol>/<uuid>/`：机器挂载的就是它；配额和布局在这里设置 | 布局可以选 0 或 1 个 **池命名空间**（`--namespace-isolated` → `fsvolumens_<subvol>`），也就是数据池里一个有名字的分区，CephX 权限可以指向它 |
| 到了子卷下面，视图 1 就不管了：程序看到的只是普通的文件夹和文件 | **子文件夹和文件**，元数据：名字、大小、属主、权限、布局（合起来就是 **inode**），由 MDS 拥有并缓存 | MDS 把它们存在 **元数据池** 里：带副本，最好放在 SSD 上；文件夹的每一片一个对象 `<dir ino>.<frag>`，目录项以键值对（omap）存储，另外还有每个 MDS 的日志。1 个文件夹 → 1 个或多个对象 |
| — | **文件内容**，数据：字节按文件的布局切成对象（默认每个 4 MB）；每个文件是一条字节流 | 写文件的机器把它们分散写进 **数据池**：默认带副本，也可以加上纠删码池；对象名 `<file ino>.<chunk>`，比如 `10000000abc.00000000` = 前 4 MB。1 个文件 → 0 到 n 个对象 |

到了池下面，视图 3 沿着[[ceph-data-placement_zh#1. 数据路径|III-E-05 数据路径]]继续：一个 RADOS 对象（名字 + 字节 + 额外属性（xattr）+ 键值数据（omap）；RADOS 只认识对象，不认识文件和文件夹）→ PG → OSD → BlueStore → 磁盘。

**每种视图由谁来跑：**

| 守护进程 | 作用 |
|---|---|
| MGR | 运行 volumes 模块（视图 1） |
| MDS | 提供元数据（视图 2）；文件内容从不经过它 |
| OSD | 每块磁盘一个；存储每一个对象（视图 3） |
| MON | 保管各种地图：OSDMap、CRUSH map、FSMap |
| 客户端（使用 CephFS 的机器） | 向 MDS 打听名字，向 OSD 要字节 |

## 2. 后端上的 CephFS

面板 ⑤（`ceph_structure.pdf` 第 2 页）：卷拥有池；文件夹和文件变成对象。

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
| `/volumes` | meta · 文件夹对象 `<ino>.00000000` |
| └ `/grp1`（子卷组） | meta · 文件夹对象 |
| &nbsp;&nbsp;└ `/sub1`（子卷） | meta · 文件夹对象 |
| &nbsp;&nbsp;&nbsp;&nbsp;└ `/<uuid>/` | meta · 文件夹对象 |
| &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ `report.pdf` | data · `10000000abc.0000000[0-2]`（三个 4 MB 对象） |

- **组 / 子卷** = 一个文件夹，加上大小上限、快照和权限。
- `--pool_layout`：数据写进另一个数据池。这是唯一会改变数据实际去向的设置。
- `--namespace-isolated`：在同一个池里用自己的 RADOS 命名空间，用于访问控制（CephX）；PG 不变（[[ceph-data-placement_zh#7. 命名空间与归置组|III-E-05 命名空间与 PG]]）。
- `ceph fs volume create` 会替你创建池和 MDS；`ceph fs new` 要求池事先已经存在。

## 3. 一次写入的步骤

同样的编号也标在面板 ② 的图上：

1. 机器（通过内核挂载或 ceph-fuse）从监视器拿到集群地图：池、CRUSH 规则、OSD 和 MDS。
2. 机器调用 `open("…/<uuid>/report.pdf")`，MDS 送回文件的 inode、它的布局，以及缓存许可（caps）。
3. 机器自己把字节切成对象：`<inode 十六进制>.<偏移 ÷ 4 MB>`。数据从不经过 MDS。
4. 它用 CRUSH 依次算出每个对象属于哪个 PG、放在哪些 OSD 上：没有查找表，也没有中心服务器。
5. 它把每个对象发给主 OSD，主 OSD 用 BlueStore 写下来，复制给其他 OSD，然后确认。
6. 新的大小和修改时间（mtime）发回给 MDS，MDS 先把它们记进元数据池里的日志，再更新文件夹对象。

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

*Ceph administration* 第 09 节。每个 **rank**（一份元数据工作的位置）有一个活动 MDS，外加一个备用。

| 命令 | 效果 |
|---|---|
| `ceph fs ls` | 文件系统及其元数据池和数据池 |
| `ceph fs status FS` | MDS rank 和它们的状态、备用、连着的机器数、池用量 |
| `ceph fs volume create FS` | 一次性创建池、文件系统和 MDS 服务 |
| `ceph orch apply mds FS --placement="2"` | 运行两个 MDS 守护进程：一个活动，一个备用 |
| `ceph fs set FS max_mds 2` | 设置活动 MDS rank 的个数，用来分担元数据工作。始终至少留一个备用。 |
| `ceph fs set FS allow_standby_replay true` | 备用 MDS 跟着活动 MDS 写日志的进度一路读下去，这样接手更快 |
| `ceph mds fail FS:0` | 强制 rank 0 交给备用 |
| `ceph tell mds.FS:0 client ls` | 连着的机器：ID、地址、挂载的是哪个文件夹、持有哪些 caps |
| `ceph tell mds.FS:0 client evict id=ID` | 把一台卡住的机器踢出去并拉黑；它必须重新挂载 |
| `ceph tell mds.FS:0 scrub start / recursive` | 检查整棵树的元数据。用 `ceph tell mds.FS:0 damage ls` 看它发现了什么 |
| `ceph fs add_data_pool FS POOL` | 再加一个数据池（纠删码、SSD …）。用 `setfattr -n ceph.dir.layout.pool` 让某个文件夹指向它 |
| `cephfs-top` | 每台机器的实时数字，类似 `top` 命令。需要 `stats` MGR 模块和 `client.fstop` |
| `ceph fs set FS down true` | 干净地关闭：先把日志写出去，再停掉 MDS rank。用 `down false` 撤销 |
| `ceph fs fail FS` | 立刻让文件系统下线；在用它的机器会卡住。用 `ceph fs set FS joinable true` 恢复 |
| `ceph fs volume rm FS --yes-i-really-mean-it` | **销毁数据：**删除文件系统及其池。需要 `mon_allow_pool_delete=true` |

## 5. 子卷、快照与配额

*Ceph administration* 第 10 节。子卷是一个带大小上限（配额）的文件夹。

| 命令 | 效果 |
|---|---|
| `ceph fs subvolumegroup create FS GROUP` | 一个子卷组：每个客户或团队一个，或者给 Kubernetes 用的 `csi` |
| `ceph fs subvolume create FS SUB --size 10737418240` | 一个上限 10 GiB 的受管文件夹。加 `--group_name GROUP` 把它放进默认组以外的组 |
| `ceph fs subvolume info FS SUB` | 路径、上限、用掉的空间。用 `ceph fs subvolume ls FS` 全部列出 |
| `ceph fs subvolume getpath FS SUB` | 完整路径，用于挂载或 `fs authorize` |
| `ceph fs subvolume resize FS SUB 21474836480` | 以字节为单位的新上限（20 GiB）。`--no_shrink` 拒绝缩到已用量以下 |
| `ceph fs subvolume snapshot create FS SUB SNAP` | 这一刻的快照。它和原数据在同一个集群里，所以 **不是备份** |
| `ceph fs subvolume snapshot clone FS SUB SNAP NEW` | 把一个快照复制成新的子卷。用 `ceph fs clone status FS NEW` 看进度 |
| `ceph fs subvolume rm FS SUB` | 删掉它；有快照时会被拒绝 |
| `ceph fs snap-schedule add / 1h` | 每小时给一个路径做快照（`snap_schedule` 模块）。用 `… retention add / h 24` 保留最近 24 个 |
| `mkdir /mnt/DIR/.snap/SNAP` | 给任意文件夹做快照；需要 `rws` cap |
| `setfattr -n ceph.quota.max_bytes -v 10737418240 /mnt/DIR` | 给任意文件夹设 10 GiB 上限。由使用它的机器自己执行 |
