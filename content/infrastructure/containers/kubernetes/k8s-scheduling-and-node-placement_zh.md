---
title: "III.C.08 Kubernetes 调度与节点放置"
unlisted: true
permalink: notes/kubernetes_and_docker/k8s_scheduling_and_node_placement_zh
---

[[k8s-scheduling-and-node-placement_en|III.C.08 English]] · [[infrastructure/containers/kubernetes/index|III.C.00 Kubernetes]] · [[kubernetes-and-docker-overview_zh|III.C.01 Kubernetes 与 Docker 总览]]

本篇说明如何控制 Pod 运行在哪个节点上：直接指定、静态 Pod、`nodeSelector`、节点亲和性，以及污点与容忍。它们都依赖节点**标签**，标签见 [[k8s-labels-selectors-and-annotations_zh|III.C.03 标签、选择器与注解]]。资源请求同样会限制 Pod 能放到哪里（[[k8s-resources-and-autoscaling_zh#1. requests 与 limits|III.C.09 资源 §1]]）。

## 1. 选择机制

| 机制 | 控制的内容 |
|---|---|
| `nodeName` | 直接指定节点，绕过调度器（第 2 节） |
| `nodeSelector` | 硬性要求：所列节点标签必须全部匹配（第 4 节） |
| 必需的节点亲和性 | 硬性要求，标签表达式更丰富（第 5 节） |
| 首选的节点亲和性 | 在可行节点之间按权重表达偏好（第 5 节） |
| 污点与容忍 | Pod 能否容忍节点的调度或驱逐限制（第 6 节） |

```mermaid
flowchart TD
  P["新 Pod"] --> NN{"设置了 spec.nodeName？"}
  NN -->|是| K["该节点上的 kubelet<br/>（绕过调度器）"]
  NN -->|否| F["过滤节点：<br/>nodeSelector、必需亲和性、<br/>未被容忍的污点、资源"]
  F --> S["给剩余节点打分：<br/>首选亲和性权重等"]
  S --> B["绑定到得分最高的节点"]
```

容忍只是**允许**放置；它不会把 Pod 吸引到某个节点，也不保证一定放到那里。工作负载必须运行在专用节点上时，要把它和节点亲和性结合使用。

## 2. 用 nodeName 手动指定

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: nginx-manual
spec:
  nodeName: my-second-cluster-worker2
  containers:
    - name: nginx
      image: nginx:alpine
```

直接指定会绕过调度器的检查，包括 `NoSchedule` 污点。kubelet 仍可能拒绝该 Pod，未被容忍的 `NoExecute` 污点也可能把它驱逐。

## 3. 静态 Pod

静态 Pod 由 kubelet 从配置好的来源直接管理。

- 在 kubeadm 集群上，目录通常是 `/etc/kubernetes/manifests`，但可以配置。
- kubelet 会在 API 中创建一个**镜像 Pod（mirror Pod）**，以便查看。
- 删除镜像 Pod 并不会停止静态 Pod；要修改或删除它的源清单。

参见 [静态 Pod](https://kubernetes.io/docs/tasks/configure-pod-container/static-pod/)。

## 4. nodeSelector

给目标节点打标签：

```bash
kubectl label node my-second-cluster-worker storage=ssd --overwrite
```

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: storage-aware-nginx
spec:
  replicas: 3
  selector:
    matchLabels:
      app: storage-aware-nginx
  template:
    metadata:
      labels:
        app: storage-aware-nginx
    spec:
      nodeSelector:
        storage: ssd
      containers:
        - name: nginx
          image: nginx:alpine
```

`nodeSelector` 的所有条目必须匹配同一个节点。标签匹配并不能越过资源约束或污点。

## 5. 节点亲和性

Pod spec 片段，对 Pod 放在 `spec` 下，对 Deployment 放在 `spec.template.spec` 下：

```yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: storage
              operator: In
              values: [ssd, hdd]
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 10
        preference:
          matchExpressions:
            - key: storage
              operator: In
              values: [ssd]
      - weight: 5
        preference:
          matchExpressions:
            - key: storage
              operator: In
              values: [hdd]
```

| 规则 | 含义 |
|---|---|
| 同一个 term 内的多个表达式 | **与（AND）** |
| 多个必需的 `nodeSelectorTerms` | **或（OR）** |
| 同时设置 `nodeSelector` 和节点亲和性 | 两者都必须满足 |
| `IgnoredDuringExecution` | 之后标签变化不会驱逐已在运行的 Pod |
| 首选规则 | 只参与调度器打分，不保证选中某个节点 |

运算符：`In`、`NotIn`、`Exists` 和 `DoesNotExist` 与标签选择器相同（[[k8s-labels-selectors-and-annotations_zh#3. 选择器运算符|III.C.03 标签 §3]]；`NotIn` 也匹配没有该键的节点）。节点亲和性另外支持：

| 运算符 | 匹配条件 |
|---|---|
| `Gt`、`Lt` | 标签值是整数，且大于或小于指定的整数 |

按可用区选择也用同样的机制，键为 `topology.kubernetes.io/zone`。参见 [将 Pod 分配到节点](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/)。

## 6. 污点与容忍

污点属于 Node；容忍属于 Pod。污点与标签是两回事。

```bash
kubectl taint node my-second-cluster-worker storage=ssd:NoSchedule
kubectl taint node my-second-cluster-worker2 storage=hdd:NoSchedule
kubectl taint node my-second-cluster-worker storage=ssd:NoSchedule-    # 删除该污点
```

| 效果 | 对没有匹配容忍的 Pod 的行为 |
|---|---|
| `NoSchedule` | 阻止新的调度；不驱逐已存在的 Pod |
| `PreferNoSchedule` | 调度器尽量避开该节点 |
| `NoExecute` | 阻止调度，并驱逐已存在的 Pod |

Pod spec 片段：

```yaml
tolerations:
  - key: storage
    operator: Equal
    value: ssd
    effect: NoSchedule
```

- `Equal` 匹配键和值；`Exists` 忽略值。
- 如果指定了 effect，就必须匹配；容忍中省略 effect 时，匹配该键/值的所有效果。
- 每一个相关但未被容忍的污点仍然起作用。
- `tolerationSeconds` 只适用于 `NoExecute`：它限制 Pod 在被驱逐前能容忍该污点多久。省略它表示无限期容忍这个匹配的污点，而不是容忍所有可能的驱逐原因。

参见 [污点和容忍](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/)。
