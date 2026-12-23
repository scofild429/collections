---
title: "III-E-07 CephX 权限"
unlisted: true
permalink: ceph/ceph_access_control_and_cephx_zh
---

[[ceph-access-control-and-cephx_en|III-E-07 English]] · [[infrastructure/ceph/index|III-E Ceph]] · [[ceph-overview_zh|III-E-01 Ceph 总览]]

任何用 Ceph 的东西（一条命令、一个挂载的文件夹、一个 Kubernetes 驱动）都得先登录。Ceph 的登录系统叫 **CephX**。每个用户，也就是每个 **身份**（identity），要证明自己手里有一把密钥，就像门禁密码。附在这个身份上的权限叫 **caps**（capabilities 的缩写），它们决定这个身份在每个 Ceph 服务上能做什么。

这一篇讲身份、caps、规则和现成的权限组合（认证配置，auth profile）；谁和哪个服务打交道；CephX 登录的六个步骤；常见的身份；管理它们的命令；以及一个请求要通过的所有权限关卡。这一篇对应 *Ceph at a glance* 的面板 ⑦、*Ceph Overview* 海报的第 06、07、08、09 A 和 14 节，以及 *Ceph administration* 速查表的第 14 节。

![III-E-02 Ceph at a glance 面板 ⑦（英文）：访问控制](ceph_structure.svg)

## 1. 身份、caps、规则与认证配置

三者的关系是：身份拥有 caps，caps 由规则或认证配置组成。每次连接 Ceph，这些都会被检查。

```mermaid
flowchart LR
    I["身份 · 谁<br/>client.alice、client.csi-cephfs、osd.0<br/>用密钥连接"] -->|拥有| C["Caps · 能做什么<br/>每种服务一组：mon · osd · mds · mgr"]
    C -->|包含| R["规则 · 由你编写<br/>allow rw pool=labpool namespace=team1"]
    C -->|包含| P["认证配置 · 由 Ceph 定义<br/>profile rbd = 一组现成的规则"]
```

| 术语 | 含义 |
|---|---|
| **身份** | 谁在用一把密钥连接 Ceph（比如 `client.alice`、`osd.0`） |
| **Caps** | 附在这个身份上的权限。这个身份每次连接，Ceph 都会检查。 |
| **规则** | 你自己写的一条权限。可以限定在一个池、一个命名空间或一个标签上。 |
| **认证配置（auth profile）** | Ceph 预先定义好的一组权限，比如 `profile rbd`、`profile rbd-read-only`、`profile osd` 或 `profile mds`。是条捷径，省得你自己写规则。 |

**身份、密钥和 caps 是三样不同的东西：**密钥环文件（或一个 Kubernetes Secret）里存着身份的名字和一份密钥；caps 只存在监视器的数据库里。

## 2. 标签规则

`allow rw tag cephfs data=labfs`

- 对文件系统 `labfs` 里 **所有贴着“数据池”标签的池** 给读写权限。
- 一个池加入文件系统时，Ceph 会自己贴上这个标签，所以这条规则也覆盖 **以后再加** 的数据池。`pool=POOL` 规则只覆盖它点名的那一个池。
- `allow rw tag cephfs metadata=labfs` 对元数据池起同样的作用。

命名空间规则（`namespace=team1`）把一个用户关在池的一个分区里（[[ceph-data-placement_zh#7. 命名空间与归置组|III-E-05 命名空间]]）。

## 3. profile 一词的三种含义

| 名称 | 位置 | 含义 |
|---|---|---|
| 认证配置（auth profile） | Ceph，在一个身份的 caps 里 | 这个身份可以做什么 |
| 纠删码配置（erasure-code profile） | Ceph，在一个池上 | 纠删码池怎样存数据（比如 `k=4 m=2`；[[ceph-data-placement_zh#6. 副本与纠删码\|III-E-05 纠删码]]） |
| CSI ClientProfile | Kubernetes（ceph-csi-operator） | 去哪里、怎样连接 Ceph（[[ceph-csi-on-kubernetes_zh#2. 对象之间如何关联\|III-E-14 CSI 对象]]） |

## 4. 谁与哪个守护进程通信

*Ceph Overview* 第 06 节：五种用户，一种登录方式。每个 Ceph 服务检查 caps 里属于自己的那一部分。**MON**（监视器：登录数据库和集群地图）检查你的登录和 mon caps。**MGR**（管理器：volumes、编排器、监控数字）对每条命令检查 mgr caps。**MDS**（CephFS 元数据：路径、文件权限）检查 mds caps：哪个文件系统、哪条路径。**OSD**（对象：文件数据、RBD 镜像）检查 osd caps：池、标签、命名空间。

| 谁 | 通过什么找到监视器 | 身份 + 密钥从哪来 | MON | MGR | MDS | OSD |
|---|---|---|---|---|---|---|
| `ceph` 命令行（每条命令登录一次） | `ceph.conf`（`mon_host`） | 密钥环；`--id` / `--keyring` | 登录、地图、MON 命令 | 子卷 + 编排器命令 | `ceph tell mds.*`（管理） | `ceph tell osd.*`（管理） |
| `rbd` / `rados` 工具 | `ceph.conf` | 密钥环 | 登录、地图 | — | — | 直接读写镜像和对象 |
| CephFS 挂载（内核 / ceph-fuse） | `ceph.conf` 或 `mon_addr` 选项 | 密钥环或 secretfile | 登录、地图、续票据 | — | open、mkdir、rename、stat | 直接读写文件数据 |
| CSI controller 插件 | CephConnection / ConfigMap | Secret：userID + userKey | 登录、地图 | 创建 / 调整大小 / 删除子卷 | — | CSI 日志；创建 RBD 镜像 |
| CSI node 插件 + 节点的内核 | CephConnection / ConfigMap | node-stage Secret，经由 kubelet | 登录、地图、续票据 | — | 挂载 CephFS 子卷 | 文件数据；RBD 磁盘读写 |

每一行的开头都一样：先在监视器上用 CephX 登录，拿到票据和地图，然后拿着对应服务的票据直接去找 MGR、MDS 或 OSD。**数据从不经过监视器。**

## 5. CephX 登录六步

*Ceph Overview* 第 07 节。每个身份都按这六步登录，有点像先在前台领一张当天通行证，再到每道门口出示：

1. **挑身份：**`client.NAME`，来自 `--id`、挂载来源或一个 Secret。
2. **读密钥：**从密钥环或 Secret 里读。密钥本身从不在网络上传。
3. **出题和答题：**监视器出一道只有拿着密钥的人才答得出的题；答对之后，监视器查出它的 caps。
4. **认证票据：**一把会话密钥，用这个用户自己的密钥锁着。有效期 72 小时。
5. **服务票据：**每种服务一张；里面带着身份和它的 caps，用定期更换的密钥锁着。有效期 1 小时。
6. **和服务的会话：**服务打开票据，反过来证明自己是谁，并检查每一个请求。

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

新会话马上就能看到改过的 caps；已经开着的会话可能还留着旧权限。**删掉密钥并不会结束已经在跑的会话：**还要把这个用户踢出去（evict），并封掉它的地址（blocklist）。

## 6. 身份及其 caps

*Ceph Overview* 第 08 节（监视器数据库里存的 caps，有所缩短）：

| 身份 | Caps | 用途 |
|---|---|---|
| `client.admin` | 在 mon、mgr、mds、osd 上 `allow *` | 一切 |
| `client.viewer` | `mon r` · `mgr r` | 在命令行上查看状态 |
| `client.student` | `mon r` · `mds rw path=/students` · `osd rw data=labfs` | 在 Linux 机器上挂载 |
| `client.k8s-cephfs` | `mgr rw` · `mon r` · `mds rws path=/volumes/csi` · `osd` 元数据 + 数据 | CephFS CSI |
| `client.k8s-rbd` | mon 上 `profile rbd`；osd + mgr 上限定于池 `k8s-rbd` | RBD CSI |

**示例：`ceph fs authorize` 写入的 caps**（面板 ⑦）。`ceph fs authorize cephfs client.bb /filebb rw` 给每种服务各写一条规则；用 `ceph auth get client.bb` 查看：

```ini
[client.bb]
    key = AQ...
    caps mds = "allow rw fsname=cephfs path=/filebb"
    caps mon = "allow r fsname=cephfs"
    caps osd = "allow rw tag cephfs data=cephfs"
```

## 7. 以某个身份使用 ceph CLI

*Ceph Overview* 第 09 A 节。不管是查看状态还是做改动，步骤都一样：

1. 加载 `ceph.conf`（集群 ID 和监视器地址）。
2. 挑身份（默认是 `client.admin`）。
3. 在密钥环里找到它的密钥。
4. 在监视器上用 CephX 登录。
5. 把命令发给监视器、管理器或别的服务。
6. 那个服务检查 caps，或者回答 `EACCES`（拒绝访问）。

用 `ceph --id USER -s` 测试一个身份：决定允许什么的是 caps，而不是你是哪个 Linux 用户。用受限的身份挂载 CephFS（第 09 B 节）见 [[cephfs-mounting-and-permissions_zh#3. 受限挂载的步骤|III-E-11 CephFS 挂载]]。

## 8. 管理身份

*Ceph administration* 第 14 节。每个用户只给它需要的东西（**最小权限**），每台机器或每个程序一个身份。

| 命令 | 效果 |
|---|---|
| `ceph auth ls` | 每个身份，以及它的 caps 和密钥 |
| `ceph auth get client.USER` | 密钥环格式；`-o FILE` 存到文件里（然后 `chmod 600`） |
| `ceph auth get-key client.USER` | 只给密钥本身，用于 secretfile 和 CSI Secret |
| `ceph auth get-or-create client.USER mon 'profile rbd' osd 'profile rbd pool=POOL' mgr 'profile rbd pool=POOL'` | 创建（已经有了就取出来）一个只能用一个池的 RBD 用户。CSI 驱动需要的权限比这多。 |
| `ceph fs authorize FS client.USER /DIR rw` | 一个只能用一棵文件夹树的用户；`rws` 还允许做快照 |
| `ceph auth caps client.USER mon 'allow r' osd 'allow rw pool=POOL'` | **替换** 一个身份的全部 caps。想留下的每个 cap 都要再写一遍。 |
| `ceph auth rm client.USER` | 删除一个身份。新的登录马上失败，但已经在跑的会话还能继续：还要把这个用户踢出去并封掉（第 5 节） |
| `ceph config generate-minimal-conf > ceph.conf` | 给机器用的 `ceph.conf`，带集群 ID 和监视器地址；里面没有密钥 |
| `ceph orch client-keyring set client.USER label:LABEL` | cephadm 在贴着这个标签的机器上，让这个密钥环和 `ceph.conf` 保持最新 |
| `ceph --id USER -s` | 测试一个身份 |
| `ceph osd blocklist ls` | 现在被封掉的地址。用 `ceph osd blocklist rm ADDR` 解封一个 |
| `ceph config set global ms_cluster_mode secure` | 给 Ceph 服务之间的流量加密（msgr2）。用 Ceph 的机器那一侧，对应的设置是 `ms_service_mode` 和 `ms_client_mode` |
| `ceph dashboard ac-user-create USER -i pw.txt administrator` | 一个带角色的 dashboard 登录；密码从文件读取 |

## 9. 每一层都必须放行

*Ceph Overview* 第 14 节。六层都放行，请求才能成功，就像连着过六道关卡：

| # | 层 | 问题 |
|---:|---|---|
| 1 | 网络 | 机器能连到监视器的 3300 / 6789，以及其他服务的 6800–7568 吗？ |
| 2 | CephX 登录（认证） | 身份和密钥有效吗？ |
| 3 | CephX 权限（授权） | caps 允许这个请求吗？ |
| 4 | Linux 文件权限（POSIX） | 属主、权限位、ACL、大小上限、fsGroup（[[cephfs-mounting-and-permissions_zh#5. 已挂载 CephFS 上的权限\|III-E-11 权限]]） |
| 5 | Kubernetes RBAC | 谁可以读 Secret、创建 PVC？ |
| 6 | PVC / Pod 规则 | 命名空间、绑定、securityContext |

海报底部的三点说明：

- **CephX 认的是机器和程序，不是人：**同一台机器上、或用同一个 StorageClass 的所有人，共用一个身份。人怎样对应到 CephFS 上的 UID，以及为什么 CephX 密钥只能放在可信的部件里，见 [[identity-across-kubernetes-hpc-cephfs_zh#7. CephFS 与共享家目录|VI-I-03 跨 Kubernetes、HPC 与 CephFS 的身份]]。
- **CephX 不给你的数据加密；**加密靠 msgr2 的 secure 模式。
- **RWX 是 Kubernetes 的访问模式，不是 CephX 的 cap。**
