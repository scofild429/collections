---
title: "III.D.01 Helm 总览"
unlisted: true
permalink: infra/helm/helm_overview_zh
---

[[helm-overview_en|III.D.01 English]] · [[infrastructure/containers/helm/index|III.D.00 Helm]]

Helm 是 Kubernetes 的包管理器。这组笔记以 JupyterHub（[Zero to JupyterHub](https://z2jh.jupyter.org)，简称“z2jh”）为贯穿全篇的例子，讲解 chart、仓库、values 和 release：chart `jupyterhub/jupyterhub` 4.4.3，release `jhub-prod`，命名空间 `jupyter-prod`。本篇给出全局图景、术语、工作流程海报的导览、命令速查以及本材料如何核对；每个步骤各有一篇笔记。chart 渲染出的 Kubernetes 对象（Pod、Deployment、Service、卷）在 [[kubernetes-and-docker-overview_zh|III.C.01 Kubernetes 与 Docker 笔记]]中讲解。

![III.D.02 Helm 工作流程（A3，英文）：从 chart 仓库到运行中的 Kubernetes release](helm-workflow-a3.svg)

## 1. Helm 做什么

Helm 做四件事：

1. 从仓库获取应用包（**chart**）。
2. 把 chart 的默认 values 与你的配置合并。
3. 把模板渲染成 Kubernetes 清单，并发送给 Kubernetes API 服务器。
4. 在集群中保存一条 **release 记录**，以便之后升级、查看、回滚和卸载。

chart 的一个已安装实例称为 **Helm release**。

```text
远程 chart 仓库（https://hub.jupyter.org/helm-chart/）
  ├── index.yaml                      ← chart 及其版本的列表
  └── chart jupyterhub
      ├── 4.2.0  (JupyterHub 5.3.0)
      └── 4.4.3  (JupyterHub 5.5.3)
                  │  helm repo add / update（把 index.yaml 下载到本地缓存）
                  ▼
你的工作站：Helm CLI + kubeconfig + config-prod.yaml
   选定的 chart 版本 + 你的 values
                  │  合并 → 校验 → 渲染模板
                  ▼
        渲染出的 Kubernetes 清单
                  │  HTTPS（kubeconfig 中的凭据）
                  ▼
        Kubernetes API 服务器  ◄──── kubectl（独立的客户端）
                  │
        Kubernetes 集群
        ├── 命名空间 jupyter-prod：release jhub-prod（+ release Secret sh.helm.release.v1.jhub-prod.vN）
        └── 命名空间 jupyter-test：release jhub-test
```

Helm 和 kubectl 是 Kubernetes API 的两个**相互独立的客户端**。它们通常读取同一个 kubeconfig（`$KUBECONFIG` 或 `~/.kube/config`；上下文见 [[k8s-contexts-namespaces-and-pods_zh#1. 上下文与命名空间|III.C.02 上下文与命名空间]]），但 Helm 不需要 `kubectl` 可执行文件，它有自己的 Kubernetes 客户端库。Helm 可以运行在笔记本、管理节点或 CI/自动化主机上，只要这台机器能访问目标集群的网络，并有相应的 RBAC 权限。

Helm **没有服务器端组件**（Helm 2 的“Tiller”已经取消）。所有逻辑都在 CLI 中运行，所有状态都以 release Secret 的形式保存在集群中。

## 2. 工作流程海报

海报从左到右、从上到下阅读。步骤 1–6 在你的工作站上准备（此时集群中还没有安装任何东西），步骤 7 部署，步骤 8–10 是运维。颜色：蓝 = 你的工作站（Helm CLI），橙 = chart 仓库（远程），绿 = Kubernetes 集群，紫 = Helm release 记录，虚线 = 不由 Helm 管理，红 = 失败路径。

| 海报步骤 | 展示内容 | 详见 |
|---|---|---|
| ① 选对集群 | `kubectl config current-context`、`kubectl version`、`helm version` | [[helm-version-compatibility_zh#1. 确认你连的是什么\|III.D.03 版本兼容性]] |
| ② 检查兼容性 | kubectl、Helm、chart 与 Kubernetes 的规则 | [[helm-version-compatibility_zh#3. 兼容性规则\|III.D.03 版本兼容性]] |
| ③ 注册仓库 | `helm repo add`，别名与 URL | [[helm-repositories-and-charts_zh#3. 注册和刷新仓库\|III.D.04 仓库与 chart]] |
| ④ 查找并查看版本 | `helm search repo`、`helm show`、`helm pull` | [[helm-repositories-and-charts_zh#5. 查找 chart 版本\|III.D.04 仓库与 chart]] |
| ⑤ 只写你的覆盖值 | `config-prod.yaml`，values 优先级 | [[helm-values-and-rendering_zh#2. values 优先级\|III.D.05 Values 与渲染]] |
| ⑥ 渲染与试运行 | `helm template`、`--dry-run=server` | [[helm-values-and-rendering_zh#6. 用 helm template 离线渲染\|III.D.05 Values 与渲染]] |
| ⑦ 及 ⓐ–ⓗ `helm upgrade --install` | 安装路径与升级路径，Helm 做了什么 | [[helm-install-and-upgrade_zh\|III.D.07 安装与升级]] |
| Kubernetes 集群 | Helm 管理的对象、release Secret、集群级对象 | [[helm-release-identity-and-storage_zh\|III.D.06 Release 标识与存储]] |
| ⑧ 验证 | `helm list`、`helm status`、`kubectl get` | [[helm-install-and-upgrade_zh#5. 验证安装\|III.D.07 安装与升级]] |
| ⑨ 升级、历史与回滚 | 修订 1–5 | [[helm-history-rollback-and-uninstall_zh\|III.D.08 历史、回滚与卸载]] |
| ⑩ 卸载 | 删除什么，保留什么 | [[helm-history-rollback-and-uninstall_zh#6. 卸载\|III.D.08 历史、回滚与卸载]] |
| # 哪个版本号是哪个 | Kubernetes、kubectl、Helm、chart、应用、镜像、chart API、修订 | [[helm-version-compatibility_zh#2. 哪个版本号是哪个\|III.D.03 版本兼容性]] |

## 3. 术语

| 概念 | 例子 | 含义 |
|---|---|---|
| Kubernetes | `1.35.0` | 运行和管理容器化工作负载的平台。它的版本就是 API 服务器的版本。 |
| kubectl | `1.35.x` | 直接管理 Kubernetes 资源的命令行工具 |
| Helm | `4.1.0` | 包管理器和 release 管理命令行工具 |
| kubeconfig 上下文 | `prod-cluster` | 客户端连接哪个集群、用哪个用户、默认哪个命名空间 |
| 仓库 URL | `https://hub.jupyter.org/helm-chart/` | 提供 `index.yaml` 和 chart 包的远程地址 |
| 仓库别名 | `jupyterhub` | 你用 `helm repo add` 自己起的本地名字 |
| Chart 名 | `jupyterhub` | chart 作者定义的包名（`Chart.yaml` 中的 `name:`） |
| Chart 引用 | `jupyterhub/jupyterhub` | `别名/CHART`，命令借此指向已注册仓库中的 chart |
| Chart 版本 | `4.4.3` | 部署包的版本（`Chart.yaml` 中的 `version:`），用 `--version` 选择 |
| 应用版本 | `5.5.3` | chart 声称包含的应用版本（`appVersion:`；仅供参考） |
| Chart API 版本 | `v2` | chart 格式（`Chart.yaml` 中的 `apiVersion:`）；既不是 Kubernetes API 版本，也不是 Helm CLI 版本 |
| Values | `values.yaml`、`config-prod.yaml` | 输入模板的配置：chart 默认值加上你的覆盖值 |
| Release 名 | `jhub-prod` | 一个已安装 chart 实例的标识（`.Release.Name`） |
| 命名空间 | `jupyter-prod` | 存放 release 记录和命名空间级资源的 Kubernetes 命名空间 |
| Release 修订 | `1`、`2`、`3` | 对该 release 的一次变更（安装、升级或回滚）的序号 |
| 修订状态 | `deployed`、`superseded`、`failed`、`pending-upgrade` | 修订的状态；通常恰好有一个修订是 `deployed` |
| Values 文件 | `config-prod.yaml` | 你这次部署特有的配置（只写覆盖值） |

**Helm release 既不是 Helm 的版本，也不是 chart 的版本。**它是由 Helm 管理的一次*安装*，由*（集群，命名空间，release 名）*标识（[[helm-release-identity-and-storage_zh#1. 什么标识一个 release|III.D.06 release 标识]]）。

## 4. 阅读顺序

1. [[helm-version-compatibility_zh|III.D.03 版本兼容性]]：选对集群，挑选能协同工作的版本（步骤 1–2）。
2. [[helm-repositories-and-charts_zh|III.D.04 仓库与 chart]]：chart 从哪里来，里面有什么（步骤 3–4）。
3. [[helm-values-and-rendering_zh|III.D.05 Values 与渲染]]：你的配置，以及在安装任何东西之前检查它（步骤 5–6）。
4. [[helm-release-identity-and-storage_zh|III.D.06 Release 标识与存储]]：release 是什么，怎样命名，Helm 把它存在哪里。
5. [[helm-install-and-upgrade_zh|III.D.07 安装与升级]]：`helm upgrade --install`，每个参数和每个内部步骤（步骤 7–8）。
6. [[helm-history-rollback-and-uninstall_zh|III.D.08 历史、回滚与卸载]]：之后如何运维一个 release（步骤 9–10）。
7. [[helm-automation-with-ansible_zh|III.D.09 用 Ansible 自动化]]：把上述一切固定在 playbook 中。

一个更小的完整示例（在本地 kind 集群上部署 Milvus）见 [[k8s-milvus-on-kind-with-helm_zh|I.H.03 用 Helm 在 kind 上部署 Milvus]]。最后一篇用到的 Ansible 本身，见 [[ansible-overview_zh|III.A.01 Ansible 笔记]]。

## 5. 命令速查

| 命令 | 用途 | 详见 |
|---|---|---|
| `helm version` | 显示 Helm CLI 版本（以及它编译时所用的 Kubernetes 客户端版本） | [[helm-version-compatibility_zh\|III.D.03 版本]] |
| `kubectl version` | 显示 kubectl（Client）和 Kubernetes API 服务器（Server）的版本 | [[helm-version-compatibility_zh\|III.D.03 版本]] |
| `kubectl config current-context` | 显示命令将指向哪个集群、用户、命名空间 | [[helm-version-compatibility_zh\|III.D.03 版本]] |
| `helm repo add ALIAS URL` | 注册传统 chart 仓库并下载其索引 | [[helm-repositories-and-charts_zh\|III.D.04 Chart]] |
| `helm repo list` | 列出已注册的仓库 | [[helm-repositories-and-charts_zh\|III.D.04 Chart]] |
| `helm repo update [ALIAS]` | 刷新缓存的仓库索引 | [[helm-repositories-and-charts_zh\|III.D.04 Chart]] |
| `helm repo remove ALIAS` | 取消注册仓库（不影响已安装的 release） | [[helm-repositories-and-charts_zh\|III.D.04 Chart]] |
| `helm search repo KEYWORD` | 在缓存的索引中搜索 chart | [[helm-repositories-and-charts_zh\|III.D.04 Chart]] |
| `helm search repo ALIAS/CHART --versions` | 列出所有可用的 chart 版本（加 `--devel` 包括预发布版） | [[helm-repositories-and-charts_zh\|III.D.04 Chart]] |
| `helm show chart CHART --version V` | 显示 `Chart.yaml` 元数据 | [[helm-repositories-and-charts_zh\|III.D.04 Chart]] |
| `helm show values CHART --version V` | 显示默认 values | [[helm-repositories-and-charts_zh\|III.D.04 Chart]] |
| `helm show readme CHART --version V` | 显示 chart 的 README | [[helm-repositories-and-charts_zh\|III.D.04 Chart]] |
| `helm pull CHART --version V --untar` | 下载（并解包）chart 包 | [[helm-repositories-and-charts_zh\|III.D.04 Chart]] |
| `helm template RELEASE CHART -n NS --version V -f FILE` | 在本地渲染清单（不连接集群） | [[helm-values-and-rendering_zh\|III.D.05 Values]] |
| `helm install RELEASE CHART -n NS` | 创建 release（已存在则失败） | [[helm-install-and-upgrade_zh\|III.D.07 安装]] |
| `helm upgrade RELEASE CHART -n NS` | 为已有 release 生成新修订 | [[helm-install-and-upgrade_zh\|III.D.07 安装]] |
| `helm upgrade --install RELEASE CHART -n NS` | 升级；不存在则安装（幂等） | [[helm-install-and-upgrade_zh\|III.D.07 安装]] |
| `helm upgrade --install … --dry-run=server` | 由 API 服务器验证，不做任何修改 | [[helm-values-and-rendering_zh\|III.D.05 Values]] |
| `helm list -A` | 列出当前集群所有命名空间中的 release | [[helm-release-identity-and-storage_zh\|III.D.06 Release]] |
| `helm status RELEASE -n NS` | 显示 release 状态和说明 | [[helm-install-and-upgrade_zh\|III.D.07 安装]] |
| `helm get values RELEASE -n NS [--all] [--revision N]` | 显示用户提供的 values（`--all`：计算后的全部 values） | [[helm-history-rollback-and-uninstall_zh\|III.D.08 历史]] |
| `helm get manifest RELEASE -n NS` | 显示 Helm 应用过的清单 | [[helm-history-rollback-and-uninstall_zh\|III.D.08 历史]] |
| `helm get notes RELEASE -n NS` | 显示渲染后的 NOTES.txt | [[helm-install-and-upgrade_zh\|III.D.07 安装]] |
| `helm get all RELEASE -n NS` | 一起显示 values、清单、hook 和说明 | [[helm-history-rollback-and-uninstall_zh\|III.D.08 历史]] |
| `helm history RELEASE -n NS` | 显示 release 的各个修订及其状态 | [[helm-history-rollback-and-uninstall_zh\|III.D.08 历史]] |
| `helm rollback RELEASE [REVISION] -n NS` | 回滚（会创建一个新修订） | [[helm-history-rollback-and-uninstall_zh\|III.D.08 历史]] |
| `helm uninstall RELEASE -n NS [--keep-history]` | 卸载 release | [[helm-history-rollback-and-uninstall_zh\|III.D.08 历史]] |
| `kubectl get secrets -n NS -l owner=helm` | 查看 Helm 保存的 release 记录 | [[helm-release-identity-and-storage_zh\|III.D.06 Release]] |

## 6. 小结

```text
Repository        = 可用 chart 包的集合（index.yaml + .tgz）
Repository alias  = 你在本地给仓库 URL 起的别名
Chart             = 应用的部署蓝图（模板 + 默认 values）
Chart version     = 蓝图的版本（--version 4.4.3）
App version       = 蓝图声称交付的应用版本（appVersion 5.5.3，仅供参考）
Values            = chart 默认值 + 你的覆盖值（-f config-prod.yaml）
Helm              = 渲染、应用并记录蓝图的客户端工具
Release           = 蓝图在一个命名空间中的一个已安装实例
Release name      = 这次安装的持久标识（jhub-prod）
Release revision  = 这次安装的变更历史（1, 2, 3 …）
Release record    = release 命名空间中的 Secret sh.helm.release.v1.RELEASE.vREVISION
Kubernetes        = 渲染出的资源所运行的平台
kubectl           = 直接管理 Kubernetes 资源的独立工具
```

**仓库 → chart → chart 版本 + 你的 values → `helm upgrade --install` → Helm release（修订 N）→ Kubernetes 资源。**

```mermaid
flowchart LR
    R["仓库"] --> C["Chart"] --> V["Chart 版本 + 你的 values"] --> U["helm upgrade --install"] --> REL["Helm release（修订 N）"] --> K["Kubernetes 资源"]
```

示例中的版本号仅作说明。它们都已在 2026-11-27 确认存在于 JupyterHub 仓库中，Helm/Kubernetes 的版本组合也与官方版本偏差表相符。但这仍不是针对你的集群的推荐。安装前请用查看命令确认可用性和兼容性。

## 7. 本材料如何核对

核对日期 2026-11-27：

- **命令和参数：**与 **Helm 4.3.2** CLI 的帮助文本（`helm COMMAND --help`）比对。还运行了 Helm 3 的旧参数名，确认它们仍然可用。
- **兼容性规则：**与官方的 [Helm version-skew](https://helm.sh/docs/topics/version_skew/) 和 [Kubernetes version-skew](https://kubernetes.io/releases/version-skew-policy/) 页面比对。
- **Chart 事实：**对照真实的 chart `jupyterhub/jupyterhub` **4.4.3** 核对。从 `https://hub.jupyter.org/helm-chart/` 拉取 chart，解包并用 `helm template` 渲染，确认了它的元数据、文件结构、生成的资源、hook、`kubeVersion` 强制检查和 values schema 校验。
- **没有连接任何集群。**需要真实 API 服务器的行为（例如 `--dry-run=server`、实际安装或回滚）来自文档，这里没有复现。
- **版本号只是示例。**请始终针对你自己的集群重新检查兼容性。

## 8. 参考资料

- [Helm documentation](https://helm.sh/docs/)
- [Using Helm](https://helm.sh/docs/intro/using_helm/)
- [Zero to JupyterHub: Tools](https://z2jh.jupyter.org/en/latest/resources/tools.html)
- [Zero to JupyterHub: Setup](https://z2jh.jupyter.org/en/latest/jupyterhub/installation.html)
- [JupyterHub Helm chart repository](https://hub.jupyter.org/helm-chart/)
