---
title: "III.E.07 Ceph 访问控制与 CephX"
unlisted: true
permalink: ceph/ceph_access_control_and_cephx_zh
---

[[ceph-access-control-and-cephx_en|III.E.07 English]] · [[infrastructure/storage/ceph/index|III.E.00 Ceph]] · [[ceph-overview_zh|III.E.01 Ceph 总览]]

每个 Ceph 客户端都用 **CephX** 登录：身份证明自己持有密钥，附加在该身份上的 **caps** 决定它在每个守护进程上能做什么。本篇介绍身份、caps、规则和认证配置（auth profile）；谁与哪个守护进程通信；CephX 登录的六个步骤；典型的身份；管理身份的命令；以及请求必须通过的全部权限层。对应 *Ceph at a glance* 的面板 ⑦、*Ceph Overview* 海报的第 06、07、08、09 A 和 14 节，以及 *Ceph administration* 速查表的第 14 节。

![III.E.02 Ceph at a glance 面板 ⑦（英文）：访问控制](ceph_structure.svg)

## 1. 身份、caps、规则与认证配置

身份 → caps → 规则或认证配置；每次连接都会检查。

```mermaid
flowchart LR
    I["身份 · 谁<br/>client.alice、client.csi-cephfs、osd.0<br/>用密钥连接"] -->|拥有| C["Caps · 能做什么<br/>每种服务一组：mon · osd · mds · mgr"]
    C -->|包含| R["规则 · 由你编写<br/>allow rw pool=labpool namespace=team1"]
    C -->|包含| P["认证配置 · 由 Ceph 定义<br/>profile rbd = 一组现成的规则"]
```

| 术语 | 含义 |
|---|---|
| **身份** | 用密钥连接 Ceph 的主体（例如 `client.alice`、`osd.0`） |
| **Caps** | 附加在该身份上的权限。每次该身份连接时，Ceph 都会检查。 |
| **规则** | 你自己写的一条权限。可以按池、命名空间或标签限定。 |
| **认证配置（auth profile）** | Ceph 定义的一组有名字的权限，例如 `profile rbd`、`profile rbd-read-only`、`profile osd` 或 `profile mds`。是编写规则的捷径。 |

**身份、密钥和 caps 是三样东西：**密钥环或 Kubernetes Secret 中保存身份和一份密钥副本；caps 只保存在 MON 数据库中。

## 2. 标签规则

`allow rw tag cephfs data=labfs`

- 对文件系统 `labfs` 中**所有被标记为数据池的池**授予读写权限。
- 池加入文件系统时，Ceph 会自动加上这个标签，所以这条规则也覆盖**之后新增**的数据池。`pool=POOL` 规则只覆盖它点名的那一个池。
- `allow rw tag cephfs metadata=labfs` 对元数据池起同样的作用。

命名空间规则（`namespace=team1`）把客户端限制在池的一个分区内（[[ceph-data-placement_zh#7. 命名空间与归置组|III.E.05 命名空间]]）。

## 3. profile 一词的三种含义

| 名称 | 位置 | 含义 |
|---|---|---|
| 认证配置（auth profile） | Ceph，身份的 caps 中 | 该身份被允许做什么 |
| 纠删码配置（erasure-code profile） | Ceph，池上 | 纠删码池如何存储数据（例如 `k=4 m=2`；[[ceph-data-placement_zh#6. 副本与纠删码\|III.E.05 纠删码]]） |
| CSI ClientProfile | Kubernetes（ceph-csi-operator） | 在哪里、怎样连接 Ceph（[[ceph-csi-on-kubernetes_zh#2. 对象之间如何关联\|III.E.14 CSI 对象]]） |

## 4. 谁与哪个守护进程通信

*Ceph Overview* 第 06 节：五种客户端，同一个登录协议。每个守护进程检查 caps 的不同部分：**MON**（认证数据库 + 集群映射）负责认证并检查 mon caps；**MGR**（volumes、编排器、监控指标）按命令检查 mgr caps；**MDS**（CephFS 元数据、路径、POSIX）检查 mds caps：fsname、path；**OSD**（对象：文件数据、RBD 镜像）检查 osd caps：pool、tag、namespace。

| 客户端 | 通过什么找到 MON | 身份 + 密钥来自 | MON | MGR | MDS | OSD |
|---|---|---|---|---|---|---|
| `ceph` 命令行（每条命令登录一次） | `ceph.conf`（`mon_host`） | 密钥环；`--id` / `--keyring` | 登录、映射、MON 命令 | 子卷 + 编排器命令 | `ceph tell mds.*`（管理） | `ceph tell osd.*`（管理） |
| `rbd` / `rados` 工具 | `ceph.conf` | 密钥环 | 登录、映射 | — | — | 直接读写镜像和对象 |
| CephFS 挂载（内核 / ceph-fuse） | `ceph.conf` 或 `mon_addr` 选项 | 密钥环或 secretfile | 登录、映射、票据续期 | — | open、mkdir、rename、stat | 直接读写文件数据 |
| CSI controller 插件 | CephConnection / ConfigMap | Secret：userID + userKey | 登录、映射 | 创建 / 调整大小 / 删除子卷 | — | CSI 日志；创建 RBD 镜像 |
| CSI node 插件 + 节点内核 | CephConnection / ConfigMap | node-stage Secret，经由 kubelet | 登录、映射、票据续期 | — | 挂载 CephFS 子卷 | 文件数据；RBD 块 I/O |

每一行的开头都相同：在 MON 上做 CephX 登录 → 获得票据 + 映射 → 然后带着服务票据直接访问 MGR / MDS / OSD。**MON 从不在数据路径上。**

## 5. CephX 登录六步

*Ceph Overview* 第 07 节，所有客户端都一样：

1. **选择身份：**`client.NAME`，来自 `--id`、挂载设备串或 Secret。
2. **读取密钥：**来自密钥环或 Secret。密钥从不在网络上传输。
3. **挑战与应答：**客户端证明自己持有密钥；MON 查出它的 caps。
4. **认证票据：**用客户端密钥封装的会话密钥。有效期 72 小时。
5. **服务票据：**每种守护进程类型一张；携带身份 + caps，用轮换的密钥封装。1 小时。
6. **守护进程会话：**守护进程打开票据，反过来证明自己的身份，并检查每个请求。

```mermaid
sequenceDiagram
    participant C as 客户端
    participant M as MON
    participant D as MGR / MDS / OSD
    C->>M: 身份（密钥留在本地）
    M-->>C: 挑战
    C->>M: 持有密钥的证明
    M-->>C: 认证票据（72 小时）+ 映射
    C->>M: 请求服务票据
    M-->>C: 带 caps 的服务票据（1 小时）
    C->>D: 服务票据
    D-->>C: 守护进程证明自己；检查每个请求
```

新会话会立即看到 caps 的变化；已打开的会话可能还保留旧权限。**删除密钥不会终止正在进行的会话：**要驱逐（evict）客户端并把它加入黑名单（blocklist）。

## 6. 身份及其 caps

*Ceph Overview* 第 08 节（MON 数据库中的 caps，已缩写）：

| 身份 | Caps | 用途 |
|---|---|---|
| `client.admin` | 在 mon、mgr、mds、osd 上 `allow *` | 一切 |
| `client.viewer` | `mon r` · `mgr r` | 命令行查看状态 |
| `client.student` | `mon r` · `mds rw path=/students` · `osd rw data=labfs` | Linux 挂载 |
| `client.k8s-cephfs` | `mgr rw` · `mon r` · `mds rws path=/volumes/csi` · `osd` 元数据 + 数据 | CephFS CSI |
| `client.k8s-rbd` | mon 上 `profile rbd`；osd + mgr 上限定于池 `k8s-rbd` | RBD CSI |

**示例：`ceph fs authorize` 写入的 caps**（面板 ⑦）。`ceph fs authorize cephfs client.bb /filebb rw` 为每种服务生成一条规则；用 `ceph auth get client.bb` 查看：

```ini
[client.bb]
    key = AQ...
    caps mds = "allow rw fsname=cephfs path=/filebb"
    caps mon = "allow r fsname=cephfs"
    caps osd = "allow rw tag cephfs data=cephfs"
```

## 7. 以某个身份使用 ceph CLI

*Ceph Overview* 第 09 A 节，查看或管理：

1. 加载 `ceph.conf`（FSID、MON 地址）。
2. 选择身份（默认 `client.admin`）。
3. 在密钥环中找到它的密钥。
4. 在 MON 上做 CephX 登录。
5. 把命令发给 MON、MGR 或某个守护进程。
6. 该守护进程检查 caps，或回答 `EACCES`。

用 `ceph --id USER -s` 测试某个身份：起决定作用的是 caps，而不是 Linux 用户。以受限身份挂载 CephFS（第 09 B 节）见 [[cephfs-mounting-and-permissions_zh#3. 受限挂载的步骤|III.E.11 CephFS 挂载]]。

## 8. 管理身份

*Ceph administration* 第 14 节。最小权限：每个客户端一个身份。

| 命令 | 效果 |
|---|---|
| `ceph auth ls` | 所有身份及其 caps 和密钥 |
| `ceph auth get client.USER` | 密钥环格式；`-o FILE` 保存到文件（`chmod 600`） |
| `ceph auth get-key client.USER` | 只输出密钥，用于 secretfile 和 CSI Secret |
| `ceph auth get-or-create client.USER mon 'profile rbd' osd 'profile rbd pool=POOL' mgr 'profile rbd pool=POOL'` | 创建或获取限定于一个池的 RBD 用户。CSI 驱动需要比这更多的权限。 |
| `ceph fs authorize FS client.USER /DIR rw` | 限定于一棵目录树的客户端；`rws` 还允许快照 |
| `ceph auth caps client.USER mon 'allow r' osd 'allow rw pool=POOL'` | **替换**某身份的全部 caps。想保留的每个 cap 都要重写一遍。 |
| `ceph auth rm client.USER` | 删除身份。新的登录立即失败，但已建立的会话仍能继续：还要驱逐（evict）并封禁（blocklist）该客户端（第 5 节） |
| `ceph config generate-minimal-conf > ceph.conf` | 生成含 fsid 和 MON 地址的客户端 `ceph.conf`；其中不含密钥 |
| `ceph orch client-keyring set client.USER label:LABEL` | cephadm 在带该标签的主机上维护这个密钥环和 `ceph.conf` |
| `ceph --id USER -s` | 测试某个身份 |
| `ceph osd blocklist ls` | 当前被隔离的客户端地址。解除一个：`ceph osd blocklist rm ADDR` |
| `ceph config set global ms_cluster_mode secure` | 加密守护进程之间的流量（msgr2）。客户端：`ms_service_mode`、`ms_client_mode` |
| `ceph dashboard ac-user-create USER -i pw.txt administrator` | 创建带角色的 dashboard 登录；密码从文件读取 |

## 9. 每一层都必须放行

*Ceph Overview* 第 14 节。只有六层全部允许，请求才会成功：

| # | 层 | 问题 |
|---:|---|---|
| 1 | 网络 | MON 3300 / 6789 和守护进程 6800–7568 是否可达？ |
| 2 | CephX 认证 | 身份 + 密钥是否有效？ |
| 3 | CephX 授权 | caps 是否允许这个请求？ |
| 4 | POSIX | 属主、权限位、ACL、配额、fsGroup（[[cephfs-mounting-and-permissions_zh#5. 已挂载 CephFS 上的权限\|III.E.11 权限]]） |
| 5 | Kubernetes RBAC | 谁能读取 Secret、创建 PVC？ |
| 6 | PVC / Pod 策略 | 命名空间、绑定、securityContext |

海报页脚的三点澄清：

- **CephX 认证的是客户端和守护进程，而不是人：**同一台主机或同一个 StorageClass 上的所有人共用一个身份。人如何映射为 CephFS 上的 UID，以及为什么 CephX 密钥必须只放在可信组件中，见 [[identity-across-kubernetes-hpc-cephfs_zh#7. CephFS 与共享家目录|VI.I.03 跨 Kubernetes、HPC 与 CephFS 的身份]]。
- **CephX 不是加密；**加密靠 msgr2 的 secure 模式。
- **RWX 是 Kubernetes 的访问模式，不是 CephX 的 cap。**
