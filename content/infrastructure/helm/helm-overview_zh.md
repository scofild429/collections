---
title: "III-D-01 Helm 总览"
unlisted: true
permalink: infra/helm/helm_overview_zh
---

[[helm-overview_en|III-D-01 English]] · [[infrastructure/helm/index|III-D Helm]]

在 Kubernetes 上装一个真正的应用，可能意味着要写几十个 YAML 文件。**Helm** 对 Kubernetes 的作用，就像应用商店对你的手机：它取来一个现成的包，填上你的设置再装好，还记得自己装过什么，所以你以后可以更新或删掉它。这组笔记讲 chart、仓库、values 和 release，从头到尾用 JupyterHub（[Zero to JupyterHub](https://z2jh.jupyter.org)，简称“z2jh”）做例子：chart `jupyterhub/jupyterhub` 4.4.3，以 `jhub-prod` 的名字装在命名空间 `jupyter-prod` 里。这一篇给出全局图景、术语、工作流程海报的导览、一份命令清单，以及这些材料是怎样核对的。每个步骤各有一篇笔记。chart 生成的 Kubernetes 对象（Pod、Deployment、Service、卷）在 [[kubernetes-and-docker-overview_zh|III-C-01 Kubernetes 与 Docker 笔记]]中讲解。

![III-D-02 Helm 工作流程（A3，英文）：从 chart 仓库到运行中的 Kubernetes release](helm-workflow-a3.svg)

## 1. Helm 做什么

Helm 做四件事：

1. 从仓库下载应用包（**chart**）。
2. 把 chart 的默认设置（**values**）和你的设置合在一起。
3. 填好 chart 的模板，生成 Kubernetes 文件，发给集群的 API 服务器。
4. 在集群里存一条 **release 记录**，以后就能对这次安装做升级、检查、回滚和删除。

chart 装好的一份就叫一个 **Helm release**。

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

Helm 和 kubectl 是和 Kubernetes 打交道的 **两个独立的程序**。它们通常读同一个 kubeconfig 文件（`$KUBECONFIG` 或 `~/.kube/config`；上下文见 [[k8s-contexts-namespaces-and-pods_zh#1. 上下文与命名空间|III-C-02 上下文与命名空间]]），但 Helm 不需要 `kubectl` 这个程序；它有自己内置的办法和 Kubernetes 通信。Helm 可以在笔记本、管理机或自动化服务器上运行，只要它能通过网络连到集群，并且有做改动的权限（RBAC）。

Helm **在集群里没有任何东西在运行**（Helm 2 的“Tiller”已经没了）。所有工作都在 `helm` 程序里完成，它需要记住的一切都以 release Secret 的形式存在集群里。

## 2. 工作流程海报

海报从左到右、从上到下读。步骤 1–6 是在你自己电脑上的准备（集群里还什么都没装），步骤 7 是安装，步骤 8–10 是之后的照看。颜色的含义：蓝色是你的电脑（Helm），橙色是 chart 仓库（在网上），绿色是 Kubernetes 集群，紫色是 Helm 的 release 记录，红色表示失败时会发生什么；虚线框里的东西不归 Helm 管。

| 海报步骤 | 展示什么 | 详见 |
|---|---|---|
| ① 选对集群 | `kubectl config current-context`、`kubectl version`、`helm version` | [[helm-version-compatibility_zh#1. 确认你连的是什么\|III-D-03 版本兼容性]] |
| ② 检查兼容性 | kubectl、Helm、chart 与 Kubernetes 的规则 | [[helm-version-compatibility_zh#3. 兼容性规则\|III-D-03 版本兼容性]] |
| ③ 注册仓库 | `helm repo add`，别名与 URL | [[helm-repositories-and-charts_zh#3. 注册和刷新仓库\|III-D-04 仓库与 chart]] |
| ④ 查找并查看版本 | `helm search repo`、`helm show`、`helm pull` | [[helm-repositories-and-charts_zh#5. 查找 chart 版本\|III-D-04 仓库与 chart]] |
| ⑤ 只写你的覆盖值 | `config-prod.yaml`，values 优先级 | [[helm-values-and-rendering_zh#2. values 优先级\|III-D-05 Values 与渲染]] |
| ⑥ 渲染与试运行 | `helm template`、`--dry-run=server` | [[helm-values-and-rendering_zh#6. 用 helm template 离线渲染\|III-D-05 Values 与渲染]] |
| ⑦ 及 ⓐ–ⓗ `helm upgrade --install` | 安装和升级两条路，Helm 做了什么 | [[helm-install-and-upgrade_zh\|III-D-07 安装与升级]] |
| Kubernetes 集群 | Helm 管理的对象、release Secret、集群级对象 | [[helm-release-identity-and-storage_zh\|III-D-06 Release 标识与存储]] |
| ⑧ 检查 | `helm list`、`helm status`、`kubectl get` | [[helm-install-and-upgrade_zh#5. 验证安装\|III-D-07 安装与升级]] |
| ⑨ 升级、历史与回滚 | 修订 1–5 | [[helm-history-rollback-and-uninstall_zh\|III-D-08 历史、回滚与卸载]] |
| ⑩ 卸载 | 删掉什么，留下什么 | [[helm-history-rollback-and-uninstall_zh#6. 卸载\|III-D-08 历史、回滚与卸载]] |
| # 哪个版本号是哪个 | Kubernetes、kubectl、Helm、chart、应用、镜像、chart API、修订 | [[helm-version-compatibility_zh#2. 哪个版本号是哪个\|III-D-03 版本兼容性]] |

## 3. 术语

| 概念 | 例子 | 含义 |
|---|---|---|
| Kubernetes | `1.35.0` | 在许多机器上运行和照看容器的系统。它的版本就是 API 服务器的版本。 |
| kubectl | `1.35.x` | 直接管理 Kubernetes 对象的命令行工具 |
| Helm | `4.1.0` | 安装和管理软件包（release）的命令行工具 |
| kubeconfig 上下文 | `prod-cluster` | 工具连的是哪个集群、用哪个用户、默认哪个命名空间 |
| 仓库 URL | `https://hub.jupyter.org/helm-chart/` | 提供 `index.yaml` 和 chart 包的网址 |
| 仓库别名 | `jupyterhub` | 你自己给它起的短名字，用 `helm repo add` 设定 |
| Chart 名 | `jupyterhub` | chart 作者起的包名（`Chart.yaml` 里的 `name:`） |
| Chart 引用 | `jupyterhub/jupyterhub` | `别名/CHART`：命令就是这样指向你加过的仓库里的某个 chart |
| Chart 版本 | `4.4.3` | 这个包的版本（`Chart.yaml` 里的 `version:`），用 `--version` 挑选 |
| 应用版本 | `5.5.3` | chart 说它里面装的应用是哪个版本（`appVersion:`；只供参考） |
| Chart API 版本 | `v2` | chart 的格式（`Chart.yaml` 里的 `apiVersion:`）；不是 Kubernetes 版本，也不是 Helm 版本 |
| Values | `values.yaml`、`config-prod.yaml` | 填进模板的设置：chart 的默认值加上你的 |
| Release 名 | `jhub-prod` | chart 装好的某一份的名字（`.Release.Name`） |
| 命名空间 | `jupyter-prod` | 存放 release 记录和装好的对象的 Kubernetes 命名空间 |
| Release 修订 | `1`、`2`、`3` | 对这个 release 每次改动（安装、升级或回滚）的编号 |
| 修订状态 | `deployed`、`superseded`、`failed`、`pending-upgrade` | 一个修订的状态；正常情况下恰好有一个是 `deployed` |
| Values 文件 | `config-prod.yaml` | 你对这次安装的设置（只写你改的部分） |

**Helm release 不是 Helm 的版本，也不是 chart 的版本。**它是 Helm 照看着的一次 *安装*，用 *（集群，命名空间，release 名）* 来识别（[[helm-release-identity-and-storage_zh#1. 什么标识一个 release|III-D-06 release 标识]]）。

## 4. 阅读顺序

1. [[helm-version-compatibility_zh|III-D-03 版本兼容性]]：对准正确的集群，挑出能一起工作的版本（步骤 1–2）。
2. [[helm-repositories-and-charts_zh|III-D-04 仓库与 chart]]：chart 从哪里来，里面有什么（步骤 3–4）。
3. [[helm-values-and-rendering_zh|III-D-05 Values 与渲染]]：你的设置，以及在装任何东西之前先检查它们（步骤 5–6）。
4. [[helm-release-identity-and-storage_zh|III-D-06 Release 标识与存储]]：release 是什么，怎样命名，Helm 把它的记录存在哪里。
5. [[helm-install-and-upgrade_zh|III-D-07 安装与升级]]：`helm upgrade --install`，命令的每个部分和它走的每一步（步骤 7–8）。
6. [[helm-history-rollback-and-uninstall_zh|III-D-08 历史、回滚与卸载]]：之后怎样照看一个 release（步骤 9–10）。
7. [[helm-automation-with-ansible_zh|III-D-09 用 Ansible 自动化]]：把上面这一切固定在一个 Ansible playbook 里。

一个更小的完整例子（在本地 kind 集群上装 Milvus）见 [[k8s-milvus-on-kind-with-helm_zh|I-E-03 用 Helm 在 kind 上部署 Milvus]]。最后一篇用到的 Ansible 本身，见 [[ansible-overview_zh|III-A-01 Ansible 笔记]]。

## 5. 命令速查

| 命令 | 用途 | 详见 |
|---|---|---|
| `helm version` | 显示 Helm CLI 版本（以及它编译时所用的 Kubernetes 客户端版本） | [[helm-version-compatibility_zh\|III-D-03 版本]] |
| `kubectl version` | 显示 kubectl（Client）和 Kubernetes API 服务器（Server）的版本 | [[helm-version-compatibility_zh\|III-D-03 版本]] |
| `kubectl config current-context` | 显示命令会对着哪个集群、用户、命名空间 | [[helm-version-compatibility_zh\|III-D-03 版本]] |
| `helm repo add ALIAS URL` | 注册传统 chart 仓库并下载其索引 | [[helm-repositories-and-charts_zh\|III-D-04 Chart]] |
| `helm repo list` | 列出已注册的仓库 | [[helm-repositories-and-charts_zh\|III-D-04 Chart]] |
| `helm repo update [ALIAS]` | 刷新缓存的仓库索引 | [[helm-repositories-and-charts_zh\|III-D-04 Chart]] |
| `helm repo remove ALIAS` | 取消注册仓库（不影响已安装的 release） | [[helm-repositories-and-charts_zh\|III-D-04 Chart]] |
| `helm search repo KEYWORD` | 在缓存的索引中搜索 chart | [[helm-repositories-and-charts_zh\|III-D-04 Chart]] |
| `helm search repo ALIAS/CHART --versions` | 列出所有能用的 chart 版本（加 `--devel` 连预发布版也列出） | [[helm-repositories-and-charts_zh\|III-D-04 Chart]] |
| `helm show chart CHART --version V` | 显示 `Chart.yaml` 元数据 | [[helm-repositories-and-charts_zh\|III-D-04 Chart]] |
| `helm show values CHART --version V` | 显示默认 values | [[helm-repositories-and-charts_zh\|III-D-04 Chart]] |
| `helm show readme CHART --version V` | 显示 chart 的 README | [[helm-repositories-and-charts_zh\|III-D-04 Chart]] |
| `helm pull CHART --version V --untar` | 下载（并解包）chart 包 | [[helm-repositories-and-charts_zh\|III-D-04 Chart]] |
| `helm template RELEASE CHART -n NS --version V -f FILE` | 在本地渲染清单（不连接集群） | [[helm-values-and-rendering_zh\|III-D-05 Values]] |
| `helm install RELEASE CHART -n NS` | 创建 release（已存在则失败） | [[helm-install-and-upgrade_zh\|III-D-07 安装]] |
| `helm upgrade RELEASE CHART -n NS` | 为已有 release 生成新修订 | [[helm-install-and-upgrade_zh\|III-D-07 安装]] |
| `helm upgrade --install RELEASE CHART -n NS` | 升级；不存在则安装（幂等） | [[helm-install-and-upgrade_zh\|III-D-07 安装]] |
| `helm upgrade --install … --dry-run=server` | 让 API 服务器检查一遍，什么都不改 | [[helm-values-and-rendering_zh\|III-D-05 Values]] |
| `helm list -A` | 列出当前集群所有命名空间中的 release | [[helm-release-identity-and-storage_zh\|III-D-06 Release]] |
| `helm status RELEASE -n NS` | 显示 release 状态和说明 | [[helm-install-and-upgrade_zh\|III-D-07 安装]] |
| `helm get values RELEASE -n NS [--all] [--revision N]` | 显示用户提供的 values（`--all`：计算后的全部 values） | [[helm-history-rollback-and-uninstall_zh\|III-D-08 历史]] |
| `helm get manifest RELEASE -n NS` | 显示 Helm 应用过的清单 | [[helm-history-rollback-and-uninstall_zh\|III-D-08 历史]] |
| `helm get notes RELEASE -n NS` | 显示渲染后的 NOTES.txt | [[helm-install-and-upgrade_zh\|III-D-07 安装]] |
| `helm get all RELEASE -n NS` | 一起显示 values、清单、hook 和说明 | [[helm-history-rollback-and-uninstall_zh\|III-D-08 历史]] |
| `helm history RELEASE -n NS` | 显示 release 的各个修订及其状态 | [[helm-history-rollback-and-uninstall_zh\|III-D-08 历史]] |
| `helm rollback RELEASE [REVISION] -n NS` | 回滚（会创建一个新修订） | [[helm-history-rollback-and-uninstall_zh\|III-D-08 历史]] |
| `helm uninstall RELEASE -n NS [--keep-history]` | 卸载 release | [[helm-history-rollback-and-uninstall_zh\|III-D-08 历史]] |
| `kubectl get secrets -n NS -l owner=helm` | 查看 Helm 保存的 release 记录 | [[helm-release-identity-and-storage_zh\|III-D-06 Release]] |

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

这些版本号是例子。我在 2026-11-27 查过，它们都存在于 JupyterHub 仓库里，Helm 和 Kubernetes 的版本搭配也和官方表格对得上。但这仍然不说明它们就适合你的集群。安装前用上面的命令查一查有什么可用、什么合适。

## 7. 本材料如何核对

以下内容于 2026-11-27 核对：

- **命令和选项：**和 **Helm 4.3.2** 的帮助文字（`helm COMMAND --help`）比对过。我还运行了 Helm 3 的旧选项名，确认它们仍然能用。
- **哪些版本能搭在一起：**和官方的 [Helm version-skew](https://helm.sh/docs/topics/version_skew/) 和 [Kubernetes version-skew](https://kubernetes.io/releases/version-skew-policy/) 页面比对。
- **关于这个 chart 的事实：**对照真实的 chart `jupyterhub/jupyterhub` **4.4.3** 检查过。我从 `https://hub.jupyter.org/helm-chart/` 下载它，解包，再用 `helm template` 填好它的模板。这样确认了它的详细信息、文件结构、它创建的对象、它的 hook、`kubeVersion` 检查和 values 格式检查。
- **没有用任何集群。**凡是需要一个真正在运行的 API 服务器的事，比如 `--dry-run=server`、真的安装或回滚，都来自文档；我没有运行。
- **版本号只是例子。**每次都要重新查一下什么适合你自己的集群。

## 8. 参考资料

- [Helm documentation](https://helm.sh/docs/)
- [Using Helm](https://helm.sh/docs/intro/using_helm/)
- [Zero to JupyterHub: Tools](https://z2jh.jupyter.org/en/latest/resources/tools.html)
- [Zero to JupyterHub: Setup](https://z2jh.jupyter.org/en/latest/jupyterhub/installation.html)
- [JupyterHub Helm chart repository](https://hub.jupyter.org/helm-chart/)
