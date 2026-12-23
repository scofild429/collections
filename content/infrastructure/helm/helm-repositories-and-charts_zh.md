---
title: "III-D-04 Chart 与仓库"
unlisted: true
permalink: infra/helm/helm_repositories_and_charts_zh
---

[[helm-repositories-and-charts_en|III-D-04 English]] · [[infrastructure/helm/index|III-D Helm]] · [[helm-overview_zh|III-D-01 Helm 总览]]

**chart** 是 Helm 安装的软件包，就像应用商店里的一个应用。**仓库**（repository）就是那个商店：发布 chart 和它所有版本的地方。

这一篇讲仓库提供什么、chart 里面有什么（用真实的 `jupyterhub` 4.4.3 chart 举例）、怎样把仓库加到 Helm 里，以及在用某个 chart 版本之前怎样找到并查看它。这一篇对应工作流程海报的步骤 ③ 和 ④。这些命令都不会碰 Kubernetes 集群。

![III-D-02 Helm 工作流程海报（英文）：步骤 ③ 和 ④，注册仓库并查看版本](helm-workflow-a3.svg)

## 1. 仓库

传统的 Helm 仓库就是一个提供 `index.yaml` 文件的网站服务器。这个索引列出每个 chart 和每个版本，以及每个版本的详细信息、一个指纹（**摘要**，digest）和一个下载地址。一个仓库可以放很多 chart，每个 chart 有自己的版本历史。`.tgz` 包可以放在同一台服务器上，也可以放在索引指向的任何别的地方。

```text
repository/
├── index.yaml
├── application-a-1.0.0.tgz
├── application-a-1.1.0.tgz
├── application-a-2.0.0.tgz
├── application-b-3.0.0.tgz
└── application-b-3.1.0.tgz
```

你不用挑仓库的版本。你挑的是仓库里的 **chart 版本**。

发布 chart 的另一种方式是 **OCI 镜像仓库**（和存放容器镜像的是同一类商店）。那里的 chart 名字形如 `oci://registry.example.com/charts/jupyterhub`，不需要 `helm repo add`。这组笔记只讲 z2jh 用的传统仓库。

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

其他 chart 常常还有更多东西：

| 项目 | 用途 |
|---|---|
| `Chart.yaml` | 基本信息：chart 版本、应用版本、`kubeVersion`，以及（对 `apiVersion: v2`）它需要哪些其他 chart |
| `Chart.lock` | 那些其他 chart 的精确版本（`helm dependency update`） |
| `values.yaml` | chart 的默认设置 |
| `values.schema.json` | 可选的规则，用来检查合并后的设置 |
| `templates/` | 生成 Kubernetes 文件的模板（用 Go 的模板语言写） |
| `templates/NOTES.txt` | 安装后显示的说明（`helm get notes`） |
| `charts/` | 这个 chart 包含的其他 chart，可以是打包的（`.tgz`），也可以是解开的；z2jh 没有这个目录 |
| `crds/` | CustomResourceDefinition（新的 Kubernetes 对象种类）。第一次安装时装一次；**Helm 从不升级或删除它们** |
| *你的* `config.yaml` | **不属于 chart。**它是你自己的设置，用 `-f` 传入 |

Helm 用 **合并后的 values**（chart 默认值加上你的设置）填写模板，按 schema 检查它们，把结果发给 Kubernetes，并记下这次 release 和它的修订历史（[[helm-values-and-rendering_zh|III-D-05 Values 与渲染]]）。

## 3. 注册和刷新仓库

```bash
helm repo add jupyterhub https://hub.jupyter.org/helm-chart/
helm repo update            # 刷新所有仓库（或：helm repo update jupyterhub）
helm repo list
```

一般语法：`helm repo add REPOSITORY_ALIAS REPOSITORY_URL`

这些命令改变了什么：

- **`helm repo add`** 把你起的短名字（**别名**，alias）和 URL 存进你电脑上 Helm 的设置里（Linux 上是 `~/.config/helm/repositories.yaml`），并把 `index.yaml` 下载到本机存一份（`~/.cache/helm/repository/`，比如 `jupyterhub-index.yaml`）。
- **不会向 Kubernetes 集群发送任何东西。**
- **别名只是你自己的。**另一位管理员或者一台自动构建的机器，可能给同一个 URL 起不同的别名。

`helm repo remove ALIAS` 让 Helm 忘掉一个仓库；已经装好的东西不受影响。

## 4. 别名与 chart 名

chart 引用 `jupyterhub/jupyterhub` 里有两个不同的名字：

```text
jupyterhub / jupyterhub
     |           |
     |           +-- Chart 名，由 chart 开发者定义（Chart.yaml: name）
     +-------------- 本地仓库别名，由你在 `helm repo add` 中选定
```

同一个仓库用另一个别名加进来，用起来完全一样，只有左半部分变了：

```bash
helm repo add my-repo https://hub.jupyter.org/helm-chart/
helm search repo my-repo/jupyterhub --versions
```

也可以不用别名，直接给出仓库 URL：
`helm upgrade --install … jupyterhub --repo https://hub.jupyter.org/helm-chart/ --version 4.4.3`。

## 5. 查找 chart 版本

```bash
helm search repo jupyterhub/jupyterhub --versions
```

它搜的是 **你电脑上那份索引**，所以先运行 `helm repo update`，否则看不到新发布的版本。测试版（`-beta`、`-alpha`）默认不显示，加 `--devel` 才显示。可以用一个版本范围缩小结果：`--version '^4.4'`。`helm search repo KEYWORD` 在你存下的所有索引里搜一个词。

## 6. 查看和下载某个 chart 版本

```bash
helm show chart  jupyterhub/jupyterhub --version 4.4.3                       # Chart.yaml
helm show values jupyterhub/jupyterhub --version 4.4.3 > default-values.yaml # 默认值
helm show readme jupyterhub/jupyterhub --version 4.4.3                       # README
```

安装之前，先看 chart 的详细信息和它需要什么版本（[[helm-version-compatibility_zh#5. 真实的 chart 元数据|III-D-03 真实的 chart 元数据]]）。`default-values.yaml` 只用来 **查东西**；你自己的文件只写你的修改（[[helm-values-and-rendering_zh#1. 只写你的覆盖值|III-D-05 只写你的覆盖值]]）。

下载真正的包，看看里面有什么：

```bash
helm pull jupyterhub/jupyterhub --version 4.4.3 --untar          # 生成 ./jupyterhub/
helm pull jupyterhub/jupyterhub --version 4.4.3 --untar --untardir ./charts-review
```

参见 [Helm charts](https://helm.sh/docs/topics/charts/)。
