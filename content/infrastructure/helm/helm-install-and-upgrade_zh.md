---
title: "III-D-07 安装与升级"
unlisted: true
permalink: infra/helm/helm_install_and_upgrade_zh
---

[[helm-install-and-upgrade_en|III-D-07 English]] · [[infrastructure/helm/index|III-D Helm]] · [[helm-overview_zh|III-D-01 Helm 总览]]

`helm upgrade --install` 是你唯一需要的命令，第一次安装和之后的每次改动都用它。

这一篇解释 z2jh（Zero to JupyterHub）推荐的这条命令的每一部分、其他值得知道的选项，以及你运行它时 Helm 到底做了什么：第一次安装时发生什么，升级时发生什么（步骤 ⓐ–ⓗ），以及成功和失败是什么样子。最后讲怎样检查结果。这一篇对应工作流程海报的步骤 ⑦ 和 ⑧。

![III-D-02 Helm 工作流程海报（英文）：步骤 ⑦ helm upgrade --install 及其步骤 ⓐ–ⓗ，步骤 ⑧ 验证](helm-workflow-a3.svg)

## 1. 命令

一般形式：

```bash
helm upgrade --install RELEASE_NAME REPOSITORY_ALIAS/CHART_NAME \
  --namespace NAMESPACE \
  --version CHART_VERSION \
  --values VALUES_FILE
```

例子（z2jh 文档推荐的形式）：

```bash
helm upgrade --install --cleanup-on-fail \
  jhub-prod jupyterhub/jupyterhub \
  --namespace jupyter-prod \
  --create-namespace \
  --version 4.4.3 \
  --values config-prod.yaml
```

values 文件 `config-prod.yaml` 见 [[helm-values-and-rendering_zh#1. 只写你的覆盖值|III-D-05 Values 与渲染]]。

## 2. 示例中的每个参数

| 参数 | 例子 | 含义与说明 |
|---|---|---|
| `helm` | `helm` | 你机器上的 Helm 程序 |
| `upgrade` | `upgrade` | 为已有的 release 创建一个 **新修订** |
| `--install` / `-i` | — | 如果这个命名空间里还没有叫这个名字的 release，就改成 **安装** 它。所以同一条命令第一次能用，之后每次也能用，运行两次也没有坏处。 |
| `--cleanup-on-fail` | — | **升级** 失败时，删掉 *这次升级新建的* 东西。它 **在第一次安装时什么也不做**。 |
| `RELEASE_NAME`（第 1 个位置参数） | `jhub-prod` | 你给这次安装起的名字；之后每条命令都用同一个（[[helm-release-identity-and-storage_zh#1. 什么标识一个 release\|III-D-06 release 标识]]） |
| `ALIAS/CHART`（第 2 个位置参数） | `jupyterhub/jupyterhub` | 用哪个 chart：先是你给仓库起的短名字，再是仓库里的 chart 名。也可以是本地文件夹（`./jupyterhub`）、一个 `.tgz` 文件、一个 URL 或一个 `oci://` 地址。 |
| `--namespace` / `-n` | `jupyter-prod` | release 的命名空间：Helm 在这里保存它的记录（作为 Secret），对象也放在这里（除非某个模板自己指定了）。不加时，Helm 用你当前 kubectl 上下文的命名空间。 |
| `--create-namespace` | — | 只在第一次安装时有用：命名空间不存在就创建它。之后 Helm 不再照看它，`helm uninstall` 也不会删它。 |
| `--version` | `4.4.3` | **chart** 版本，或一个版本范围（`^4.4.0`、`~4.4`）。不是 Helm 的版本，也不是应用的版本。不写的话，你拿到的是最新的稳定版，它今天和明天可能不一样，所以一定要固定。 |
| `--values` / `-f` | `config-prod.yaml` | 你自己的设置；可以给好几个（[[helm-values-and-rendering_zh#2. values 优先级\|III-D-05 values 优先级]]） |

`--cleanup-on-fail` 不等于回滚：它不会撤销对已有东西的改动。它在第一次安装时不起作用，因为 `helm install` 没有这个选项。

## 3. 还应了解的其他参数

| 参数 | 默认 | 含义 |
|---|---|---|
| `--timeout` | `5m0s` | **每个** Kubernetes 操作（比如 hook Job 或 `--wait`）最多花多长时间。镜像很大时要调大：`--timeout 10m`。 |
| `--wait[=watcher\|legacy\|hookOnly]` | `hookOnly` | Helm 4：不加这个参数时，Helm 只等待 hook。单独写 `--wait`（= `watcher`）还会等 Deployment、Pod、PVC 和 Service 就绪，最长 `--timeout`。 |
| `--wait-for-jobs` | 关 | 和 `--wait` 一起用：还要等 Job 完成 |
| `--rollback-on-failure` | 关 | 命令失败时，撤销它做的改动。这是 Helm 3 的 `--atomic` 在 Helm 4 中的新名字；旧名字仍可用，但有警告。 |
| `--history-max` | `10` | 保留多少个修订。更早的修订 Secret 会被删掉，就再也没法回滚到它们了。`0` 表示不限制。 |
| `--server-side=true\|false\|auto` | 安装：`true`，升级：`auto` | Helm 4：用 Kubernetes 服务器端应用（server-side apply）来应用对象。`auto` 沿用上一个修订所用的方式。 |
| `--force-conflicts` | 关 | 使用服务器端应用时：接管被其他字段管理者（例如某人的 `kubectl edit`）拥有的字段 |
| `--force-replace` | 关 | Helm 3 中 `--force` 在 Helm 4 中的新名字（旧名字仍可用，但有警告）：删掉并重建没法更新的资源。会造成中断。 |
| `--take-ownership` | 关 | 接管不是 Helm 创建的已有资源。平常遇到这种资源，Helm 会报 “invalid ownership metadata” 并拒绝执行。 |
| `--description` | — | 保存在修订上的一段说明文字（在 `helm history` 里显示） |
| `--kube-context`、`--kubeconfig` | 当前 | **全局** 参数：明确指定要连的集群。在脚本里强烈推荐。 |
| `--devel` | 关 | 没给 `--version` 时，允许用预发布的 chart 版本 |
| `--repo URL` | — | 直接使用仓库 URL，而不是别名 |

**为什么 `--timeout` 对 z2jh 很重要。** 这个 chart 会运行一个 pre-install/pre-upgrade **镜像预拉取 hook**（`hook-image-puller` DaemonSet 加 `hook-image-awaiter` Job），一直等到用户镜像在所有节点上都下载好。镜像很大或网络较慢时，5 分钟可能不够。

**`--rollback-on-failure` 会撤销什么。** 在 **安装路径** 上，它会卸载 release。在 **升级路径** 上，它会回滚到上一个成功的修订。它隐含 `--wait=watcher`。

Values 相关的参数（`--set*`、`--reuse-values`、`--reset-then-reuse-values`、`--reset-values`）见 [[helm-values-and-rendering_zh#3. 升级时的 values 参数|III-D-05 Values 与渲染]]，`--dry-run` 见[[helm-values-and-rendering_zh#7. 用 dry run 在服务器端验证|III-D-05 服务器端验证]]。Hook 见 [Chart hooks](https://helm.sh/docs/topics/charts_hooks/)；全部参数见 [`helm upgrade` 参考](https://helm.sh/docs/helm/helm_upgrade/)。

## 4. `helm upgrade --install` 逐步做了什么

```mermaid
flowchart TD
    Q{"jupyter-prod 中已有 release jhub-prod？"}
    Q -- "否" --> I["安装路径（首次运行）<br/>--create-namespace 创建命名空间<br/>--cleanup-on-fail 不起作用<br/>结果成为修订 1"]
    Q -- "是" --> U["升级路径（修订 N+1）<br/>给了 -f/--set → 只用这些 + 默认值<br/>都没给 → 沿用上次的 values<br/>最新修订为 pending-* → 拒绝"]
    I --> A
    U --> A
    A["ⓐ 加载 chart"] --> B["ⓑ 合并 values"] --> C["ⓒ 校验"] --> D["ⓓ 渲染模板"]
    D --> E["ⓔ 记录修订 N（pending-*）"] --> F["ⓕ 运行 pre-hook"] --> G["ⓖ 应用对象"] --> H["ⓗ 等待，然后 post-hook"]
    H --> OK["成功：N 为 deployed，N-1 为 superseded，清理旧修订，打印 NOTES"]
    H --> FAIL["失败：N 为 failed；cleanup-on-fail 或 rollback-on-failure"]
```

步骤 ⓐ–ⓓ 在你自己的电脑上进行；ⓔ–ⓗ 要经过集群的 API 服务器。ⓐ–ⓓ 里出错，命令会在往集群写任何东西之前就停下。

```text
1. 确定目标
   kubeconfig/上下文 + 命名空间；读取 release 历史（带标签 owner=helm、name=jhub-prod 的 Secret）
2. 决定路径
   没有这个名字的 release → 安装路径；release 已存在 → 升级路径
   （最新修订处于 pending-* 时，Helm 拒绝执行："another operation is in progress"）
3. 加载 chart
   从本地缓存或 index.yaml 中的仓库 URL 取得 jupyterhub-4.4.3.tgz
4. 合并 values
   chart 默认值 ⊕（上一次的 values？）⊕ -f 文件 ⊕ --set
5. 校验
   values.schema.json；用 Chart.yaml 的 kubeVersion 对照 API 服务器版本
6. 渲染
   模板 → 清单（+ NOTES.txt）；release 名称和命名空间进入 .Release.*
7. 记录修订
   （安装路径 + --create-namespace：先创建命名空间，因为记录就存放在其中）
   新建 Secret sh.helm.release.v1.jhub-prod.vN，状态为 pending-install / pending-upgrade
8. 运行 pre-hook
   pre-install / pre-upgrade hook（z2jh：hook-image-puller + hook-image-awaiter），每个 ≤ --timeout
9. 应用
   通过 API 服务器创建/更新/删除对象（Helm 4 中新安装默认使用 server-side apply）
10. 等待
   仅在 --wait / --rollback-on-failure 时：等到资源就绪，≤ --timeout
11. 运行 post-hook
   post-install / post-upgrade hook
12. 收尾
   成功 → 修订 N = deployed，N-1 = superseded，删除超出 --history-max 的旧修订，打印 NOTES
   失败 → 修订 N = failed；随后 --cleanup-on-fail（升级路径）删除新创建的对象，
   或 --rollback-on-failure 卸载（安装路径）/ 回滚（升级路径）
```

如果失败，已经建好的东西会留下来，除非两个清理选项之一把它们删掉。所以第一次安装失败，会留下它的对象和一个 `failed` 修订。

*不带* `--install` 的 `helm upgrade` 需要 release 已经存在，否则会失败，报 `has no deployed releases` / `not found`。单独的 `helm install` 在名字已经存在时会失败。`helm upgrade --install` 两种情况都能应付，所以它是你想重复或自动化的部署的标准命令。

## 5. 验证安装

```bash
helm list -n jupyter-prod
helm status jhub-prod -n jupyter-prod            # 状态、修订、NOTES
helm get notes jhub-prod -n jupyter-prod
kubectl get pods,svc,pvc,ingress -n jupyter-prod
kubectl get events -n jupyter-prod --sort-by=.lastTimestamp
kubectl get all -n jupyter-prod
```

`kubectl get all` 名字叫“全部”，其实 **并不** 显示全部。它列出 Pod、Service 和控制器，但不包括 PVC、ConfigMap、Secret、Ingress、NetworkPolicy、ServiceAccount 和权限（RBAC）对象。要准确看到 Helm 管着哪些东西，运行 `helm get manifest jhub-prod -n jupyter-prod`（[[helm-history-rollback-and-uninstall_zh#3. 查看 values 和清单|III-D-08 查看 values 和清单]]）。
