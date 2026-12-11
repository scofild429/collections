---
title: "Helm 总览"
unlisted: true
---

# Helm 总览

English version: [[Helm_Overview_EN]]

Helm 是 Kubernetes 的包管理器。这组笔记以 JupyterHub（[Zero to JupyterHub](https://z2jh.jupyter.org)，简称“z2jh”）为贯穿全篇的例子，讲解 chart、仓库、values 和 release：chart `jupyterhub/jupyterhub` 4.4.3，release `jhub-prod`，命名空间 `jupyter-prod`。本篇给出全局图景、术语、工作流程海报的导览、命令速查和审阅记录；每个步骤各有一篇笔记。

![Helm 工作流程（A3，英文）：从 chart 仓库到运行中的 Kubernetes release](helm-workflow-a3.svg)

## 1. Helm 做什么

Helm 做四件事：

1. 从仓库获取应用包（**chart**）。
2. 把 chart 的默认 values 与你的配置合并。
3. 把模板渲染成 Kubernetes 清单，并发送给 Kubernetes API 服务器。
4. 在集群中保存一条 **release 记录**，以便之后升级、查看、回滚和卸载。

chart 的一个已安装实例称为 **Helm release**。

```text
Remote chart repository (https://hub.jupyter.org/helm-chart/)
  ├── index.yaml                      ← list of charts and versions
  └── chart jupyterhub
      ├── 4.2.0  (JupyterHub 5.3.0)
      └── 4.4.3  (JupyterHub 5.5.3)
                  │  helm repo add / update  (downloads index.yaml into a local cache)
                  ▼
Your workstation: Helm CLI + kubeconfig + config-prod.yaml
   selected chart version  +  your values
                  │  merge → validate → render templates
                  ▼
        Rendered Kubernetes manifests
                  │  HTTPS (kubeconfig credentials)
                  ▼
        Kubernetes API server  ◄──── kubectl (independent client)
                  │
        Kubernetes cluster
        ├── namespace jupyter-prod:  release jhub-prod  (+ release Secrets sh.helm.release.v1.jhub-prod.vN)
        └── namespace jupyter-test:  release jhub-test
```

Helm 和 kubectl 是 Kubernetes API 的两个**相互独立的客户端**。它们通常读取同一个 kubeconfig（`$KUBECONFIG` 或 `~/.kube/config`；上下文见 [[K8s_Contexts_Namespaces_and_Pods_ZH#1. 上下文与命名空间|上下文与命名空间]]），但 Helm 不需要 `kubectl` 可执行文件，它有自己的 Kubernetes 客户端库。Helm 可以运行在笔记本、管理节点或 CI/自动化主机上，只要这台机器能访问目标集群的网络，并有相应的 RBAC 权限。

Helm **没有服务器端组件**（Helm 2 的“Tiller”已经取消）。所有逻辑都在 CLI 中运行，所有状态都以 release Secret 的形式保存在集群中。

## 2. 工作流程海报

海报从左到右、从上到下阅读。步骤 1–6 在你的工作站上准备（此时集群中还没有安装任何东西），步骤 7 部署，步骤 8–10 是运维。颜色：蓝 = 你的工作站（Helm CLI），橙 = chart 仓库（远程），绿 = Kubernetes 集群，紫 = Helm release 记录，虚线 = 不由 Helm 管理，红 = 失败路径。

| 海报步骤 | 展示内容 | 详见 |
|---|---|---|
| ① 选对集群 | `kubectl config current-context`、`kubectl version`、`helm version` | [[Helm_Version_Compatibility_ZH#1. 确认你连的是什么\|版本兼容性]] |
| ② 检查兼容性 | kubectl、Helm、chart 与 Kubernetes 的规则 | [[Helm_Version_Compatibility_ZH#3. 兼容性规则\|版本兼容性]] |
| ③ 注册仓库 | `helm repo add`，别名与 URL | [[Helm_Repositories_and_Charts_ZH#3. 注册和刷新仓库\|仓库与 chart]] |
| ④ 查找并查看版本 | `helm search repo`、`helm show`、`helm pull` | [[Helm_Repositories_and_Charts_ZH#5. 查找 chart 版本\|仓库与 chart]] |
| ⑤ 只写你的覆盖值 | `config-prod.yaml`，values 优先级 | [[Helm_Values_and_Rendering_ZH#2. values 优先级\|Values 与渲染]] |
| ⑥ 渲染与试运行 | `helm template`、`--dry-run=server` | [[Helm_Values_and_Rendering_ZH#6. 用 helm template 离线渲染\|Values 与渲染]] |
| ⑦ 及 ⓐ–ⓗ `helm upgrade --install` | 安装路径与升级路径，Helm 做了什么 | [[Helm_Install_and_Upgrade_ZH\|安装与升级]] |
| Kubernetes 集群 | Helm 管理的对象、release Secret、集群级对象 | [[Helm_Release_Identity_and_Storage_ZH\|Release 标识与存储]] |
| ⑧ 验证 | `helm list`、`helm status`、`kubectl get` | [[Helm_Install_and_Upgrade_ZH#5. 验证安装\|安装与升级]] |
| ⑨ 升级、历史与回滚 | 修订 1–5 | [[Helm_History_Rollback_and_Uninstall_ZH\|历史、回滚与卸载]] |
| ⑩ 卸载 | 删除什么，保留什么 | [[Helm_History_Rollback_and_Uninstall_ZH#6. 卸载\|历史、回滚与卸载]] |
| # 哪个版本号是哪个 | Kubernetes、kubectl、Helm、chart、应用、镜像、chart API、修订 | [[Helm_Version_Compatibility_ZH#2. 哪个版本号是哪个\|版本兼容性]] |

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

**Helm release 既不是 Helm 的版本，也不是 chart 的版本。**它是由 Helm 管理的一次*安装*，由*（集群，命名空间，release 名）*标识（[[Helm_Release_Identity_and_Storage_ZH#1. 什么标识一个 release|release 标识]]）。

## 4. 阅读顺序

1. [[Helm_Version_Compatibility_ZH|版本兼容性]]：选对集群，挑选能协同工作的版本（步骤 1–2）。
2. [[Helm_Repositories_and_Charts_ZH|仓库与 chart]]：chart 从哪里来，里面有什么（步骤 3–4）。
3. [[Helm_Values_and_Rendering_ZH|Values 与渲染]]：你的配置，以及在安装任何东西之前检查它（步骤 5–6）。
4. [[Helm_Release_Identity_and_Storage_ZH|Release 标识与存储]]：release 是什么，怎样命名，Helm 把它存在哪里。
5. [[Helm_Install_and_Upgrade_ZH|安装与升级]]：`helm upgrade --install`，每个参数和每个内部步骤（步骤 7–8）。
6. [[Helm_History_Rollback_and_Uninstall_ZH|历史、回滚与卸载]]：之后如何运维一个 release（步骤 9–10）。
7. [[Helm_Automation_with_Ansible_ZH|用 Ansible 自动化]]：把上述一切固定在 playbook 中。

一个更小的完整示例（在本地 kind 集群上部署 Milvus）见 [[K8s_Milvus_on_kind_with_Helm_ZH|用 Helm 在 kind 上部署 Milvus]]。

## 5. 命令速查

| 命令 | 用途 | 详见 |
|---|---|---|
| `helm version` | 显示 Helm CLI 版本（以及它编译时所用的 Kubernetes 客户端版本） | [[Helm_Version_Compatibility_ZH\|版本]] |
| `kubectl version` | 显示 kubectl（Client）和 Kubernetes API 服务器（Server）的版本 | [[Helm_Version_Compatibility_ZH\|版本]] |
| `kubectl config current-context` | 显示命令将指向哪个集群、用户、命名空间 | [[Helm_Version_Compatibility_ZH\|版本]] |
| `helm repo add ALIAS URL` | 注册传统 chart 仓库并下载其索引 | [[Helm_Repositories_and_Charts_ZH\|Chart]] |
| `helm repo list` | 列出已注册的仓库 | [[Helm_Repositories_and_Charts_ZH\|Chart]] |
| `helm repo update [ALIAS]` | 刷新缓存的仓库索引 | [[Helm_Repositories_and_Charts_ZH\|Chart]] |
| `helm repo remove ALIAS` | 取消注册仓库（不影响已安装的 release） | [[Helm_Repositories_and_Charts_ZH\|Chart]] |
| `helm search repo KEYWORD` | 在缓存的索引中搜索 chart | [[Helm_Repositories_and_Charts_ZH\|Chart]] |
| `helm search repo ALIAS/CHART --versions` | 列出所有可用的 chart 版本（加 `--devel` 包括预发布版） | [[Helm_Repositories_and_Charts_ZH\|Chart]] |
| `helm show chart CHART --version V` | 显示 `Chart.yaml` 元数据 | [[Helm_Repositories_and_Charts_ZH\|Chart]] |
| `helm show values CHART --version V` | 显示默认 values | [[Helm_Repositories_and_Charts_ZH\|Chart]] |
| `helm show readme CHART --version V` | 显示 chart 的 README | [[Helm_Repositories_and_Charts_ZH\|Chart]] |
| `helm pull CHART --version V --untar` | 下载（并解包）chart 包 | [[Helm_Repositories_and_Charts_ZH\|Chart]] |
| `helm template RELEASE CHART -n NS --version V -f FILE` | 在本地渲染清单（不连接集群） | [[Helm_Values_and_Rendering_ZH\|Values]] |
| `helm install RELEASE CHART -n NS` | 创建 release（已存在则失败） | [[Helm_Install_and_Upgrade_ZH\|安装]] |
| `helm upgrade RELEASE CHART -n NS` | 为已有 release 生成新修订 | [[Helm_Install_and_Upgrade_ZH\|安装]] |
| `helm upgrade --install RELEASE CHART -n NS` | 升级；不存在则安装（幂等） | [[Helm_Install_and_Upgrade_ZH\|安装]] |
| `helm upgrade --install … --dry-run=server` | 由 API 服务器验证，不做任何修改 | [[Helm_Values_and_Rendering_ZH\|Values]] |
| `helm list -A` | 列出当前集群所有命名空间中的 release | [[Helm_Release_Identity_and_Storage_ZH\|Release]] |
| `helm status RELEASE -n NS` | 显示 release 状态和说明 | [[Helm_Install_and_Upgrade_ZH\|安装]] |
| `helm get values RELEASE -n NS [--all] [--revision N]` | 显示用户提供的 values（`--all`：计算后的全部 values） | [[Helm_History_Rollback_and_Uninstall_ZH\|历史]] |
| `helm get manifest RELEASE -n NS` | 显示 Helm 应用过的清单 | [[Helm_History_Rollback_and_Uninstall_ZH\|历史]] |
| `helm get notes RELEASE -n NS` | 显示渲染后的 NOTES.txt | [[Helm_Install_and_Upgrade_ZH\|安装]] |
| `helm get all RELEASE -n NS` | 一起显示 values、清单、hook 和说明 | [[Helm_History_Rollback_and_Uninstall_ZH\|历史]] |
| `helm history RELEASE -n NS` | 显示 release 的各个修订及其状态 | [[Helm_History_Rollback_and_Uninstall_ZH\|历史]] |
| `helm rollback RELEASE [REVISION] -n NS` | 回滚（会创建一个新修订） | [[Helm_History_Rollback_and_Uninstall_ZH\|历史]] |
| `helm uninstall RELEASE -n NS [--keep-history]` | 卸载 release | [[Helm_History_Rollback_and_Uninstall_ZH\|历史]] |
| `kubectl get secrets -n NS -l owner=helm` | 查看 Helm 保存的 release 记录 | [[Helm_Release_Identity_and_Storage_ZH\|Release]] |

## 6. 小结

```text
Repository        = collection of available chart packages (index.yaml + .tgz)
Repository alias  = your local nickname for a repository URL
Chart             = application deployment blueprint (templates + default values)
Chart version     = edition of the blueprint            (--version 4.4.3)
App version       = what the blueprint says it ships    (appVersion 5.5.3, informational)
Values            = chart defaults + your overrides     (-f config-prod.yaml)
Helm              = client tool that renders, applies and records the blueprint
Release           = one installed instance of the blueprint in one namespace
Release name      = persistent identifier of that installation  (jhub-prod)
Release revision  = history of changes to that installation      (1, 2, 3 …)
Release record    = Secret sh.helm.release.v1.<name>.v<revision> in the release namespace
Kubernetes        = platform where the rendered resources run
kubectl           = independent tool for directly managing Kubernetes resources
```

**仓库 → chart → chart 版本 + 你的 values → `helm upgrade --install` → Helm release（修订 N）→ Kubernetes 资源。**

```mermaid
flowchart LR
    R["仓库"] --> C["Chart"] --> V["Chart 版本 + 你的 values"] --> U["helm upgrade --install"] --> REL["Helm release（修订 N）"] --> K["Kubernetes 资源"]
```

示例中的版本号仅作说明。它们都已在 2026-11-27 确认存在于 JupyterHub 仓库中，Helm/Kubernetes 的版本组合也与官方版本偏差表相符。但这仍不是针对你的集群的推荐。安装前请用查看命令确认可用性和兼容性。

## 7. 本材料如何核对

核对日期 2026-11-27：

- **命令和参数：**与 **Helm 4.3.2** CLI 的帮助文本（`helm <command> --help`）比对。还运行了 Helm 3 的旧参数名，确认它们仍然可用。
- **兼容性规则：**与官方的 [Helm version-skew](https://helm.sh/docs/topics/version_skew/) 和 [Kubernetes version-skew](https://kubernetes.io/releases/version-skew-policy/) 页面比对。
- **Chart 事实：**对照真实的 chart `jupyterhub/jupyterhub` **4.4.3** 核对。从 `https://hub.jupyter.org/helm-chart/` 拉取 chart，解包并用 `helm template` 渲染，确认了它的元数据、文件结构、生成的资源、hook、`kubeVersion` 强制检查和 values schema 校验。
- **没有连接任何集群。**需要真实 API 服务器的行为（例如 `--dry-run=server`、实际安装或回滚）来自文档，这里没有复现。
- **版本号只是示例。**请始终针对你自己的集群重新检查兼容性。

## 8. 审阅发现

本材料是对一份早期指南（`helm-kubernetes-chart-release-guide.md`）审阅、修正和扩充后的版本。下表记录了那次审阅的发现；第一列现在链接到存放修正后文字的笔记小节。

严重程度：**错误** = 不正确或自相矛盾；**不完整** = 内容属实，但缺了一部分会造成误导；**缺失** = 没有提到某个重要参数或行为。

| # | 现在的位置（原小节） | 严重程度 | 发现与修正 |
|---:|---|---|---|
| 1 | [[Helm_Install_and_Upgrade_ZH#2. 示例中的每个参数\|安装 §2]]（§7 `--cleanup-on-fail`） | 不完整 | 它只在**升级路径**上起作用。第一次运行 `helm upgrade --install` 时 Helm 执行的是*安装*，而安装没有 cleanup-on-fail（`helm install --help` 中没有这个参数）。所以首次安装失败会留下它的资源和一个 `failed` 修订。如果希望失败的安装被自动清除，用 `--rollback-on-failure`（Helm 4；Helm 3 中是 `--atomic`）。 |
| 2 | [[Helm_Install_and_Upgrade_ZH#3. 还应了解的其他参数\|安装 §3]]（§7 参数表） | 缺失 | Helm 4 改了两个常用参数的名字：`--atomic` → `--rollback-on-failure`，`--force` → `--force-replace`。旧名字仍然可用，但会给出弃用警告（已在 4.3.2 上验证）。Helm 4 还增加了 `--server-side`（新安装默认使用服务器端应用）、`--force-conflicts` 和 `--wait` 策略（默认 `hookOnly`，另有 `watcher`、`legacy`）。 |
| 3 | [[Helm_Install_and_Upgrade_ZH#2. 示例中的每个参数\|安装 §2]]（§7 `--create-namespace`） | 不完整 | 只有在 `--install` 真正执行安装时才生效。Helm **不**拥有这个命名空间，所以 `helm uninstall` 永远不会删除它。 |
| 4 | [[Helm_Install_and_Upgrade_ZH#2. 示例中的每个参数\|安装 §2]]（§7 `--version`） | 不完整 | 该参数接受精确版本*或 semver 约束*（`^4.4.0`、`~4.4`）。省略时 Helm 使用最新的稳定版本，结果不可重现。请固定精确版本。 |
| 5 | [[Helm_Values_and_Rendering_ZH#3. 升级时的 values 参数\|Values §3]]（§7 `--values` / `-f`） | 不完整 | 该参数可以重复；最右边的文件优先，`--set*` 优先于所有文件。**升级**时，只要传了任何 `-f` 或 `--set`，上一个修订的用户 values 就会被**丢弃**，除非加上 `--reuse-values` 或 `--reset-then-reuse-values`。一个都不传时，会沿用上一次的 values。 |
| 6 | [[Helm_Install_and_Upgrade_ZH#3. 还应了解的其他参数\|安装 §3]]（§7 参数表） | 缺失 | 表中没有 `-n`（短形式）、`--kube-context`、`--timeout`（默认 `5m0s`；对 z2jh 的 pre-install/pre-upgrade 镜像预拉取 hook 很重要）、`--wait`、`--dry-run`、`--set`、`--history-max` 和 `--reset-values`。不加 `-n` 时，Helm 使用当前 kube 上下文的命名空间（通常是 `default`）。 |
| 7 | [[Helm_History_Rollback_and_Uninstall_ZH#2. 修订历史\|历史 §2]]（§9 修订表） | **错误** | 表中写修订 1 = chart 4.2.0，但多实例安装的例子用 4.4.3 安装 `jhub-prod` 作为修订 1。现在它被标为一个独立的、假设的 release 历史。 |
| 8 | [[Helm_History_Rollback_and_Uninstall_ZH#2. 修订历史\|历史 §2]]（§9 “升级……**可能**创建新修订”） | 不完整 | 到达集群的**每一次**升级或回滚都会创建新修订，即使没有任何变化。失败的也会（状态 `failed`）。Helm 默认只保留 **10** 个修订（`--history-max`），所以无法回滚到更早的修订。 |
| 9 | [[Helm_Release_Identity_and_Storage_ZH#2. 命名规则\|Release §2]]（§6 release 命名规则） | 不精确 | 准确的规则是最多 53 个字符，并符合正则 `^[a-z0-9]([-a-z0-9]*[a-z0-9])?(\.[a-z0-9]([-a-z0-9]*[a-z0-9])?)*$`。补充了测试过的例子。 |
| 10 | [[Helm_Release_Identity_and_Storage_ZH#5. 为什么每个 z2jh release 用一个命名空间\|Release §5]]（§6/§8 release 标识） | 不完整 | Helm 允许两个命名空间中有同名 release，但**这个 chart** 会把 release 名放进集群级对象（`ClusterRole`/`ClusterRoleBinding` `jhub-prod-user-scheduler`）。z2jh 的 release 名要在**整个集群内**唯一。 |
| 11 | [[Helm_Release_Identity_and_Storage_ZH#3. Helm 把 release 存在哪里\|Release §3]]（§6 “release 元数据保存在 Secret 中”） | 不完整 | Secret 中保存的是**整个 release**：chart（模板和默认值）、你的 values、渲染后的清单、hook 和状态。这就是回滚可以离线完成的原因。这也意味着在该命名空间有权读取 Secret 的任何人都能读到你的 values（例如 OAuth 客户端密钥）。存储方式可以用 `HELM_DRIVER` 选择。 |
| 12 | [[Helm_Version_Compatibility_ZH#6. chart 版本不是应用版本\|版本 §6]]（§4 `appVersion`） | 改进 | 假设的表格换成了真实数据。chart 4.0.0 和 4.1.0 都包含 JupyterHub 5.2.1，而 hub 镜像的标签是 **chart** 版本（`quay.io/jupyterhub/k8s-hub:4.4.3`），不是 `appVersion` 5.5.3。 |
| 13 | [[Helm_Version_Compatibility_ZH#5. 真实的 chart 元数据\|版本 §5]]（§4 `kubeVersion`） | 不完整 | Helm 会**强制检查**这个约束并拒绝安装（错误信息已验证）。`-0` 后缀让预发布版和厂商构建版（如 `1.30.2-gke.…`）也能匹配。 |
| 14 | [[Helm_Version_Compatibility_ZH#3. 兼容性规则\|版本 §3]]（§4 Helm ↔ Kubernetes） | 具体化 | 现在包含了官方表格中的行：Helm 4.1.x → Kubernetes 1.35–1.32，Helm 4.3.x → 1.37–1.34。Helm 不保证向前兼容。 |
| 15 | [[Helm_Version_Compatibility_ZH#3. 兼容性规则\|版本 §3]]（§4 kubectl 版本偏差） | 缺少细节 | 在 API 服务器版本不一的高可用集群中，kubectl 支持的版本范围会变窄。 |
| 16 | [[Helm_Repositories_and_Charts_ZH#2. chart 的目录结构\|Chart §2]]（§3 chart 目录树） | 不完整 | 现在展示了 z2jh 4.4.3 的真实结构：没有 `charts/`，有 `files/`、`README.md` 和 `.helmignore`，模板放在子目录中。其他 chart 还可能有 `crds/`、`Chart.lock`、`NOTES.txt` 和 `_helpers.tpl`。 |
| 17 | [[Helm_Values_and_Rendering_ZH#6. 用 helm template 离线渲染\|Values §6–7]]（§5 `helm template`） | 不完整 | 它只在客户端运行：`lookup` 什么也不返回，`.Capabilities` 使用默认值。Helm 4 的 `helm template` 没有 `--validate` 参数。`helm upgrade --install --dry-run=client` 仍会从集群读取 release 历史（已验证），所以要做服务器端验证，请用 `--dry-run=server`。 |
| 18 | [[Helm_Repositories_and_Charts_ZH#5. 查找 chart 版本\|Chart §5]]（§5 `helm search repo`） | 缺失 | 它搜索的是**本地缓存**的索引，所以先运行 `helm repo update`。除非加 `--devel`，预发布版会被隐藏。 |
| 19 | [[Helm_History_Rollback_and_Uninstall_ZH#3. 查看 values 和清单\|历史 §3]]（§9/§11 `helm get values`） | 不完整 | 不加 `--all` 只显示用户提供的 values；`--all` 显示计算后的 values。`--revision N` 选择更早的修订。 |
| 20 | [[Helm_History_Rollback_and_Uninstall_ZH#4. 回滚\|历史 §4]]（§9 回滚） | 缺失 | 修订参数是可选的（省略或为 `0` 表示上一个修订）。chart 来自保存的 release，所以不需要仓库。CRD 不会被回滚。 |
| 21 | [[Helm_History_Rollback_and_Uninstall_ZH#6. 卸载\|历史 §6]]（§9 卸载） | 精确化 | 对 z2jh 而言，Helm 管理的 PVC **`hub-db-dir`（hub 数据库）会被删除**。运行时创建的用户 Pod 和 PVC（`claim-<user>`）、命名空间和 CRD 不会被删除。release Secret 会被删除，除非传入 `--keep-history`。 |
| 22 | [[Helm_Release_Identity_and_Storage_ZH#4. 同一个 chart 的多个 release\|Release §4]]（§8 `helm list` 输出） | 不完整 | 补上了真实的列（`UPDATED`、`STATUS`、`APP VERSION`）。Helm 4 默认列出所有状态的 release；Helm 3 只列出 deployed 和 failed 的。 |
| 23 | [[Helm_Release_Identity_and_Storage_ZH#5. 为什么每个 z2jh release 用一个命名空间\|Release §5]]（§8 共存） | 缺失 | `proxy-public` 默认是 `LoadBalancer` 类型的 Service，所以每个 release 都会申请自己的外部负载均衡器或 IP。 |
| 24 | [[Helm_Automation_with_Ansible_ZH#2. kubernetes.core 任务\|自动化 §2]]（§10 Ansible） | 缺失 | 增加了一个 `kubernetes.core.helm` 任务示例。该模块调用 `helm` 可执行文件，所以要确认你的集合版本支持 Helm 4。 |
| 25 | 上面的第 6 节（§12 链条） | 有歧义 | “Helm installation”可能被理解为安装 Helm 本身。现在写作 `helm upgrade --install`。 |

## 9. 参考资料

- [Helm documentation](https://helm.sh/docs/)
- [Using Helm](https://helm.sh/docs/intro/using_helm/)
- [Zero to JupyterHub: Tools](https://z2jh.jupyter.org/en/latest/resources/tools.html)
- [Zero to JupyterHub: Setup](https://z2jh.jupyter.org/en/latest/jupyterhub/installation.html)
- [JupyterHub Helm chart repository](https://hub.jupyter.org/helm-chart/)
