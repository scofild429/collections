---
title: "III.D.03 Helm 版本兼容性"
unlisted: true
permalink: infra/helm/helm_version_compatibility_zh
---

[[helm-version-compatibility_en|III.D.03 English]] · [[infrastructure/containers/helm/index|III.D.00 Helm]] · [[helm-overview_zh|III.D.01 Helm 总览]]

在安装任何东西之前，先确认你连的是正确的集群，并确认 Kubernetes、kubectl、Helm、chart 和应用的版本能相互配合。它们是各自独立的版本号，要求的是*兼容*，而不是*相同*。本篇对应工作流程海报的步骤 ①、② 和“哪个版本号是哪个”方框。

![III.D.02 Helm 工作流程海报（英文）：步骤 ①、② 和“Which number is which”方框](helm-workflow-a3.svg)

## 1. 确认你连的是什么

```bash
kubectl config current-context     # 我将要修改的是哪个集群 / 用户 / 命名空间？
kubectl version                    # Client Version（kubectl）和 Server Version（API 服务器）
helm version                       # Helm CLI 版本（以及它编译时所用的 Kubernetes 客户端版本）
```

- Kubernetes 的 **Server Version** 就是 API 服务器的版本。下面所有兼容性检查都以它为准。
- 确认当前上下文指向你想要的集群。在脚本中，用 `--kube-context NAME` 或 `--kubeconfig`（Helm）、`--context NAME`（kubectl）显式指定，而不要依赖当前恰好是什么上下文。
- Helm 和 kubectl 是 API 服务器的两个独立客户端；它们读同一个 kubeconfig，但 Helm 不需要 kubectl 可执行文件。
- 不加 `-n` 时，Helm 使用当前上下文的命名空间（通常是 `default`）。

## 2. 哪个版本号是哪个

海报上的“#”方框，以及这组笔记中通用的示例值：

| 版本号 | 例子 | 在哪里看到 |
|---|---|---|
| Kubernetes | `1.35.x` | `kubectl version` → Server |
| kubectl | `1.35.x` | 与服务器相差 ±1 个次版本 |
| Helm CLI | `4.1.0` | `helm version` |
| Chart | `4.4.3` | `--version`、`Chart.yaml` |
| 应用 | `5.5.3` | `appVersion`（仅供参考） |
| Hub 镜像 | `k8s-hub:4.4.3` | 实际运行什么由生效的 values 决定 |
| Chart API | `v2` | chart 格式 |
| 修订 | `1, 2, 3 …` | `helm history`、Secret `…vN` |

每个术语的含义见[[helm-overview_zh#3. 术语|III.D.01 术语表]]。

## 3. 兼容性规则

| 关系 | 兼容性规则 |
|---|---|
| kubectl ↔ Kubernetes | 按官方策略，kubectl 支持与 `kube-apiserver` 相差**一个次版本（更旧或更新）**以内。在 API 服务器版本不一的高可用集群中，支持范围会变窄。最好使用相同的次版本。 |
| Helm ↔ Kubernetes | Helm 兼容它编译时所针对的 Kubernetes 版本**及之前的三个版本**（`n-3`）。Helm 不保证向前兼容，所以不要拿它去连比编译目标*更新*的 Kubernetes。官方表格：**4.3.x → 1.37–1.34，4.2.x → 1.36–1.33，4.1.x → 1.35–1.32，4.0.x → 1.34–1.31**。作为对比，Helm 3：3.22.x → 1.37–1.34，3.20.x → 1.35–1.32。Helm 3 已到支持期末尾，新项目选用前请先确认它的状态。 |
| Helm ↔ chart | Helm 客户端必须理解 chart 格式（`apiVersion: v2` 适用于 Helm 3 和 4）以及 chart 用到的模板函数。chart 没有正式的“最低 Helm 版本”字段，请阅读 chart 的文档。 |
| Chart ↔ Kubernetes | `Chart.yaml` 中的 `kubeVersion` 会在安装、升级和 template 时被 Helm **强制检查**。模板用到的 Kubernetes API 也必须在你的集群中存在。 |
| Chart ↔ 应用 | chart 的默认 values 固定了容器镜像。多个 chart 版本可以包含同一个应用版本。 |
| 配置 ↔ chart | 支持的键、默认值和 schema 会随 chart 版本变化。阅读更新日志和升级说明，并重新校验你的 values（[[helm-values-and-rendering_zh#4. Schema 校验\|III.D.05 schema 校验]]）。 |

```mermaid
flowchart LR
    K["Kubernetes API 服务器 1.35.x"] --- KC["kubectl 1.34–1.36"]
    K --- H["Helm 4.1.x / 4.2.x / 4.3.x"]
    K --- C["chart 4.4.3：kubeVersion >=1.28.0-0"]
    H --- C
    C --- A["JupyterHub 5.5.3（appVersion）"]
```

## 4. 实例

Kubernetes `1.35.x` 支持 kubectl `1.34.x`、`1.35.x` 和 `1.36.x`，以及 Helm `4.1.x`、`4.2.x` 和 `4.3.x`。Helm 4.1 针对 1.35 编译，4.2/4.3 的 `n-3` 范围也覆盖 1.35。Helm `4.0.x` 针对 1.34 编译，所以 1.35 比它支持的版本*更新*。

## 5. 真实的 chart 元数据

`helm show chart jupyterhub/jupyterhub --version 4.4.3`，节选：

```yaml
apiVersion: v2
name: jupyterhub
version: 4.4.3
appVersion: 5.5.3
kubeVersion: '>=1.28.0-0'
annotations:
  artifacthub.io/images: |
    - image: quay.io/jupyterhub/k8s-hub:4.4.3          # 标签是 CHART 版本
    - image: quay.io/jupyterhub/configurable-http-proxy:5.2.0
    - image: registry.k8s.io/kube-scheduler:v1.30.14   # 供 user-scheduler 使用
    - image: traefik:v3.6.12
```

四个字段的含义：

- **`version`** 是 `--version` 选择的包版本。
- **`appVersion`** 是仅供参考的元数据，它**不**决定镜像。实际运行什么，由模板和生效 values 中的镜像设置决定。这里 hub 镜像的标签是 `4.4.3`（chart 版本），而该镜像中包含 JupyterHub 5.5.3。这个 chart 甚至自带了 `kube-scheduler` 镜像（v1.30.14）供 user-scheduler 使用；这个版本由 chart 作者选定，而不是由你的集群决定。
- **`kubeVersion`** 是 Helm 会**检查并强制执行**的约束。例如 `helm template … --kube-version 1.27.9` 会失败并报错：
  `Error: chart requires kubeVersion: >=1.28.0-0 which is incompatible with Kubernetes v1.27.9`。
  `-0` 后缀允许预发布版和厂商构建版字符串（如 `v1.30.2-gke.1587003`）满足约束；否则 semver 会把它们排除在外。这个约束只有下限，所以它**不**保证未来的 Kubernetes 版本都能用。
- **`apiVersion: v2`** 是 chart 格式，Helm 3 和 4 都能读取。

## 6. chart 版本不是应用版本

仓库中的真实数据（`helm search repo jupyterhub/jupyterhub --versions`）：

| Chart 版本 | appVersion（JupyterHub） |
|---|---|
| 4.0.0 | 5.2.1 |
| 4.1.0 | 5.2.1 ← 应用相同，chart 是新的 |
| 4.2.0 | 5.3.0 |
| 4.3.0 | 5.4.0 |
| 4.4.3 | 5.5.3 |
| 4.4.5 | 5.5.5（2026-11-27 索引中的最新版） |

**Release 修订**是第三个、毫不相关的计数器。它统计的是*你*对*你的*安装所做的变更（[[helm-history-rollback-and-uninstall_zh#2. 修订历史|III.D.08 修订历史]]）。

参考：[Helm version skew](https://helm.sh/docs/topics/version_skew/)、[Kubernetes version skew policy](https://kubernetes.io/releases/version-skew-policy/)。
