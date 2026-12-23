---
title: "III-D-03 Helm 版本兼容性"
unlisted: true
permalink: infra/helm/helm_version_compatibility_zh
---

[[helm-version-compatibility_en|III-D-03 English]] · [[infrastructure/helm/index|III-D Helm]] · [[helm-overview_zh|III-D-01 Helm 总览]]

在安装任何东西之前，先检查两件事：你连的是不是对的集群，以及 Kubernetes、kubectl、Helm、chart 和应用的版本能不能一起工作。它们是各自独立的版本号。它们不必相同，但必须 *配得上*，就像插头和插座。这一篇对应工作流程海报的步骤 ①、② 和“哪个版本号是哪个”方框。

![III-D-02 Helm 工作流程海报（英文）：步骤 ①、② 和“Which number is which”方框](helm-workflow-a3.svg)

## 1. 确认你连的是什么

```bash
kubectl config current-context     # 我将要修改的是哪个集群 / 用户 / 命名空间？
kubectl version                    # Client Version（kubectl）和 Server Version（API 服务器）
helm version                       # Helm CLI 版本（以及它编译时所用的 Kubernetes 客户端版本）
```

- Kubernetes 的 **Server Version** 是集群 API 服务器的版本。下面每一项检查都以它为准。
- 确认你当前的上下文指向你想要的那个集群。在脚本里，每次都用 `--kube-context NAME` 或 `--kubeconfig`（Helm）、`--context NAME`（kubectl）写明，而不要依赖当前恰好是哪个上下文。
- Helm 和 kubectl 是两个各自和 API 服务器打交道的程序。它们读同一个 kubeconfig 文件，但 Helm 不需要装 kubectl。
- 不加 `-n` 时，Helm 使用当前上下文的命名空间（通常是 `default`）。

## 2. 哪个版本号是哪个

海报上的“#”方框，以及这组笔记里一直用的示例值：

| 版本号 | 例子 | 在哪里看到 |
|---|---|---|
| Kubernetes | `1.35.x` | `kubectl version` → Server |
| kubectl | `1.35.x` | 和服务器相差最多 ±1 个次版本 |
| Helm CLI | `4.1.0` | `helm version` |
| Chart | `4.4.3` | `--version`、`Chart.yaml` |
| 应用 | `5.5.3` | `appVersion`（仅供参考） |
| Hub 镜像 | `k8s-hub:4.4.3` | 实际运行什么，由最终生效的 values 决定 |
| Chart API | `v2` | chart 格式 |
| 修订 | `1, 2, 3 …` | `helm history`、Secret `…vN` |

每个术语的含义见[[helm-overview_zh#3. 术语|III-D-01 术语表]]。

## 3. 兼容性规则

| 关系 | 兼容性规则 |
|---|---|
| kubectl ↔ Kubernetes | 按官方说法，kubectl 可以比 `kube-apiserver` **旧或新一个次版本**。如果集群里有好几个版本不同的 API 服务器，这个范围会变窄。最好用相同的次版本。 |
| Helm ↔ Kubernetes | Helm 能配合它编译时针对的 Kubernetes 版本 **以及之前的三个版本**（`n-3`）。对更新的版本，它不做任何保证。 |
| Helm ↔ chart | Helm 必须看得懂 chart 的格式（`apiVersion: v2` 在 Helm 3 和 4 上都能用），以及 chart 用到的模板函数。chart 没有正式的“至少需要 Helm X”字段，所以要读 chart 的文档。 |
| Chart ↔ Kubernetes | 如果集群不满足 `Chart.yaml` 里的 `kubeVersion`，Helm 在安装、升级和 template 时都会 **拒绝** 继续。模板用到的那些 Kubernetes 对象种类，也必须在你的集群里存在。 |
| Chart ↔ 应用 | chart 的默认 values 决定了运行哪些容器镜像。好几个 chart 版本可以带同一个应用版本。 |
| 配置 ↔ chart | 允许的设置、默认值和 schema 会随 chart 版本变化。读一读更新列表和升级说明，并重新检查你的 values（[[helm-values-and-rendering_zh#4. Schema 校验\|III-D-05 schema 校验]]）。 |

不要让 Helm 搭配比编译目标 *更新* 的 Kubernetes。官方对照表列出了这些范围：

| Helm | Kubernetes |
|---|---|
| **4.3.x** | 1.37–1.34 |
| **4.2.x** | 1.36–1.33 |
| **4.1.x** | 1.35–1.32 |
| **4.0.x** | 1.34–1.31 |
| 3.22.x | 1.37–1.34 |
| 3.20.x | 1.35–1.32 |

Helm 3 已经到了支持期的末尾，新项目选它之前先查一下它的状况。

下图以 JupyterHub 为例，展示能互相配合的一组版本：

```mermaid
flowchart LR
    K["Kubernetes API 服务器 1.35.x"] --- KC["kubectl 1.34–1.36"]
    K --- H["Helm 4.1.x / 4.2.x / 4.3.x"]
    K --- C["chart 4.4.3：kubeVersion >=1.28.0-0"]
    H --- C
    C --- A["JupyterHub 5.5.3（appVersion）"]
```

## 4. 实例

Kubernetes `1.35.x` 能配合 kubectl `1.34.x`、`1.35.x` 和 `1.36.x`，以及 Helm `4.1.x`、`4.2.x` 和 `4.3.x`。Helm 4.1 是针对 1.35 编译的，4.2 和 4.3 的 `n-3` 范围也还包括 1.35。Helm `4.0.x` 是针对 1.34 编译的，所以 1.35 比它支持的 *更新*。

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
- **`appVersion`** 只是给人看的信息。它 **不** 决定用哪个镜像。实际运行什么，由模板和最终 values 里的镜像设置决定。这里 hub 镜像的标签是 `4.4.3`（chart 版本），而这个镜像里装的是 JupyterHub 5.5.3。这个 chart 甚至自带了一个 `kube-scheduler` 镜像（v1.30.14）给 user-scheduler 用。这个版本是 chart 作者选的，不是你的集群定的。
- **`kubeVersion`** 是 Helm 会 **检查并强制执行** 的要求。例如 `helm template … --kube-version 1.27.9` 会失败并报错：
  `Error: chart requires kubeVersion: >=1.28.0-0 which is incompatible with Kubernetes v1.27.9`。
  末尾的 `-0` 让带额外标签的版本（比如云服务商的 `v1.30.2-gke.1587003`）也算满足要求；否则按通常的版本规则（semver），它们会被排除在外。这个要求只设了下限，所以它 **不** 保证将来的 Kubernetes 版本都能用。
- **`apiVersion: v2`** 是 chart 格式，Helm 3 和 4 都能读取。

## 6. chart 版本不是应用版本

仓库里的真实数据（`helm search repo jupyterhub/jupyterhub --versions`）表明，这两个数字各自独立变化：

| Chart 版本 | appVersion（JupyterHub） |
|---|---|
| 4.0.0 | 5.2.1 |
| 4.1.0 | 5.2.1 ← 应用相同，chart 是新的 |
| 4.2.0 | 5.3.0 |
| 4.3.0 | 5.4.0 |
| 4.4.3 | 5.5.3 |
| 4.4.5 | 5.5.5（2026-11-27 索引中的最新版） |

**Release 修订** 是第三个计数器，和前两个都没关系。它数的是 *你* 对 *你的* 安装做了多少次改动（[[helm-history-rollback-and-uninstall_zh#2. 修订历史|III-D-08 修订历史]]）。

参考：[Helm version skew](https://helm.sh/docs/topics/version_skew/)、[Kubernetes version skew policy](https://kubernetes.io/releases/version-skew-policy/)。
