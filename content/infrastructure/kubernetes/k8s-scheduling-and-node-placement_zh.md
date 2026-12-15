---
title: "III-C-08 Pod 调度"
unlisted: true
permalink: notes/kubernetes_and_docker/k8s_scheduling_and_node_placement_zh
---

[[k8s-scheduling-and-node-placement_en|III-C-08 English]] · [[infrastructure/kubernetes/index|III-C Kubernetes]] · [[kubernetes-and-docker-overview_zh|III-C-01 Kubernetes 与 Docker 总览]]

平常，**调度器**（scheduler）会自己给每个 Pod 挑一台机器（**节点**，node）。这一篇讲怎样影响这个选择：直接点名节点、静态 Pod、`nodeSelector`、节点亲和性，以及污点与容忍。它们都靠节点的 **标签**，标签见 [[k8s-labels-selectors-and-annotations_zh|III-C-03 标签、选择器与注解]]。资源请求也会限制 Pod 能放到哪里（[[k8s-resources-and-autoscaling_zh#1. requests 与 limits|III-C-09 资源 §1]]）。

## 1. 选择机制

| 机制 | 控制的内容 |
|---|---|
| `nodeName` | 把 Pod 放在这个指定的节点上，跳过调度器（第 2 节） |
| `nodeSelector` | 必须满足：节点要有所有这些标签（第 4 节） |
| 必需的节点亲和性 | 必须满足，标签规则更灵活（第 5 节） |
| 首选的节点亲和性 | 在合适的节点之间，按权重表达“最好能这样”（第 5 节） |
| 污点与容忍 | 节点可以把 Pod 挡在外面；Pod 可以声明自己能接受（第 6 节） |

```mermaid
flowchart TD
  P["新 Pod"] --> NN{"设置了 spec.nodeName？"}
  NN -->|是| K["该节点上的 kubelet<br/>（绕过调度器）"]
  NN -->|否| F["过滤节点：<br/>nodeSelector、必需亲和性、<br/>未被容忍的污点、资源"]
  F --> S["给剩余节点打分：<br/>首选亲和性权重等"]
  S --> B["绑定到得分最高的节点"]
```

容忍只是 **允许** Pod 放到某个节点上；它不会把 Pod 拉过去，也不保证一定落在那里。如果一个应用必须只跑在给它预留的节点上，就把容忍和节点亲和性一起用。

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

点名节点会跳过调度器的所有检查，包括 `NoSchedule` 污点。那个节点的 kubelet 仍然可能拒绝这个 Pod，Pod 不容忍的 `NoExecute` 污点也仍然可能把它赶走。

## 3. 静态 Pod

静态 Pod 由某一个节点的 kubelet 直接运行，来源是固定位置里的文件，不经过 Kubernetes 的其他部分。

- 在 kubeadm 集群上，这个文件夹通常是 `/etc/kubernetes/manifests`，但可以改。
- kubelet 会在 API 里创建一个 **镜像 Pod**（mirror Pod），这样你就能用 `kubectl` 看到静态 Pod。
- 删除镜像 Pod 并不会停掉静态 Pod。要停掉它，就修改或删除它的文件。

参见 [静态 Pod](https://kubernetes.io/docs/tasks/configure-pod-container/static-pod/)。

## 4. nodeSelector

给你想要的节点打上标签：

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

一个节点必须符合 `nodeSelector` 的每一条。即使标签对上了，如果空间不够（CPU、内存）或者有污点，Pod 仍然放不上去。

### 4.1 让 Pod 跑在正确的 CPU 架构上

每个节点本来就带着标明操作系统和 CPU 架构的[常用标签](https://kubernetes.io/docs/reference/labels-annotations-taints/)。把它们显示成额外的列：

```bash
kubectl get nodes -L kubernetes.io/arch,kubernetes.io/os
```

如果一个 Pod 的镜像只有 amd64 版本，就在 Pod 定义里加上限制：

```yaml
spec:
  nodeSelector:
    kubernetes.io/os: linux
    kubernetes.io/arch: amd64
```

对 Deployment，把 `nodeSelector` 放在 `spec.template.spec` 下面，和上面的例子一样。要用 ARM64，把架构的值改成 `arm64`。

调度器一般不会在安排 Pod 之前检查镜像支持哪些平台。多平台镜像让容器运行时自己挑出相符的版本（[[docker-multi-platform-images_zh#2. 一个标签，多个镜像|III-B-03 多架构镜像 第 2 节]]）；只支持一个平台的工作负载，就需要这样一条规则。需要 AVX2 之类 CPU 功能的工作负载，可能要额外的节点标签和亲和性规则（第 5 节），因为架构标签看不出节点有哪些扩展指令（[[cpu-instruction-set-extensions_zh#3. x86-64 功能级别|VII-I-03 CPU 扩展指令 第 3 节]]）。

## 5. 节点亲和性

下面是 Pod 定义的一部分。单独的 Pod 把它放在 `spec` 下，Deployment 放在 `spec.template.spec` 下：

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
| 同一个 term 里的多个表达式 | 必须全部满足（**与**，AND） |
| 多个必需的 `nodeSelectorTerms` | 满足任何一个就行（**或**，OR） |
| 同时设置 `nodeSelector` 和节点亲和性 | 两者都必须满足 |
| `IgnoredDuringExecution` | 如果节点的标签之后变了，已经在上面运行的 Pod 留下不动 |
| 首选规则 | 调度器比较节点时给符合的节点加分；不保证一定选中 |

运算符：`In`、`NotIn`、`Exists` 和 `DoesNotExist` 与标签选择器相同（[[k8s-labels-selectors-and-annotations_zh#3. 选择器运算符|III-C-03 标签 §3]]；`NotIn` 也匹配没有该键的节点）。节点亲和性另外支持：

| 运算符 | 匹配条件 |
|---|---|
| `Gt`、`Lt` | 标签的值是一个整数，比给定的数大或者小 |

选可用区（比如几个数据中心中的一个）也是同样的办法，用 `topology.kubernetes.io/zone` 标签。参见 [将 Pod 分配到节点](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/)。

## 6. 污点与容忍

**污点**（taint）是节点上一块“闲人免进”的牌子；Pod 上的 **容忍**（toleration）表示“这块牌子管不到我”。污点加在 Node 上，容忍加在 Pod 上，污点和标签是两回事。

```bash
kubectl taint node my-second-cluster-worker storage=ssd:NoSchedule
kubectl taint node my-second-cluster-worker2 storage=hdd:NoSchedule
kubectl taint node my-second-cluster-worker storage=ssd:NoSchedule-    # 删除该污点
```

| 效果 | 对没有对应容忍的 Pod 会怎样 |
|---|---|
| `NoSchedule` | 不再往那里放新的 Pod；已经在运行的 Pod 留下 |
| `PreferNoSchedule` | 调度器尽量避开这个节点 |
| `NoExecute` | 不放新 Pod，已经在运行的 Pod 也会被赶走（**驱逐**，evicted） |

下面是 Pod 定义的一部分：

```yaml
tolerations:
  - key: storage
    operator: Equal
    value: ssd
    effect: NoSchedule
```

- `Equal` 要求键和值都对上；`Exists` 只要键对上就行。
- 如果容忍写了 effect，就必须对上。如果没写 effect，它就覆盖这个键和值的所有效果。
- 节点上 Pod 不容忍的任何其他污点，仍然会把它挡在外面。
- `tolerationSeconds` 只对 `NoExecute` 有用：它是污点出现后，Pod 在被驱逐前还能留多久。不写的话，就这个污点而言 Pod 会一直留着；但别的原因仍然可能把它赶走。

参见 [污点和容忍](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/)。
