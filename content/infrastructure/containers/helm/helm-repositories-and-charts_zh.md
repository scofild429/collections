---
title: "III.D.04 Helm 仓库与 Chart"
unlisted: true
permalink: infra/helm/helm_repositories_and_charts_zh
---

[[helm-repositories-and-charts_en|III.D.04 English]] · [[infrastructure/containers/helm/index|III.D.00 Helm]] · [[helm-overview_zh|III.D.01 Helm 总览]]

Chart 是 Helm 安装的软件包；仓库是发布 chart 及其各个版本的地方。本篇介绍仓库提供什么、chart 里有什么（以真实的 `jupyterhub` 4.4.3 chart 为例）、如何注册仓库，以及使用某个 chart 版本之前如何查找和查看它。对应工作流程海报的步骤 ③ 和 ④。这些命令都不会接触 Kubernetes 集群。

![III.D.02 Helm 工作流程海报（英文）：步骤 ③ 和 ④，注册仓库并查看版本](helm-workflow-a3.svg)

## 1. 仓库

传统的 HTTP Helm 仓库是一个提供 `index.yaml` 的 Web 服务器。索引列出每个 chart 的每个版本，以及每个版本的元数据、摘要和下载地址。一个仓库可以托管许多 chart，每个 chart 有自己的版本历史。`.tgz` 包可以由同一台服务器提供，也可以来自索引中引用的其他 URL。

```text
repository/
├── index.yaml
├── application-a-1.0.0.tgz
├── application-a-1.1.0.tgz
├── application-a-2.0.0.tgz
├── application-b-3.0.0.tgz
└── application-b-3.1.0.tgz
```

仓库本身没有可供你选择的版本。你选择的是仓库中的 **chart 版本**。

**OCI 镜像仓库**是另一种受支持的分发方式。其中的 chart 以 `oci://registry.example.com/charts/jupyterhub` 的形式引用，不需要 `helm repo add`。这组笔记聚焦于 z2jh 使用的传统仓库。

## 2. chart 的目录结构

这是 `jupyterhub` chart 4.4.3 经 `helm pull --untar` 之后的真实结构：

```text
jupyterhub/
├── Chart.yaml            # 元数据：name、version、appVersion、kubeVersion、apiVersion
├── values.yaml           # 默认配置（约 22 KB）
├── values.schema.json    # JSON schema；不符合的 values 会被 Helm 拒绝
├── README.md
├── .helmignore           # 打包时排除的文件
├── files/                # 供模板读取的额外文件（例如 hub 配置脚本）
└── templates/
    ├── NOTES.txt         # 安装或升级后打印的文字
    ├── _helpers.tpl      # 可复用的模板片段（本身不产生输出）
    ├── _helpers-names.tpl
    ├── _helpers-netpol.tpl
    ├── ingress.yaml
    ├── httproute.yaml
    ├── image-pull-secret.yaml
    ├── hub/              # hub 的 Deployment、Service、PVC、RBAC、ConfigMap、Secret …
    ├── proxy/            # proxy 的 Deployment、Service proxy-api / proxy-public …
    ├── image-puller/     # hook 和持续运行的镜像预拉取 DaemonSet
    ├── scheduling/       # user-scheduler、user-placeholder、优先级类
    └── singleuser/       # 用户服务器的 NetworkPolicy 及相关对象
```

其他 chart 通常还会有更多内容：

| 项目 | 用途 |
|---|---|
| `Chart.yaml` | 元数据、chart 版本、应用版本、`kubeVersion`，以及（对 `apiVersion: v2`）依赖声明 |
| `Chart.lock` | 依赖解析出的精确版本（`helm dependency update`） |
| `values.yaml` | chart 的默认配置 |
| `values.schema.json` | 可选的 JSON schema，用于校验合并后的 values |
| `templates/` | 渲染出 Kubernetes 清单的 Go 模板 |
| `templates/NOTES.txt` | 安装后的说明（`helm get notes`） |
| `charts/` | 子 chart（依赖），打包（`.tgz`）或解包形式；z2jh 没有 |
| `crds/` | CustomResourceDefinition。首次安装时装一次；**Helm 从不升级或删除它们** |
| *你的* `config.yaml` | **不属于 chart。**是你的覆盖值，用 `-f` 传入 |

Helm 用**合并后的 values**（chart 默认值加你的覆盖值）渲染模板，用 schema 校验它们，通过 Kubernetes API 应用结果，并记录 release 及其修订历史（[[helm-values-and-rendering_zh|III.D.05 Values 与渲染]]）。

## 3. 注册和刷新仓库

```bash
helm repo add jupyterhub https://hub.jupyter.org/helm-chart/
helm repo update            # 刷新所有仓库（或：helm repo update jupyterhub）
helm repo list
```

一般语法：`helm repo add REPOSITORY_ALIAS REPOSITORY_URL`

这些命令改变了什么：

- **`helm repo add`** 把别名和 URL 写入 Helm 的客户端配置（Linux 上是 `~/.config/helm/repositories.yaml`），并把 `index.yaml` 下载到本地缓存（`~/.cache/helm/repository/`，例如 `jupyterhub-index.yaml`）。
- **不会向 Kubernetes 集群发送任何东西。**
- **别名是这个 Helm 客户端私有的。**另一位管理员或 CI 运行器可能给同一个 URL 起不同的别名。

`helm repo remove ALIAS` 取消注册仓库；已安装的 release 不受影响。

## 4. 别名与 chart 名

Chart 引用 `jupyterhub/jupyterhub` 中包含两个不同的名字：

```text
jupyterhub / jupyterhub
     |           |
     |           +-- Chart 名，由 chart 开发者定义（Chart.yaml: name）
     +-------------- 本地仓库别名，由你在 `helm repo add` 中选定
```

同一个仓库用另一个别名注册，用法完全一样，只有左半部分变了：

```bash
helm repo add my-repo https://hub.jupyter.org/helm-chart/
helm search repo my-repo/jupyterhub --versions
```

也可以不用别名，直接指向仓库 URL：
`helm upgrade --install … jupyterhub --repo https://hub.jupyter.org/helm-chart/ --version 4.4.3`。

## 5. 查找 chart 版本

```bash
helm search repo jupyterhub/jupyterhub --versions
```

它搜索的是**本地缓存的索引**，所以先运行 `helm repo update`，否则看不到新发布的版本。开发版（`-beta`、`-alpha`）默认隐藏，加 `--devel` 才显示。可以用 semver 约束过滤：`--version '^4.4'`。`helm search repo KEYWORD` 按关键字搜索所有缓存的索引。

## 6. 查看和下载某个 chart 版本

```bash
helm show chart  jupyterhub/jupyterhub --version 4.4.3                       # Chart.yaml
helm show values jupyterhub/jupyterhub --version 4.4.3 > default-values.yaml # 默认值
helm show readme jupyterhub/jupyterhub --version 4.4.3                       # README
```

部署前先检查元数据和兼容性要求（[[helm-version-compatibility_zh#5. 真实的 chart 元数据|III.D.03 真实的 chart 元数据]]）。`default-values.yaml` **仅供参考**；你自己的文件只写你的修改（[[helm-values-and-rendering_zh#1. 只写你的覆盖值|III.D.05 只写你的覆盖值]]）。

下载并查看实际的包：

```bash
helm pull jupyterhub/jupyterhub --version 4.4.3 --untar          # 生成 ./jupyterhub/
helm pull jupyterhub/jupyterhub --version 4.4.3 --untar --untardir ./charts-review
```

参见 [Helm charts](https://helm.sh/docs/topics/charts/)。
