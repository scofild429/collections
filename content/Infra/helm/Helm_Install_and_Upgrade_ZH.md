---
title: "Helm 安装与升级"
unlisted: true
---

# Helm 安装与升级

English version: [[Helm_Install_and_Upgrade_EN]] · 总览：[[Helm_Overview_ZH|Helm 总览]]

`helm upgrade --install` 是首次部署和之后每次部署都用的同一条命令。本篇解释 z2jh 推荐的这条命令的每个参数、其他值得了解的参数、Helm 在命令内部具体做了什么（安装路径、升级路径、步骤 ⓐ–ⓗ、成功与失败），以及如何验证结果。对应工作流程海报的步骤 ⑦ 和 ⑧。

![Helm 工作流程海报（英文）：步骤 ⑦ helm upgrade --install 及其步骤 ⓐ–ⓗ，步骤 ⑧ 验证](helm-workflow-a3.svg)

## 1. 命令

一般语法：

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

values 文件 `config-prod.yaml` 见 [[Helm_Values_and_Rendering_ZH#1. 只写你的覆盖值|Values 与渲染]]。

## 2. 示例中的每个参数

| 参数 | 例子 | 含义与说明 |
|---|---|---|
| `helm` | `helm` | 你机器上的 Helm CLI 可执行文件 |
| `upgrade` | `upgrade` | 子命令：为已有 release 创建一个**新修订** |
| `--install` / `-i` | — | 如果该命名空间中没有这个名字的 release，就改为**安装**。这样同一条命令既能用于首次部署，也能用于之后的每次部署（幂等的自动化）。 |
| `--cleanup-on-fail` | — | **升级**失败时，删除*这次升级新创建的*资源。它不会撤销对已有资源的修改（这不是回滚），并且**在安装路径上不起任何作用**，因为 `helm install` 没有这个选项。 |
| `RELEASE_NAME`（第 1 个位置参数） | `jhub-prod` | 你给这次安装起的标识；之后每条命令都要沿用它（[[Helm_Release_Identity_and_Storage_ZH#1. 什么标识一个 release\|release 标识]]） |
| `ALIAS/CHART`（第 2 个位置参数） | `jupyterhub/jupyterhub` | Chart 引用：本地仓库别名加上仓库中的 chart 名。也可以是本地目录（`./jupyterhub`）、`.tgz`、URL 或 `oci://` 引用。 |
| `--namespace` / `-n` | `jupyter-prod` | Release 命名空间：release Secret 存放于此，命名空间级资源也放在这里（除非模板自己指定了命名空间）。不加时，Helm 使用 kube 上下文的命名空间。 |
| `--create-namespace` | — | 仅在安装路径上：命名空间不存在时创建它。之后 Helm 不再管理这个命名空间，`helm uninstall` 也不会删除它。 |
| `--version` | `4.4.3` | **Chart** 版本，或 semver 约束（`^4.4.0`）。既不是 Helm 版本，也不是应用版本。省略时使用最新的稳定版本，结果不可重现，所以务必固定。 |
| `--values` / `-f` | `config-prod.yaml` | 你的覆盖值；可以重复（[[Helm_Values_and_Rendering_ZH#2. values 优先级\|values 优先级]]） |

## 3. 还应了解的其他参数

| 参数 | 默认 | 含义 |
|---|---|---|
| `--timeout` | `5m0s` | **每个** Kubernetes 操作（例如 hook Job 或 `--wait`）的最长时间。z2jh 会运行一个 pre-install/pre-upgrade **镜像预拉取 hook**（`hook-image-puller` DaemonSet 加 `hook-image-awaiter` Job），等待用户镜像在所有节点上拉取完成。镜像很大或网络较慢时要调大，例如 `--timeout 10m`。 |
| `--wait[=watcher\|legacy\|hookOnly]` | `hookOnly` | Helm 4：不加这个参数时，Helm 只等待 hook。单独写 `--wait`（= `watcher`）还会等 Deployment、Pod、PVC 和 Service 就绪，最长 `--timeout`。 |
| `--wait-for-jobs` | 关 | 与 `--wait` 一起用：还要等 Job 完成 |
| `--rollback-on-failure` | 关 | Helm 3 中 `--atomic` 在 Helm 4 中的新名字（旧名字仍可用，但有警告）。失败时：**安装路径** → 卸载 release；**升级路径** → 回滚到上一个成功的修订。它隐含 `--wait=watcher`。 |
| `--history-max` | `10` | 保留的修订数。更早的修订 Secret 会被删除，无法再回滚到它们。`0` 表示不限制。 |
| `--server-side=true\|false\|auto` | 安装：`true`，升级：`auto` | Helm 4：用 Kubernetes 服务器端应用（server-side apply）来应用对象。`auto` 沿用上一个修订所用的方式。 |
| `--force-conflicts` | 关 | 使用服务器端应用时：接管被其他字段管理者（例如某人的 `kubectl edit`）拥有的字段 |
| `--force-replace` | 关 | Helm 3 中 `--force` 在 Helm 4 中的新名字：删除并重建无法更新的资源。会造成中断。 |
| `--take-ownership` | 关 | 接管不是由 Helm 创建的已有资源。通常 Helm 会以 “invalid ownership metadata” 拒绝。 |
| `--description` | — | 保存在修订上的自由文本（在 `helm history` 中显示） |
| `--kube-context`、`--kubeconfig` | 当前 | **全局**参数：显式指定目标集群。在脚本中强烈推荐。 |
| `--devel` | 关 | 未给出 `--version` 时，允许使用预发布的 chart 版本 |
| `--repo URL` | — | 直接使用仓库 URL，而不是别名 |

Values 相关的参数（`--set*`、`--reuse-values`、`--reset-then-reuse-values`、`--reset-values`）见 [[Helm_Values_and_Rendering_ZH#3. 升级时的 values 参数|Values 与渲染]]，`--dry-run` 见[[Helm_Values_and_Rendering_ZH#7. 用 dry run 在服务器端验证|服务器端验证]]。Hook 见 [Chart hooks](https://helm.sh/docs/topics/charts_hooks/)；全部参数见 [`helm upgrade` 参考](https://helm.sh/docs/helm/helm_upgrade/)。

## 4. helm upgrade --install 逐步做了什么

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

步骤 ⓐ–ⓓ 在你的工作站本地运行；ⓔ–ⓗ 经过 kube-apiserver。ⓐ–ⓓ 中出错，命令会在向集群写入任何内容之前停止。

```text
1. Resolve the target       kubeconfig/context + namespace; read release history (Secrets labelled owner=helm, name=jhub-prod)
2. Decide the path          no release with this name → INSTALL path   |   release exists → UPGRADE path
                            (if the latest revision is pending-*, Helm refuses: "another operation is in progress")
3. Load the chart           jupyterhub-4.4.3.tgz from the local cache or the repository URL in index.yaml
4. Merge values             chart defaults ⊕ (previous values?) ⊕ -f files ⊕ --set
5. Validate                 values.schema.json; Chart.yaml kubeVersion against the API server version
6. Render                   templates → manifests (+ NOTES.txt); the release name/namespace go into .Release.*
7. Record revision          (install path + --create-namespace: create the namespace first, because the record lives in it)
                            new Secret sh.helm.release.v1.jhub-prod.vN with status pending-install / pending-upgrade
8. Pre-hooks                pre-install / pre-upgrade hooks (z2jh: hook-image-puller + hook-image-awaiter), each ≤ --timeout
9. Apply                    create/update/delete objects via the API server (server-side apply by default for new installs in Helm 4)
10. Wait                    only with --wait / --rollback-on-failure: until resources are ready, ≤ --timeout
11. Post-hooks              post-install / post-upgrade hooks
12. Finalise                success → revision N = deployed, N-1 = superseded, prune beyond --history-max, print NOTES
                            failure → revision N = failed; then --cleanup-on-fail (upgrade path) deletes newly created objects,
                                      --rollback-on-failure uninstalls (install path) or rolls back (upgrade path)
```

上面 12 步的要点：1 确定目标集群和命名空间并读取 release 历史；2 决定走安装路径还是升级路径（最新修订处于 pending-* 时拒绝）；3–6 加载 chart、合并 values、校验、渲染；7 先建命名空间（如需要），再写入状态为 pending 的修订 Secret；8 运行 pre-hook；9 通过 API 服务器应用对象；10 仅在 `--wait` / `--rollback-on-failure` 时等待就绪；11 运行 post-hook；12 成功则标记 deployed/superseded 并打印 NOTES，失败则标记 failed 并按清理参数处理。

失败时，已经应用的对象会保留下来，除非两个清理参数之一把它们删掉。所以首次安装失败会留下它的资源和一个 `failed` 修订。

*不带* `--install` 的 `helm upgrade` 要求 release 已存在，否则报 `has no deployed releases` / `not found` 失败。*不带* `upgrade` 的 `helm install` 在名字已存在时失败。`helm upgrade --install` 两种情况都能处理，所以它是可重复的自动化部署的标准命令。

## 5. 验证安装

```bash
helm list -n jupyter-prod
helm status jhub-prod -n jupyter-prod            # 状态、修订、NOTES
helm get notes jhub-prod -n jupyter-prod
kubectl get pods,svc,pvc,ingress -n jupyter-prod
kubectl get events -n jupyter-prod --sort-by=.lastTimestamp
kubectl get all -n jupyter-prod
```

`kubectl get all` **并不**显示所有资源类型。它涵盖 Pod、Service 和工作负载控制器，但不包括 PVC、ConfigMap、Secret、Ingress、NetworkPolicy、ServiceAccount 和 RBAC 对象。要准确看到 Helm 管理的内容，运行 `helm get manifest jhub-prod -n jupyter-prod`（[[Helm_History_Rollback_and_Uninstall_ZH#3. 查看 values 和清单|查看 values 和清单]]）。
