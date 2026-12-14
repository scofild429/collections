---
title: "III.E.14 Kubernetes 上的 Ceph CSI"
unlisted: true
permalink: ceph/ceph_csi_on_kubernetes_zh
---

[[ceph-csi-on-kubernetes_en|III.E.14 English]] · [[infrastructure/storage/ceph/index|III.E.00 Ceph]] · [[ceph-overview_zh|III.E.01 Ceph 总览]]

Ceph CSI 驱动让 Kubernetes 能按需创建 CephFS 和 RBD 卷：PVC 指定一个 StorageClass，驱动把它变成一个 CephFS 子卷或 RBD 镜像，并挂载到 Pod 中。链条是 **PVC → StorageClass → ClientProfile + Secret → 一个 CephFS 子卷**，规则是一个 PVC = 一个子卷（或镜像）。本篇比较 CSI 与手动挂载，说明 Kubernetes 对象与 Ceph 对象如何关联、谁持有哪个凭据、十步生命周期、StorageClass 属性以及两种配置方式。对应 *Ceph at a glance* 第 2 页的面板 ⑪–⑮ 和 *Ceph Overview* 海报的第 10–13 节。PV、PVC 和 StorageClass 的一般概念见 [[k8s-volumes-and-persistent-storage_zh#2. PersistentVolume、PersistentVolumeClaim 与 StorageClass|III.C.13 Kubernetes 卷]]。

![III.E.08 Ceph Overview 海报第 10–13 节（英文）：Kubernetes CSI](ceph_storage.svg)

面板 ⑪–⑮ 位于 *Ceph at a glance* PDF 的第 2 页：

![[ceph_structure.pdf|III.E.03 ceph_structure.pdf]]

## 1. 手动挂载与 Ceph CSI

面板 ⑪ 在两种场景下回答同样的问题：

| | 手动挂载（[[cephfs-mounting-and-permissions_zh\|III.E.11 面板 ⑨]]） | Ceph CSI（面板 ⑫） |
|---|---|---|
| 哪个集群？ | 客户端上的 `ceph.conf` | CephConnection（MON 地址） |
| 哪个 Ceph 用户？ | `client.bb` + 它的密钥环 | Secret（`userID` + `userKey`） |
| 允许做什么？ | caps，例如由 `ceph fs authorize` 生成 | CSI 身份的 caps；必须覆盖该子卷组 |
| 挂载什么？ | 一个 CephFS 路径，例如 `/filebb` | 一个子卷 `csi-vol-<UUID>`（面板 ⑬） |
| 谁来挂载？ | 你：`mount`、`ceph-fuse`、`/etc/fstab` | CSI 驱动，在 Pod 启动时于节点上挂载 |

## 2. 对象之间如何关联

面板 ⑫：`clusterID` 说明**在哪里**，Secret 说明**是谁**，caps 说明**允许做什么**。

```mermaid
flowchart LR
    PVC["PVC<br/>一个存储请求"] -->|storageClassName| SC["StorageClass<br/>创建卷的配方<br/>fsName: labfs"]
    SC -->|"clusterID（在哪里）"| CP["ClientProfile<br/>用哪个连接、哪个子卷组"]
    CP --> CC["CephConnection<br/>哪个 Ceph 集群（MON 地址）"]
    SC -->|"secrets（是谁）"| S["Secret<br/>userID + userKey"]
    S --> ID["Ceph 身份 + caps<br/>驱动能做什么（保存在 Ceph 中）"]
```

要点：

- **`clusterID` = ClientProfile 的名字。**它不是生成的 ID，也不是 Ceph 用户。用 `kubectl get clientprofiles -n NAMESPACE` 查看。
- **Ceph 用户在 Secret 中**（`userID` 和 `userKey`）。
- **`…-secret-namespace` 是 Kubernetes 命名空间，**不是 Ceph/RADOS 命名空间（[[ceph-data-placement_zh#7. 命名空间与归置组|III.E.05 面板 ⑧]]）。
- **ClientProfile 与 caps 必须匹配：**该身份需要能访问 ClientProfile 中指定的子卷组。

## 3. 谁持有什么

*Ceph Overview* 第 10 节（圆圈中的数字是第 4 节生命周期中的步骤）：

| 位置 | 组件 | 持有或负责 |
|---|---|---|
| Kubernetes API | StorageClass | `clusterID`、池 / `fsName`、Secret 引用（步骤 3–5） |
| Kubernetes API | Secret | `userID` + `userKey` = CephX 凭据 |
| Kubernetes API | CephConnection + ClientProfile | MON 列表、子卷组（或一个 ConfigMap） |
| Kubernetes API | PVC → PV | 请求 → 供给的卷（步骤 6–7） |
| Kubernetes API | Pod | 使用 PVC，**从不接触密钥** |
| CSI controller（Deployment） | Sidecar：provisioner、resizer、attacher、snapshotter | 读取 Secret，调用插件 |
| CSI controller（Deployment） | Ceph-CSI 插件 | CephX 客户端：创建、调整大小、快照、删除；在 MON 登录（4），通过 MGR 创建（5） |
| 工作节点（其内核是 CephX 客户端） | kubelet | 读取 node-stage Secret |
| 工作节点 | CSI node 插件 | 挂载 / 映射（8） |
| 工作节点 | 应用 Pod | 没有密钥，不做 CephX；进行 I/O（10） |
| Ceph 集群 | MON · MGR · MDS · OSD | 登录、票据、映射 · 创建子卷 · 检查路径 caps · 数据、镜像、日志 |

一个 PVC 会变成：对于 CephFS，是子卷 `/volumes/csi/csi-vol-…`，配额 = PVC 大小；对于 RBD，是池中的镜像 `csi-vol-…`，镜像大小 = PVC 大小。

## 4. CSI 生命周期十步

*Ceph Overview* 第 11 节：

| # | 阶段 | 步骤 | 说明 |
|---:|---|---|---|
| 1 | 供给（controller） | Ceph 管理员 | 在 MON 数据库中创建身份 + caps |
| 2 | 供给 | Kubernetes 管理员 | 密钥 → Secret；MON 列表 → CSI 配置 |
| 3 | 供给 | 用户创建 PVC | 它只指定一个 StorageClass |
| 4 | 供给 | Provisioner 登录 | sidecar 读取 Secret（RBAC）；插件做 CephX |
| 5 | 供给 | Ceph 创建卷 | 子卷或镜像；PV 与 PVC 绑定 |
| 6 | 挂载（node） | 用户创建 Pod | 调度器选择一个运行着 node 插件的节点 |
| 7 | 挂载 | kubelet 调用插件 | 调用时传入 node-stage Secret |
| 8 | 挂载 | 节点登录并挂载 | CephX；MDS 检查路径，OSD 检查池 |
| 9 | 挂载 | 进入容器 | 先在主机上 stage，再 bind mount 进 Pod |
| 10 | 挂载 | Pod I/O | 内核 ↔ MDS + OSD 直接通信；不经过 CSI，也不经过 MON |

## 5. CephFS 卷如何创建

面板 ⑬，从 PVC 到 CephFS 子卷：

1. 你创建一个 PVC，例如向 StorageClass 请求 10 GiB。
2. CSI 驱动读取 `clusterID`，找到 ClientProfile，从中得到集群和子卷组。
3. 驱动用 Secret 中的身份，在该组中创建子卷 `csi-vol-<UUID>`。
4. 驱动设置与请求大小相等的配额。
5. Kubernetes 创建一个 PV（`pvc-<UID>`）并把它绑定到 PVC。
6. 当 Pod 使用这个 PVC 时，驱动把子卷挂载到 Pod 中。

```text
labfs                       CephFS 文件系统
└── /volumes/csi/           子卷组（来自 ClientProfile）
    ├── csi-vol-1a2b…/      子卷 ← PVC "app-data"
    └── csi-vol-4d5e…/      子卷 ← PVC "logs"
```

- **一个 PVC = 一个子卷。**
- 一个 Pod 可以使用多个 PVC。
- 多个 Pod 可以共享一个 PVC（CephFS `ReadWriteMany`），从而共享同一个子卷。
- 删除 `reclaimPolicy: Delete` 的 PVC 会删除它的子卷。

子卷本身见 [[cephfs-structure-and-subvolumes_zh#5. 子卷、快照与配额|III.E.10 CephFS 子卷]]。

## 6. 通过 CSI 使用 CephFS 和 RBD

*Ceph Overview* 第 12 节：

| | CephFS 驱动 | RBD 驱动 |
|---|---|---|
| PVC 变成 | 组 `csi` 中带配额的子卷 | 池中的镜像 `csi-vol-…` |
| 由谁创建 | MGR volumes 模块 | CSI controller（librbd） |
| 访问模式 | RWX：多个节点共享 | RWO：一次一个节点 |
| 在节点上 | `mount -t ceph` 或 ceph-fuse | `rbd map` → `mkfs` → `mount` |
| 身份的 caps | `mgr rw` · 该组上的 `mds rws` · `osd` | 一个池上的 `profile rbd` |

两个 CSI 身份 `client.k8s-cephfs` 和 `client.k8s-rbd` 见[[ceph-access-control-and-cephx_zh#6. 身份及其 caps|III.E.07 身份及其 caps]]。

## 7. StorageClass 属性

面板 ⑭，`cephfs.csi.ceph.com` 的 StorageClass 中要写什么：

| 属性 | 是否必需 | 含义 |
|---|---|---|
| *顶层字段* | | |
| `provisioner` | 是 | CSI 驱动，例如 `cephfs.csi.ceph.com` |
| `reclaimPolicy` | 可选（默认 `Delete`） | `Delete` 在删除 PVC 时删除数据；`Retain` 保留数据 |
| `allowVolumeExpansion` | 可选（默认 `false`） | 允许扩大 PVC |
| `volumeBindingMode` | 可选（默认 `Immediate`） | 何时创建卷 |
| `mountOptions` | 可选 | 额外的挂载选项 |
| *`parameters:` 下* | | |
| `clusterID` | 是 | ClientProfile 的名字 |
| `fsName` | 是 | CephFS 文件系统，例如 `labfs` |
| `pool` | 可选 | 指定一个数据池 |
| `provisioner-secret-name`、`provisioner-secret-namespace` | 是 | 用于创建和删除卷的身份 |
| `node-stage-secret-name`、`node-stage-secret-namespace` | 是 | 在节点上用于挂载卷的身份 |
| `controller-expand-secret-name`、`controller-expand-secret-namespace` | 开启扩容时 | 用于调整卷大小的身份 |

Secret 相关的键要加前缀 `csi.storage.k8s.io/`，例如 `csi.storage.k8s.io/provisioner-secret-name`。`-namespace` 键指的是 Kubernetes 命名空间。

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
| **Operator**（上游推荐） | `clusterID` = ClientProfile 名字 → CephConnection → MON 列表 |
| **Helm chart 或原始清单**（上游已弃用） | `clusterID` = `ceph-csi-config` ConfigMap 中的一个条目，按惯例是 FSID |

**不要混用。**两种方式相同的部分：Secret `userID` + `userKey`；caps 保存在 MON 数据库中。

## 9. 命令

面板 ⑮，集群端和 Kubernetes 端（客户端挂载见 [[cephfs-mounting-and-permissions_zh#2. 可以挂载什么|III.E.11 CephFS 挂载]]）：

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
