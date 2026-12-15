---
title: "III-D-08 回滚与卸载"
unlisted: true
permalink: infra/helm/helm_history_rollback_and_uninstall_zh
---

[[helm-history-rollback-and-uninstall_en|III-D-08 English]] · [[infrastructure/helm/index|III-D Helm]] · [[helm-overview_zh|III-D-01 Helm 总览]]

这一篇讲一次安装（一个 **release**）运行起来之后怎样照看它。每次改动都会产生一个带编号的 **修订**（revision），就像文档保存下来的一个版本。你可以查看旧的修订，也可以退回到其中一个（**回滚**，roll back）。卸载会删掉 Helm 放进去的东西，但不会删掉应用在运行中自己创建的所有东西。这一篇对应工作流程海报的步骤 ⑨ 和 ⑩。

![III-D-02 Helm 工作流程海报（英文）：步骤 ⑨ 升级、历史与回滚；步骤 ⑩ 卸载](helm-workflow-a3.svg)

## 1. 升级 release

升级或修改生产 release 的设置，而且 **只** 动这一个。每次都给出同样的名字、命名空间、固定版本和 values 文件：

```bash
helm upgrade jhub-prod jupyterhub/jupyterhub \
  --namespace jupyter-prod \
  --version 4.4.3 \
  --values config-prod.yaml \
  --cleanup-on-fail
```

这条命令内部做了什么以及它的参数，见 [[helm-install-and-upgrade_zh#4. helm upgrade --install 逐步做了什么|III-D-07 安装与升级]]。每次都要给出 **全部** `-f` 文件：用了 `-f`，就会悄悄扔掉你之前用 `--set` 设置的值（[[helm-values-and-rendering_zh#5. 一个经典错误|III-D-05 一个经典错误]]）。

## 2. 修订历史

到达集群的 **每一次** `helm upgrade` 或 `helm rollback` 都会创建一个新修订，即使什么都没变。失败的尝试也会记下来。

下面是一个 **编出来的历史**：某个 release 最初用 chart 4.2.0 安装（和 [[helm-release-identity-and-storage_zh#4. 同一个 chart 的多个 release|III-D-06 Release 标识]]中多个 release 的例子无关，那里的 `jhub-prod` 从 4.4.3 开始）：

| 修订 | Chart | 状态 | 操作（`helm history` 的 DESCRIPTION） |
|---:|---|---|---|
| 1 | jupyterhub-4.2.0 | superseded | Install complete |
| 2 | jupyterhub-4.4.3 | superseded | Upgrade complete（chart 升级） |
| 3 | jupyterhub-4.4.3 | superseded | Upgrade complete（配置修改） |
| 4 | jupyterhub-4.4.3 | failed | Upgrade "jhub-prod" failed: …（错误的配置） |
| 5 | jupyterhub-4.4.3 | **deployed** | Rollback to 3 |

```mermaid
flowchart LR
    R1["修订 1<br/>安装 4.2.0<br/>superseded"] --> R2["修订 2<br/>升级 chart 到 4.4.3<br/>superseded"] --> R3["修订 3<br/>修改 values<br/>superseded"] --> R4["修订 4<br/>修改 values<br/>failed"] --> R5["修订 5<br/>回滚到 3<br/>deployed"]
```

Helm 只保留最近的 `--history-max` 个修订（默认 10）；见[[helm-install-and-upgrade_zh#3. 还应了解的其他参数|III-D-07 其他参数]]。

## 3. 查看 values 和清单

```bash
helm history jhub-prod -n jupyter-prod
helm get values   jhub-prod -n jupyter-prod              # 当前修订中用户提供的 values
helm get values   jhub-prod -n jupyter-prod --all        # 计算后的 values（默认值 + 覆盖值）
helm get values   jhub-prod -n jupyter-prod --revision 3 # 较早修订的 values
helm get manifest jhub-prod -n jupyter-prod              # Helm 应用了什么
helm get all      jhub-prod -n jupyter-prod              # values、清单、hook 和说明一起显示
```

## 4. 回滚

回滚到修订 3：

```bash
helm rollback jhub-prod 3 -n jupyter-prod          # 省略编号（或用 0）表示“上一个修订”
```

关于回滚要知道的：

- **回滚会创建一个新修订**（上面的修订 5），它是修订 3 的 chart 和设置的一份拷贝。Helm 从它保存在集群里的记录中读出这两样，所以不需要连到 chart 仓库（[[helm-release-identity-and-storage_zh#3. Helm 把 release 存在哪里|III-D-06 Helm 把 release 存在哪里]]）。
- **回滚可以用和升级一样的安全选项：**`--wait`、`--timeout`、`--cleanup-on-fail`、`--dry-run`、`--history-max`、`--force-replace`、`--no-hooks`。
- **只能回滚到还存在的修订。**在默认的 `--history-max 10` 下，处于修订 25 的 release 最远只能退回到修订 16。
- **Helm 回滚带回的是 Kubernetes 对象，不是数据。**它不会带回数据库里的内容（`hub-db-dir` 里 hub 的 SQLite 文件，或外部的 PostgreSQL）、用户 PVC 里的文件、CRD，也不会带回集群外面的东西（DNS、OAuth 应用）。JupyterHub 升级时可能会改数据库的结构，所以升级 chart 之前要备份，并读一读 z2jh 的升级说明。

## 5. 卡住的 pending 操作

如果 Helm 中途被打断（你按了 Ctrl-C，或者自动任务超时了），最新的修订可能卡在 `pending-install`、`pending-upgrade` 或 `pending-rollback`。之后的命令就会拒绝执行，提示 “another operation (install/upgrade/rollback) is in progress”。先用 `helm history` 查看，然后回滚到最后一个 `deployed` 修订。如果卡住的是第一次安装，就把它卸载掉。

## 6. 卸载

```bash
helm uninstall jhub-prod -n jupyter-prod
helm uninstall jhub-prod -n jupyter-prod --keep-history   # 保留 release Secret（状态：uninstalled）
```

一个 z2jh（Zero to JupyterHub）release 的每个部分会怎样：

| 项目 | `helm uninstall` 之后 |
|---|---|
| release 清单中的所有对象：Deployment、Service、ConfigMap、Secret、RBAC … | **删除** |
| **PVC `hub-db-dir`**（hub 数据库：用户、令牌、服务器状态）。它属于清单，而且没有 `helm.sh/resource-policy: keep`。 | **删除。**底下的磁盘留不留，取决于 PV 的 `reclaimPolicy`（动态供应的卷通常是 `Delete`；只有 `Retain` 会保留数据）。 |
| Release Secret `sh.helm.release.v1.jhub-prod.v*` | **删除**，除非你加上 `--keep-history` |
| 用户服务器 Pod `jupyter-<user>` 和用户 PVC `claim-<user>`，它们是后来由 hub 自己（KubeSpawner）创建的 | **不** 删除，因为不是 Helm 创建的 |
| 命名空间（即使是用 `--create-namespace` 创建的） | **不**删除 |
| 从 chart 的 `crds/` 目录安装的 CRD | **不**删除 |

删除生产 release 之前，先查清存储会怎样，并做好备份。要删掉一切，包括用户数据，就在卸载之后删除命名空间：`kubectl delete namespace jupyter-prod`。这一步没法撤销。
