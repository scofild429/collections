---
title: "III-D-05 Values 与渲染"
unlisted: true
permalink: infra/helm/helm_values_and_rendering_zh
---

[[helm-values-and-rendering_en|III-D-05 English]] · [[infrastructure/helm/index|III-D Helm]] · [[helm-overview_zh|III-D-01 Helm 总览]]

chart 是一套填空模板。**values** 就是 Helm 拿来填空的东西：chart 自己的默认值，加上你改的设置（你的 **覆盖值**，override）。这一篇讲怎样写你的 values 文件、同一个设置给了两次时以哪个为准、升级时控制 values 的选项、对 values 的自动检查，以及在安装任何东西之前怎样预览或检查结果。这一篇对应工作流程海报的步骤 ⑤ 和 ⑥。

![III-D-02 Helm 工作流程海报（英文）：步骤 ⑤ 只写你的覆盖值，步骤 ⑥ 渲染与试运行](helm-workflow-a3.svg)

## 1. 只写你的覆盖值

在一个单独的文件里只写 *你的修改*。不要把整个默认值文件（`helm show values …`）复制进去。如果你这样做，就把今天的默认值锁死了，以后的 chart 版本再也没法替你改进它们。

示例 `config-prod.yaml`（一个例子，已用 4.4.3 的 schema 检查过）：

```yaml
# config-prod.yaml：只写你想修改的值
proxy:
  service:
    type: LoadBalancer        # 默认值；如果你有 Ingress，就用 ClusterIP + Ingress
singleuser:
  memory:
    limit: 4G
    guarantee: 1G
  storage:
    capacity: 10Gi
```

把 **全部** 设置放在受版本控制（Git）的文件里，每次都传同样的文件（第 5 节说明原因）。

## 2. values 优先级

同一个设置来自好几个地方时，列表里靠后的优先：

1. chart 的 `values.yaml`（以及子 chart 的默认值）。
2. 升级时，上一个修订的 values，但 **只有** 在你完全没给 `-f`/`--set`，或者给了 `--reuse-values` / `--reset-then-reuse-values` 时才算。
3. `-f file1.yaml -f file2.yaml …`，从左往右读，最后一个文件优先。
4. `--set`、`--set-string`、`--set-json`、`--set-file`、`--set-literal`，从左往右读。

```mermaid
flowchart BT
    D["chart 默认值：values.yaml"] --> P["上一个修订的 values<br/>仅当没有 -f/--set，或使用 --reuse-values"]
    P --> F["-f base.yaml -f prod.yaml<br/>最右边的文件优先"]
    F --> S["--set / --set-json / --set-file<br/>最右边的优先：最上层整体优先"]
```

| 参数 | 含义 |
|---|---|
| `--values` / `-f FILE` | 一个写着你的设置的 YAML 文件（或 URL）。可以给好几个；设置有冲突时，最后一个优先。 |
| `--set k=v`、`--set-string`、`--set-file`、`--set-json`、`--set-literal` | 在命令行上改单个设置。它们会覆盖 **所有** `-f` 文件；几个 `--set` 之间，最后一个优先。凡是想留下来的设置，都写进文件。 |

## 3. 升级时的 values 参数

**升级** 时，只要你给了任何 `-f` 或 `--set`，你上次用的设置就会被 **扔掉**，除非你加上下面的某个选项。如果 `-f` 和 `--set` 都不给，就沿用上次的设置。

| 参数 | 默认 | 含义 |
|---|---|---|
| `--reuse-values` | 关 | 从上次的 values 开始，再套用新的 `-f`/`--set`。它还会留着 **旧 chart 的默认值**，换到新的 chart 版本时有风险。 |
| `--reset-then-reuse-values` | 关 | 先用 **新** chart 的默认值，再加上你上次的设置，最后加上新的设置。想保留原来的设置时，这是更安全的做法。 |
| `--reset-values` | 关 | 忘掉你上次的设置；只用 chart 默认值加上你这次给的东西。 |

## 4. Schema 校验

**schema** 是一份规则，规定 values 可以写成什么样。合并后的 values 会用 chart 的 `values.schema.json` 检查。拼错一个设置，或者值的种类不对，命令就会在任何东西到达集群之前停下。比如设置 `hub.db.type: nonsense` 会得到：
`value must be one of 'sqlite-pvc', 'sqlite-memory', 'mysql', 'postgres', 'other'`。

允许的设置、默认值和 schema 都会随 chart 版本变化，所以每次换 chart 版本，都要重新检查你的 values。

## 5. 一个经典错误

> 修订 1 用 `-f config-prod.yaml --set singleuser.memory.limit=8G` 安装。修订 2 运行 `helm upgrade … -f config-prod.yaml`，没有带 `--set`。8G 的限制就悄悄消失了，因为给了 `-f` 的意思是“就用这些 values”。把 **全部** 设置放在受版本控制的文件里，每次都传同样的文件。

## 6. 用 helm template 离线渲染

**渲染**（rendering）的意思是把模板填好，生成最终的 Kubernetes 文件。你可以完全离线做这件事，不联系集群：

```bash
helm template jhub-prod jupyterhub/jupyterhub \
  --namespace jupyter-prod \
  --version 4.4.3 \
  --values config-prod.yaml \
  > rendered-prod.yaml
```

`helm template` 真的会合并 values、按 schema 检查它们、检查 `kubeVersion`，然后打印出每一个文件。不过它 **只在你的电脑上运行**，所以：

- 模板里的 `lookup` 调用（它们从集群里读东西）什么也拿不到；
- `.Capabilities`（集群支持什么）用的是内置的猜测；用 `--kube-version` 和 `--api-versions` 来设置它们；
- 集群的 API 服务器根本不会检查这些对象。

Helm 4 的 `helm template` 没有 `--validate` 参数。

## 7. 用 dry run 在服务器端验证

要让集群把一切都检查一遍，但什么都不改：

```bash
helm upgrade --install jhub-prod jupyterhub/jupyterhub \
  --namespace jupyter-prod --version 4.4.3 --values config-prod.yaml \
  --dry-run=server
```

API 服务器会用它所有的规则检查每个对象，但什么都不保存。

| 参数 | 默认 | 含义 |
|---|---|---|
| `--dry-run=client\|server` | `none` | 假装运行，什么都不保存。`server` 让 API 服务器检查。输出里会显示 Secret；加 `--hide-secret` 把它们藏起来。 |

`helm upgrade --install` 上的 `--dry-run=client` 仍然要从集群读取 release 历史。没有集群可连时，它会失败，报 `kubernetes cluster unreachable`（我试过）。要完全离线，用 `helm template`。

两种检查都不能保证真跑起来一定成功。镜像可能下载不下来，PVC 可能找不到存储，配额可能超出，等等。
