---
title: "III.C.03 Kubernetes 标签、选择器与注解"
unlisted: true
permalink: notes/kubernetes_and_docker/k8s_labels_selectors_and_annotations_zh
---

[[k8s-labels-selectors-and-annotations_en|III.C.03 English]] · [[infrastructure/containers/kubernetes/index|III.C.00 Kubernetes]] · [[kubernetes-and-docker-overview_zh|III.C.01 Kubernetes 与 Docker 总览]]

标签是 Kubernetes 对象彼此找到对方的方式：Deployment 找到它的 Pod，Service 找到它的后端，Pod 找到合适的节点。本篇介绍标签、两种选择器写法及其运算符，以及注解。为 Pod 选择**节点**见 [[k8s-scheduling-and-node-placement_zh|III.C.08 调度与节点放置]]。

## 1. 标签

标签是用于分组和选择 Kubernetes 对象的键值元数据。它们可以加在 Node、Pod、Service 及其他对象上，并不限于 Pod。容器不是可以单独选择的 API 对象。

```bash
kubectl label node my-second-cluster-worker env=prod
kubectl label node my-second-cluster-worker storage=ssd
kubectl label node my-second-cluster-worker storage-          # 删除该标签
kubectl get pods -l 'app=nginx,environment notin (development)'
```

## 2. 选择器

| 选择器写法 | 使用者 |
|---|---|
| 简单的基于等值的映射 | Service、ReplicationController |
| `matchLabels` 和/或 `matchExpressions` | ReplicaSet、Deployment |
| 自动生成 | Job（CronJob 创建 Job） |

支持哪些选择器字段取决于具体的 API 资源。

Deployment 选择器片段，放在 `spec` 下：

```yaml
selector:
  matchLabels:
    app: nginx
  matchExpressions:
    - key: environment
      operator: NotIn
      values: [development]
    - key: tier
      operator: Exists
    - key: debug
      operator: DoesNotExist
```

该选择器中的所有条件都必须满足，并且 Pod 模板的标签必须符合它。参见 [标签和选择器](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/)。

## 3. 选择器运算符

| 运算符 | 需要 `values`？ | 匹配条件 |
|---|---|---|
| `In` | 是 | 标签值属于该集合 |
| `NotIn` | 是 | 标签值不在该集合中，**或者没有这个键** |
| `Exists` | 否 | 存在该标签键 |
| `DoesNotExist` | 否 | 不存在该标签键 |

节点亲和性另外支持 `Gt` 和 `Lt`（[[k8s-scheduling-and-node-placement_zh#5. 节点亲和性|III.C.08 调度 §5]]）。

## 4. 注解

注解存放描述性的或特定工具使用的元数据。

| 位置 | 作用对象 |
|---|---|
| `metadata.annotations` | 对象本身 |
| `spec.template.metadata.annotations` | 工作负载创建的 Pod |

修改 Deployment 的 Pod 模板会触发滚动发布；只修改其顶层元数据则不会（[[k8s-workloads-and-rollouts_zh#2. Deployment 何时产生新版本|III.C.05 工作负载 §2]]）。
