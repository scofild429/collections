---
title: "III.D.06 Helm Release 标识与存储"
unlisted: true
permalink: infra/helm/helm_release_identity_and_storage_zh
---

[[helm-release-identity-and-storage_en|III.D.06 English]] · [[infrastructure/containers/helm/index|III.D.00 Helm]] · [[helm-overview_zh|III.D.01 Helm 总览]]

Release 是 chart 的一次安装，Helm 靠它的名字和命名空间再次找到它。本篇介绍什么标识一个 release、命名规则、Helm 用来保存整个 release 的 Secret，以及如何让同一个 chart 的多个 release 并存。对应工作流程海报的“Kubernetes cluster: what exists afterwards”面板。

![III.D.02 Helm 工作流程海报（英文）：Kubernetes 集群面板，包括 Helm 管理的对象、release Secret 和集群级对象](helm-workflow-a3.svg)

## 1. 什么标识一个 release

Release 名在安装时由你选定（`helm install NAME …`、`helm upgrade --install NAME …`，或 `helm install --generate-name`）。它既不来自仓库，也不来自 chart 的版本。模板中以 `.Release.Name` 引用它，许多 chart 会把它嵌入资源名和标签中（`app.kubernetes.io/instance: jhub-prod`）。

在常规的命名空间级用法中，release 由 **（集群，命名空间，release 名）** 标识。之后每次 `upgrade`、`status`、`history`、`rollback` 和 `uninstall` 都要使用完全相同的这组标识。如果忘了 `-n`，Helm 会在当前上下文的命名空间中查找并报 `release: not found`，更糟的是可能在 `default` 中装出*第二份*副本。

## 2. 命名规则

已用 Helm 4.3.2 验证：

- 最多 **53** 个字符。
- 必须匹配 `^[a-z0-9]([-a-z0-9]*[a-z0-9])?(\.[a-z0-9]([-a-z0-9]*[a-z0-9])?)*$`。也就是说：只能用小写字母、数字、`-` 和 `.`；必须以字母或数字开头和结尾；每个以点分隔的段也必须以字母或数字开头和结尾。

| 名字 | 结果 |
|---|---|
| `jhub-prod`、`jhub.prod`、`jhub--prod`、`1jhub` | 接受 |
| `Jhub`（大写）、`jhub_prod`（下划线）、`jhub-`（以 `-` 结尾）、`jhub.-prod`（段以 `-` 开头） | 拒绝 |
| 53 个 `a` / 54 个 `a` | 接受 / 拒绝 |

由于 chart 会用 release 名拼出资源名，chart 可能施加更严格的限制。z2jh 用 `<release>-user-scheduler` 命名集群级 RBAC 对象（第 5 节）。实用的约定：简短、小写、只用连字符，例如 `jupyterhub`、`jhub-prod` 或 `jhub-test`。

## 3. Helm 把 release 存在哪里

使用默认的 **Secret** 存储驱动时，每个修订在 **release 所在的命名空间**中保存为一个 Kubernetes Secret：

```text
sh.helm.release.v1.jhub-prod.v1     type: helm.sh/release.v1
│       │       │  │         └── release 修订 1（不是 chart 版本 1，也不是应用版本 1）
│       │       │  └──────────── release 名
│       │       └─────────────── 记录的存储格式版本
└───────┴─────────────────────── 固定前缀
```

这个 Secret 包含**完整的 release**，经过压缩和 base64 编码：

- chart（模板和默认值）；
- 你提供的 values；
- 完整渲染后的清单；
- hook、状态、描述和时间戳。

由此有四个后果：

- **`helm rollback` 和 `helm get` 不需要仓库。**旧 chart 就在记录里（[[helm-history-rollback-and-uninstall_zh#4. 回滚|III.D.08 回滚]]）。
- **你的 values 的保密程度取决于这个 Secret。**任何能读取 `jupyter-prod` 中 Secret 的人，都能读到你传入的每个值，包括密码和 OAuth 客户端密钥（Kubernetes Secret 的工作方式见 [[k8s-configmaps-secrets-and-downward-api_zh#3. Secret|III.C.12 Secret]]）。
- **记录不能超过 Kubernetes 对象约 1 MiB 的上限。**只有非常大的 chart 才需要注意。
- **存储后端可以更换**，用 `HELM_DRIVER`（默认 `secret`；可选 `configmap`、`sql` 和 `memory`）。同一个 release 的所有 Helm 用户必须使用同一种驱动。

```bash
kubectl get secrets -n jupyter-prod -l owner=helm     # 每个保留的修订一个 Secret
helm list -A                                          # 当前集群所有命名空间中的 release
helm status  jhub-prod -n jupyter-prod
helm history jhub-prod -n jupyter-prod
```

升级之前，务必先找到现有的 release（名字**和**命名空间）。

## 4. 同一个 chart 的多个 release

一个 Helm 客户端可以把同一个 chart 版本或不同 chart 版本，作为**各自独立的 release** 安装到同一个集群中：

```bash
# 生产
helm upgrade --install jhub-prod jupyterhub/jupyterhub \
  --namespace jupyter-prod --create-namespace \
  --version 4.4.3 --values config-prod.yaml

# 测试：chart 版本相同，配置不同
helm upgrade --install jhub-test jupyterhub/jupyterhub \
  --namespace jupyter-test --create-namespace \
  --version 4.4.3 --values config-test.yaml

# 开发：chart 版本不同
helm upgrade --install jhub-dev jupyterhub/jupyterhub \
  --namespace jupyter-dev --create-namespace \
  --version 4.2.0 --values config-dev.yaml
```

`helm list -A` 的示意输出（`UPDATED` 列已缩短）：

| NAME | NAMESPACE | REVISION | UPDATED | STATUS | CHART | APP VERSION |
|---|---|---:|---|---|---|---|
| jhub-dev | jupyter-dev | 1 | 2026-11-27 10:40 | deployed | jupyterhub-4.2.0 | 5.3.0 |
| jhub-prod | jupyter-prod | 1 | 2026-11-27 10:30 | deployed | jupyterhub-4.4.3 | 5.5.3 |
| jhub-test | jupyter-test | 1 | 2026-11-27 10:35 | deployed | jupyterhub-4.4.3 | 5.5.3 |

这个部署用了一个 Helm 客户端、一个仓库、一个 chart 名、**两个** chart 版本和**三个** release。Helm 本身只在客户端上安装一次。每个 release 有自己的修订计数器。

在 Helm 4 中，`helm list` 默认显示**所有**状态的 release（`deployed`、`failed`、`pending-*` …）。用 `--deployed`、`--failed` 或 `--pending` 过滤。Helm 3 默认只显示 deployed 和 failed 的 release。

每个 release 都有自己的 values 文件，所以可以有不同的认证、存储、资源限制、GPU 访问等设置。

## 5. 为什么每个 z2jh release 用一个命名空间

渲染后，chart 4.4.3 为其命名空间级对象使用**固定的、与 release 无关的名字**（海报上的“Helm-managed objects (helm get manifest), with fixed names”方框）：

- Deployment `hub`、`proxy` 和 `user-scheduler`
- Service `hub`、`proxy-api` 和 `proxy-public`
- PVC `hub-db-dir`（hub 数据库）
- Secret 和 ConfigMap `hub`
- NetworkPolicy `hub`、`proxy` 和 `singleuser`
- DaemonSet `continuous-image-puller`、StatefulSet `user-placeholder`、ServiceAccount、Role、PodDisruptionBudget …

所以**同一个**命名空间中的两个 z2jh release 会争夺同样的对象，第二次安装会因所有权错误而失败。**仅仅 release 名不同是不够的；要用不同的命名空间。**

其他需要检查的共享资源：

- **集群级对象。**`ClusterRole` 和 `ClusterRoleBinding` 名为 `jhub-prod-user-scheduler`，其中包含 release 名。所以两个命名空间中都叫 `jhub` 的 release 会冲突。release 名要在整个集群内唯一（`jhub-test-…`、`jhub-dev-…` 同理）。
- **外部访问。**`proxy-public` 默认是 `LoadBalancer` 类型的 Service，所以每个 release 都会申请自己的云负载均衡器或 IP（裸金属环境需要 MetalLB、NodePort 或 Ingress）。主机名和 TLS 证书也必须不同。
- **容量。**节点容量、GPU 配额、存储类，以及用户调度用到的 PriorityClass。

**不属于 release 的东西：**hub（KubeSpawner）在运行时为每个运行中的用户服务器创建 Pod `jupyter-<user>`，为每个家目录创建 PVC `claim-<user>`。它们不在清单中，所以 Helm 从不回滚它们，`helm uninstall` 也不会删除它们（[[helm-history-rollback-and-uninstall_zh#6. 卸载|III.D.08 卸载]]）。
