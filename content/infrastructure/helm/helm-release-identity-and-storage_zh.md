---
title: "III-D-06 Release 标识"
unlisted: true
permalink: infra/helm/helm_release_identity_and_storage_zh
---

[[helm-release-identity-and-storage_en|III-D-06 English]] · [[infrastructure/helm/index|III-D Helm]] · [[helm-overview_zh|III-D-01 Helm 总览]]

一个 **release** 是 chart 的一次安装。同一个 chart 你可以装好几次，Helm 靠名字和命名空间把这几份区分开。这一篇讲什么标识一个 release、给它起名的规则、Helm 保存它完整记录的那个 Secret，以及怎样让同一个 chart 的几个 release 并排运行。这一篇对应工作流程海报的“Kubernetes cluster: what exists afterwards”面板。

![III-D-02 Helm 工作流程海报（英文）：Kubernetes 集群面板，包括 Helm 管理的对象、release Secret 和集群级对象](helm-workflow-a3.svg)

## 1. 什么标识一个 release

release 名是你安装时自己选的（`helm install NAME …`、`helm upgrade --install NAME …`，或者 `helm install --generate-name`）。它既不来自仓库，也不来自 chart 版本。模板通过 `.Release.Name` 读到它，很多 chart 会把它拼进对象名和标签里（`app.kubernetes.io/instance: jhub-prod`）。

平常，一个 release 由三样东西标识：**（集群，命名空间，release 名）**。之后每次 `upgrade`、`status`、`history`、`rollback` 和 `uninstall`，都要用完全相同的这三样。如果你忘了 `-n`，Helm 会去你当前上下文的命名空间里找，然后说 `release: not found`；更糟的是，可能在 `default` 里装出 *第二份*。

## 2. 命名规则

已用 Helm 4.3.2 检查过：

- 最多 **53** 个字符。
- 必须匹配 `^[a-z0-9]([-a-z0-9]*[a-z0-9])?(\.[a-z0-9]([-a-z0-9]*[a-z0-9])?)*$`。也就是说：只能用小写字母、数字、`-` 和 `.`；必须以字母或数字开头和结尾；每个以点分隔的段也必须以字母或数字开头和结尾。

| 名字 | 结果 |
|---|---|
| `jhub-prod`、`jhub.prod`、`jhub--prod`、`1jhub` | 接受 |
| `Jhub`（大写）、`jhub_prod`（下划线）、`jhub-`（以 `-` 结尾）、`jhub.-prod`（段以 `-` 开头） | 拒绝 |
| 53 个 `a` / 54 个 `a` | 接受 / 拒绝 |

chart 可能更严格，因为它会用 release 名拼出对象名。z2jh 用 `<release>-user-scheduler` 来命名一些作用于整个集群的权限（RBAC）对象（第 5 节）。好习惯是起简短、小写、只用连字符的名字，比如 `jupyterhub`、`jhub-prod` 或 `jhub-test`。

## 3. Helm 把 release 存在哪里

默认情况下，Helm 把每个修订保存为 **release 所在命名空间** 里的一个 Kubernetes **Secret**：

```text
sh.helm.release.v1.jhub-prod.v1     type: helm.sh/release.v1
│       │       │  │         └── release 修订 1（不是 chart 版本 1，也不是应用版本 1）
│       │       │  └──────────── release 名
│       │       └─────────────── 记录的存储格式版本
└───────┴─────────────────────── 固定前缀
```

这个 Secret 装着 **整个 release**，经过压缩和 Base64 编码：

- chart（模板和默认值）；
- 你给的 values；
- 最终填好的 Kubernetes 文件；
- hook、状态、描述和时间戳。

由此可以得出四点：

- **`helm rollback` 和 `helm get` 不需要仓库。**旧 chart 就在记录里（[[helm-history-rollback-and-uninstall_zh#4. 回滚|III-D-08 回滚]]）。
- **你的 values 只和这个 Secret 一样私密。**任何能读 `jupyter-prod` 里 Secret 的人，都能读到你给的每个值，包括密码和 OAuth 密钥（Kubernetes Secret 怎样工作见 [[k8s-configmaps-secrets-and-downward-api_zh#3. Secret|III-C-12 Secret]]）。
- **记录不能超过 Kubernetes 对象大约 1 MiB 的上限。**只有非常大的 chart 才需要在意。
- **你也可以用 `HELM_DRIVER` 把它存到别处**（默认是 `secret`；还可以选 `configmap`、`sql` 和 `memory`）。管理同一个 release 的每个人都必须用同一种。

```bash
kubectl get secrets -n jupyter-prod -l owner=helm     # 每个保留的修订一个 Secret
helm list -A                                          # 当前集群所有命名空间中的 release
helm status  jhub-prod -n jupyter-prod
helm history jhub-prod -n jupyter-prod
```

升级之前，一定要先查到现有的 release（名字 **和** 命名空间）。

## 4. 同一个 chart 的多个 release

从一台电脑上，你可以把同一个 chart 版本或不同的 chart 版本，作为 **各自独立的 release** 装进同一个集群：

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

`helm list -A` 的示例输出（`UPDATED` 列已缩短）：

| NAME | NAMESPACE | REVISION | UPDATED | STATUS | CHART | APP VERSION |
|---|---|---:|---|---|---|---|
| jhub-dev | jupyter-dev | 1 | 2026-11-27 10:40 | deployed | jupyterhub-4.2.0 | 5.3.0 |
| jhub-prod | jupyter-prod | 1 | 2026-11-27 10:30 | deployed | jupyterhub-4.4.3 | 5.5.3 |
| jhub-test | jupyter-test | 1 | 2026-11-27 10:35 | deployed | jupyterhub-4.4.3 | 5.5.3 |

这是一个 Helm 程序、一个仓库、一个 chart 名、**两个** chart 版本和 **三个** release。Helm 本身只在你的电脑上装一次。每个 release 的修订号各自计数。

在 Helm 4 里，`helm list` 默认显示 **所有** 状态的 release（`deployed`、`failed`、`pending-*` …）。用 `--deployed`、`--failed` 或 `--pending` 缩小范围。Helm 3 默认只显示 deployed 和 failed 的 release。

每个 release 都可以有自己的登录方式、存储、CPU 和内存上限、GPU 访问等等，因为每个都有自己的 values 文件。

## 5. 为什么每个 z2jh release 用一个命名空间

chart 4.4.3 给它的大多数对象起的是 **固定的、不含 release 名的名字**（海报上的“Helm-managed objects (helm get manifest), with fixed names”方框）：

- Deployment `hub`、`proxy` 和 `user-scheduler`
- Service `hub`、`proxy-api` 和 `proxy-public`
- PVC `hub-db-dir`（hub 数据库）
- Secret 和 ConfigMap `hub`
- NetworkPolicy `hub`、`proxy` 和 `singleuser`
- DaemonSet `continuous-image-puller`、StatefulSet `user-placeholder`、ServiceAccount、Role、PodDisruptionBudget …

所以 **同一个** 命名空间里的两个 z2jh release 会抢同样的对象，第二次安装会因为所有权错误而失败。**光是 release 名不同还不够；要用不同的命名空间。**

其他要检查的共用东西：

- **属于整个集群的对象。**`ClusterRole` 和 `ClusterRoleBinding` 叫 `jhub-prod-user-scheduler`，里面带着 release 名。所以两个都叫 `jhub` 的 release，即使在不同的命名空间里，也会冲突。给每个 release 起一个在整个集群里都独一无二的名字（`jhub-test-…`、`jhub-dev-…` 同理）。
- **从外面访问。**`proxy-public` 默认是 `LoadBalancer` 类型的 Service，所以每个 release 都会要一个自己的云负载均衡器或 IP 地址（在你自己的硬件上需要 MetalLB、NodePort 或 Ingress）。每个都需要自己的主机名和 TLS 证书。
- **容量。**几个 release 要共用机器容量、GPU 配额、存储类，以及用户调度用到的 PriorityClass。

**不属于 release 的东西：**运行过程中，hub（KubeSpawner）会为每个用户的服务器创建一个 Pod `jupyter-<user>`，为每个家目录创建一个 PVC `claim-<user>`。它们不在 Helm 的记录里，所以 Helm 从不回滚它们，`helm uninstall` 也不会删它们（[[helm-history-rollback-and-uninstall_zh#6. 卸载|III-D-08 卸载]]）。
