---
title: "III.D.05 Helm Values 与渲染"
unlisted: true
permalink: infra/helm/helm_values_and_rendering_zh
---

[[helm-values-and-rendering_en|III.D.05 English]] · [[infrastructure/containers/helm/index|III.D.00 Helm]] · [[helm-overview_zh|III.D.01 Helm 总览]]

Values 是 Helm 输入 chart 模板的配置：chart 的默认值加上你的覆盖值。本篇介绍怎样编写 values 文件、同一个键被设置两次时哪个来源优先、升级时控制 values 的参数、schema 校验，以及在安装任何东西之前如何渲染或验证结果。对应工作流程海报的步骤 ⑤ 和 ⑥。

![III.D.02 Helm 工作流程海报（英文）：步骤 ⑤ 只写你的覆盖值，步骤 ⑥ 渲染与试运行](helm-workflow-a3.svg)

## 1. 只写你的覆盖值

在单独的文件中只保存*你的修改*。不要把整个默认值文件（`helm show values …`）复制进你的配置：那样会把今天的默认值冻结下来，以后升级 chart 时它们就不会再替你更新了。

示例 `config-prod.yaml`（仅作说明；已用 4.4.3 的 schema 校验）：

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

把**全部**配置放在受版本控制的文件中，每次都传入同样的文件（第 5 节说明原因）。

## 2. values 优先级

从低到高：

1. chart 的 `values.yaml`（以及子 chart 的默认值）。
2. 升级时，上一个修订的 values——**仅当**完全没有给出 `-f`/`--set`，或者给了 `--reuse-values` / `--reset-then-reuse-values` 时。
3. `-f file1.yaml -f file2.yaml …`，从左到右；最右边的文件优先。
4. `--set`、`--set-string`、`--set-json`、`--set-file`、`--set-literal`，从左到右。

```mermaid
flowchart BT
    D["chart 默认值：values.yaml"] --> P["上一个修订的 values<br/>仅当没有 -f/--set，或使用 --reuse-values"]
    P --> F["-f base.yaml -f prod.yaml<br/>最右边的文件优先"]
    F --> S["--set / --set-json / --set-file<br/>最右边的优先：最上层整体优先"]
```

| 参数 | 含义 |
|---|---|
| `--values` / `-f FILE` | 包含覆盖值的 YAML 文件（或 URL）。可以重复；键冲突时最右边的文件优先。 |
| `--set k=v`、`--set-string`、`--set-file`、`--set-json`、`--set-literal` | 在命令行上覆盖单个值。它们优先于**所有** `-f` 文件，最右边的优先。凡是要长期保留的设置，都应写进文件。 |

## 3. 升级时的 values 参数

**升级**时，只要传了任何 `-f` 或 `--set`，上一个修订的用户 values 就会被**丢弃**，除非加上下面的某个参数。一个都不传时，会沿用上一次的 values。

| 参数 | 默认 | 含义 |
|---|---|---|
| `--reuse-values` | 关 | 从上一个修订的 values 开始，再应用新的 `-f`/`--set`。它还会沿用**旧 chart 的默认值**，所以跨 chart 版本升级时有风险。 |
| `--reset-then-reuse-values` | 关 | 先用**新** chart 的默认值，再叠加上一次的用户 values，最后叠加新的覆盖值。这是“保留我原来的设置”更安全的写法。 |
| `--reset-values` | 关 | 丢弃上一次的用户 values，只用 chart 默认值加上这次传入的内容。 |

## 4. Schema 校验

合并后的结果会用 `values.schema.json` 校验。错误的键或类型会让命令在任何内容到达集群之前就停止。例如设置 `hub.db.type: nonsense` 会得到：
`value must be one of 'sqlite-pvc', 'sqlite-memory', 'mysql', 'postgres', 'other'`。

支持的键、默认值和 schema 会随 chart 版本变化，所以每次更换 chart 版本都要重新校验你的 values。

## 5. 一个经典错误

> 修订 1 用 `-f config-prod.yaml --set singleuser.memory.limit=8G` 安装。修订 2 运行 `helm upgrade … -f config-prod.yaml`，没有带 `--set`。8G 的限制就悄悄消失了，因为提供 `-f` 的意思是“就用这些 values”。把**全部**配置放在受版本控制的文件中，每次都传入同样的文件。

## 6. 用 helm template 离线渲染

完全离线的渲染（不连接集群）：

```bash
helm template jhub-prod jupyterhub/jupyterhub \
  --namespace jupyter-prod \
  --version 4.4.3 \
  --values config-prod.yaml \
  > rendered-prod.yaml
```

`helm template` 会真正执行合并、schema 校验和 `kubeVersion` 检查，并打印每一个清单。不过它**只在客户端运行**：

- 模板中的 `lookup` 调用什么也不返回；
- `.Capabilities` 使用内置默认值（可用 `--kube-version` 和 `--api-versions` 覆盖）；
- API 服务器根本看不到这些对象。

Helm 4 的 `helm template` 没有 `--validate` 参数。

## 7. 用 dry run 在服务器端验证

在服务器端验证，但不修改任何东西：

```bash
helm upgrade --install jhub-prod jupyterhub/jupyterhub \
  --namespace jupyter-prod --version 4.4.3 --values config-prod.yaml \
  --dry-run=server
```

API 服务器会验证每个对象（准入控制、schema），但不会持久化任何内容。

| 参数 | 默认 | 含义 |
|---|---|---|
| `--dry-run=client\|server` | `none` | 模拟运行，不持久化。`server` 由 API 服务器验证。输出中包含 Secret；加 `--hide-secret` 可以隐藏它们。 |

`helm upgrade --install` 上的 `--dry-run=client` 仍然需要从集群读取 release 历史。集群不可达时会报 `kubernetes cluster unreachable` 而失败（已验证）。要完全离线，请用 `helm template`。

两种方法都不能保证运行时一定成功。镜像可能拉取失败，PVC 可能无法绑定，配额可能超限，等等。
