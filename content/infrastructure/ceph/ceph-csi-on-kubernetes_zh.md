---
title: "III-E-14 Kubernetes 上的 Ceph CSI"
unlisted: true
permalink: ceph/ceph_csi_on_kubernetes_zh
---

[[ceph-csi-on-kubernetes_en|III-E-14 English]] · [[infrastructure/ceph/index|III-E Ceph]] · [[ceph-overview_zh|III-E-01 Ceph 总览]]

Kubernetes 在容器里运行程序（容器又组成 **Pod**），这些程序常常需要比它们活得更久的存储。**Ceph CSI** 驱动是一个插件，让 Kubernetes 在有人申请时自动创建 Ceph 存储。

应用用一个 **PVC** 来要存储（一个申请：“我要 10 GiB”）。PVC 指定一个 **StorageClass**（菜单上的一项，说明要哪种存储）。然后驱动创建一个 CephFS 子卷或一个 RBD 镜像，并把它接到 Pod 上。链条是 **PVC → StorageClass → ClientProfile + Secret → 一个 CephFS 子卷**，规则是一个 PVC = 一个子卷（或一个镜像）。

这一篇先比较 CSI 和手动挂载，然后讲：Kubernetes 和 Ceph 的各个部件怎样连起来；谁拿着哪个密码；从申请到 Pod 运行的十个步骤；StorageClass 的设置；以及两种配置方式。这一篇对应 *Ceph at a glance* 第 2 页的面板 ⑪–⑮ 和 *Ceph Overview* 海报的第 10–13 节。PV、PVC 和 StorageClass 的一般概念见 [[k8s-volumes-and-persistent-storage_zh#2. PersistentVolume、PersistentVolumeClaim 与 StorageClass|III-C-13 Kubernetes 卷]]。

![III-E-08 Ceph Overview 海报第 10–13 节（英文）：Kubernetes CSI](ceph_storage.svg)

面板 ⑪–⑮ 位于 *Ceph at a glance* PDF 的第 2 页：

![[ceph_structure.pdf|III-E-03 ceph_structure.pdf]]

## 1. 手动挂载与 Ceph CSI

面板 ⑪ 对两种方式回答同样的问题：

| | 手动挂载（[[cephfs-mounting-and-permissions_zh\|III-E-11 面板 ⑨]]） | Ceph CSI（面板 ⑫） |
|---|---|---|
| 哪个集群？ | 机器上的 `ceph.conf` | CephConnection（监视器地址） |
| 哪个 Ceph 用户？ | `client.bb` + 它的密钥环 | Secret（`userID` + `userKey`） |
| 允许做什么？ | caps，比如由 `ceph fs authorize` 生成的 | CSI 用户的 caps；必须覆盖那个子卷组 |
| 挂载什么？ | 一个 CephFS 路径，比如 `/filebb` | 一个子卷 `csi-vol-<UUID>`（面板 ⑬） |
| 谁来挂载？ | 你：`mount`、`ceph-fuse`、`/etc/fstab` | CSI 驱动，在 Pod 启动时，在工作机器（节点）上挂载 |

## 2. 对象之间如何关联

面板 ⑫：`clusterID` 说明 **在哪里**（哪个集群），Secret 说明 **是谁**（哪个 Ceph 用户），caps 说明 **允许做什么**。

```mermaid
flowchart LR
    PVC["PVC<br/>一个存储请求"] -->|storageClassName| SC["StorageClass<br/>创建卷的配方<br/>fsName: labfs"]
    SC -->|"clusterID（在哪里）"| CP["ClientProfile<br/>用哪个连接、哪个子卷组"]
    CP --> CC["CephConnection<br/>哪个 Ceph 集群（MON 地址）"]
    SC -->|"secrets（是谁）"| S["Secret<br/>userID + userKey"]
    S --> ID["Ceph 身份 + caps<br/>驱动能做什么（保存在 Ceph 中）"]
```

要点：

- **`clusterID` 就是 ClientProfile 的名字。**它不是生成出来的 ID，也不是 Ceph 用户。用 `kubectl get clientprofiles -n NAMESPACE` 查找。
- **Ceph 用户在 Secret 里**（`userID` 和 `userKey`）。
- **`…-secret-namespace` 是一个 Kubernetes 命名空间，**不是 Ceph/RADOS 命名空间；这个词在两个系统里意思不一样（[[ceph-data-placement_zh#7. 命名空间与归置组|III-E-05 面板 ⑧]]）。
- **ClientProfile 和 caps 必须对得上：**这个 Ceph 用户需要能访问 ClientProfile 里指定的子卷组。

## 3. 谁持有什么

*Ceph Overview* 第 10 节。步骤编号指第 4 节里的十个步骤：

| 位置 | 组件 | 持有或负责 |
|---|---|---|
| Kubernetes API | StorageClass | `clusterID`、池 / `fsName`、用哪些 Secret（步骤 3–5） |
| Kubernetes API | Secret | `userID` + `userKey` = CephX 登录信息 |
| Kubernetes API | CephConnection + ClientProfile | 监视器列表、子卷组（或一个 ConfigMap） |
| Kubernetes API | PVC → PV | 申请 → 真正创建出来的卷（步骤 6–7） |
| Kubernetes API | Pod | 使用 PVC，**从来看不到密钥** |
| CSI controller（一个 Deployment） | 辅助容器（边车）：provisioner、resizer、attacher、snapshotter | 读取 Secret，调用插件 |
| CSI controller（一个 Deployment） | Ceph-CSI 插件 | 用 CephX 登录 Ceph：创建、调整大小、快照、删除；在 MON 登录（4），通过 MGR 创建（5） |
| 工作节点（它的内核用 CephX 登录） | kubelet | 读取 node-stage Secret |
| 工作节点 | CSI node 插件 | 挂载或映射卷（8） |
| 工作节点 | 应用 Pod | 没有密钥，不碰 CephX；只管读写（10） |
| Ceph 集群 | MON · MGR · MDS · OSD | 登录、票据、地图 · 创建子卷 · 检查 caps 里的路径 · 数据、镜像、日志 |

所以一个 PVC 会变成：对 CephFS，是一个子卷 `/volumes/csi/csi-vol-…`，上限等于 PVC 的大小；对 RBD，是池里的一个镜像 `csi-vol-…`，和 PVC 一样大。

## 4. CSI 生命周期十步

*Ceph Overview* 第 11 节：

| # | 阶段 | 步骤 | 说明 |
|---:|---|---|---|
| 1 | 创建（controller） | Ceph 管理员 | 在监视器数据库里创建 Ceph 用户和它的 caps |
| 2 | 创建 | Kubernetes 管理员 | 把密钥放进一个 Secret，把监视器列表放进 CSI 配置 |
| 3 | 创建 | 用户创建 PVC | 它只指定一个 StorageClass |
| 4 | 创建 | Provisioner 登录 | 辅助容器读取 Secret（由 RBAC 允许）；插件用 CephX 登录 |
| 5 | 创建 | Ceph 创建卷 | 一个子卷或一个镜像；PV 和 PVC 连上（绑定） |
| 6 | 挂载（node） | 用户创建 Pod | 调度器挑一个运行着 node 插件的节点 |
| 7 | 挂载 | kubelet 调用插件 | 调用时把 node-stage Secret 交过去 |
| 8 | 挂载 | 节点登录并挂载 | CephX；MDS 检查路径，OSD 检查池 |
| 9 | 挂载 | 进入容器 | 先挂到节点上，再让它在 Pod 里可见（bind mount） |
| 10 | 挂载 | Pod 读写 | 内核直接和 MDS、OSD 通信；CSI 和监视器都不参与 |

## 5. CephFS 卷如何创建

面板 ⑬，从 PVC 到 CephFS 子卷：

1. 你创建一个 PVC，通过某个 StorageClass 申请空间，比如 10 GiB。
2. CSI 驱动读取 `clusterID`，找到 ClientProfile，它说明是哪个集群、哪个子卷组。
3. 驱动以 Secret 里的用户身份登录，在那个组里创建一个子卷 `csi-vol-<UUID>`。
4. 驱动设一个和申请大小相等的上限。
5. Kubernetes 创建一个 PV（`pvc-<UID>`），并把它和 PVC 连起来。
6. 当一个 Pod 使用这个 PVC 时，驱动把子卷挂进 Pod。

```text
labfs                       CephFS 文件系统
└── /volumes/csi/           子卷组（来自 ClientProfile）
    ├── csi-vol-1a2b…/      子卷 ← PVC "app-data"
    └── csi-vol-4d5e…/      子卷 ← PVC "logs"
```

- **一个 PVC = 一个子卷。**
- 一个 Pod 可以使用多个 PVC。
- 多个 Pod 可以共用一个 PVC（CephFS `ReadWriteMany`），这时它们共用同一个子卷。
- 删除一个 `reclaimPolicy: Delete` 的 PVC，会删掉它的子卷，数据也跟着没了。

子卷本身见 [[cephfs-structure-and-subvolumes_zh#5. 子卷、快照与配额|III-E-10 CephFS 子卷]]。

## 6. 通过 CSI 使用 CephFS 和 RBD

*Ceph Overview* 第 12 节：

| | CephFS 驱动 | RBD 驱动 |
|---|---|---|
| PVC 变成 | 组 `csi` 里一个带上限的子卷 | 池里的一个镜像 `csi-vol-…` |
| 由谁创建 | MGR volumes 模块 | CSI controller（librbd） |
| 访问模式 | RWX：多个节点共用 | RWO：一次一个节点 |
| 在节点上 | `mount -t ceph` 或 ceph-fuse | `rbd map` → `mkfs` → `mount` |
| Ceph 用户需要的 caps | `mgr rw` · 那个组上的 `mds rws` · `osd` | 一个池上的 `profile rbd` |

两个 CSI 用户 `client.k8s-cephfs` 和 `client.k8s-rbd` 见[[ceph-access-control-and-cephx_zh#6. 身份及其 caps|III-E-07 身份及其 caps]]。

## 7. StorageClass 属性

面板 ⑭，`cephfs.csi.ceph.com` 的 StorageClass 中要写什么：

| 属性 | 是否必需 | 含义 |
|---|---|---|
| *顶层字段* | | |
| `provisioner` | 是 | CSI 驱动，比如 `cephfs.csi.ceph.com` |
| `reclaimPolicy` | 可选（默认 `Delete`） | `Delete` 在删除 PVC 时把数据删掉；`Retain` 保留 |
| `allowVolumeExpansion` | 可选（默认 `false`） | 允许以后把 PVC 变大 |
| `volumeBindingMode` | 可选（默认 `Immediate`） | 卷什么时候创建 |
| `mountOptions` | 可选 | 额外的挂载选项 |
| *`parameters:` 下* | | |
| `clusterID` | 是 | ClientProfile 的名字 |
| `fsName` | 是 | CephFS 文件系统，比如 `labfs` |
| `pool` | 可选 | 指定某一个数据池 |
| `provisioner-secret-name`、`provisioner-secret-namespace` | 是 | 创建和删除卷用的用户 |
| `node-stage-secret-name`、`node-stage-secret-namespace` | 是 | 节点挂载卷时用的用户 |
| `controller-expand-secret-name`、`controller-expand-secret-namespace` | 打开扩容时 | 调整卷大小用的用户 |

Secret 相关的设置要加前缀 `csi.storage.k8s.io/`，比如 `csi.storage.k8s.io/provisioner-secret-name`。`-namespace` 设置指的是一个 Kubernetes 命名空间。

StorageClass 示例（面板 ⑫）：

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: cephfs
provisioner: cephfs.csi.ceph.com
parameters:
  clusterID: <ClientProfile name>
  fsName: labfs
  csi.storage.k8s.io/provisioner-secret-name: <secret>
  csi.storage.k8s.io/provisioner-secret-namespace: <k8s ns>
  csi.storage.k8s.io/node-stage-secret-name: <secret>
  csi.storage.k8s.io/node-stage-secret-namespace: <k8s ns>
reclaimPolicy: Delete
allowVolumeExpansion: false
```

## 8. 两种配置方式

*Ceph Overview* 第 13 节：

| 方式 | `clusterID` 如何解析 |
|---|---|
| **Operator**（Ceph-CSI 项目推荐的） | `clusterID` = ClientProfile 名字 → CephConnection → 监视器列表 |
| **Helm chart 或普通清单**（项目正在逐步淘汰） | `clusterID` = `ceph-csi-config` ConfigMap 里的一个条目，通常是集群的 FSID |

**两种千万别混用。**两种方式相同的地方是：带 `userID` + `userKey` 的 Secret，以及监视器数据库里的 caps。

## 9. 命令

面板 ⑮，Ceph 这边和 Kubernetes 那边的命令（手动挂载见 [[cephfs-mounting-and-permissions_zh#2. 可以挂载什么|III-E-11 CephFS 挂载]]）：

```bash
# Ceph：CSI 身份
ceph auth get client.csi-cephfs

# Ceph：子卷组和子卷
ceph fs subvolumegroup create labfs csi
ceph fs subvolume ls labfs --group_name csi
ceph fs subvolume info labfs SUBVOLUME --group_name csi

# Kubernetes
kubectl get clientprofiles -A
# PVC -> 它的 PV 名
kubectl get pvc PVC -o jsonpath='{.spec.volumeName}'
# PV -> CSI 属性（子卷名等）
kubectl get pv PV -o jsonpath='{.spec.csi.volumeAttributes}'
```
