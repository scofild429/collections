---
title: "III-C-03 标签与选择器"
unlisted: true
permalink: notes/kubernetes_and_docker/k8s_labels_selectors_and_annotations_zh
---

[[k8s-labels-selectors-and-annotations_en|III-C-03 English]] · [[infrastructure/kubernetes/index|III-C Kubernetes]] · [[kubernetes-and-docker-overview_zh|III-C-01 Kubernetes 与 Docker 总览]]

**标签**（label）是贴在 Kubernetes 对象上的简短名牌，比如 `app: web`。对象之间就是靠它找到彼此的：Deployment 找到它的 Pod，Service 找到要把流量发给哪些 Pod，Pod 找到合适的机器（节点）。**选择器**（selector）是按标签挑对象的搜索规则。

这一篇讲标签、两种选择器写法和它们的运算符，以及 **注解**（annotation），也就是附在对象上的备注。为 Pod 选择 **节点** 见 [[k8s-scheduling-and-node-placement_zh|III-C-08 调度与节点放置]]。

## 1. 标签

标签是一个键加一个值（`app: web`），用来给对象分组、挑选对象。你可以给 Node、Pod、Service 和其他对象贴标签，不只是 Pod。单个容器不能按标签挑，因为 Kubernetes 不把它们当作单独的对象。

```bash
kubectl label node my-second-cluster-worker env=prod
kubectl label node my-second-cluster-worker storage=ssd
kubectl label node my-second-cluster-worker storage-          # 删除该标签
kubectl get pods -l 'app=nginx,environment notin (development)'
```

## 2. 选择器

| 选择器写法 | 使用者 |
|---|---|
| 一份必须完全匹配的简单标签列表 | Service、ReplicationController |
| `matchLabels` 和/或 `matchExpressions` | ReplicaSet、Deployment |
| 自动为你创建 | Job（CronJob 创建 Job） |

能用哪些选择器字段，取决于对象的种类。

下面是 Deployment 选择器的一部分，放在 `spec` 下：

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

这个选择器里的每条规则都必须满足。Deployment 的 Pod 模板里的标签也必须符合这个选择器，否则 Kubernetes 会拒绝它。参见 [标签和选择器](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/)。

## 3. 选择器运算符

| 运算符 | 需要 `values`？ | 匹配条件 |
|---|---|---|
| `In` | 是 | 标签的值是列出的值之一 |
| `NotIn` | 是 | 标签的值不在列表里，**或者根本没有这个标签** |
| `Exists` | 否 | 有这个标签（值是什么都行） |
| `DoesNotExist` | 否 | 没有这个标签 |

节点亲和性另外支持 `Gt` 和 `Lt`（[[k8s-scheduling-and-node-placement_zh#5. 节点亲和性|III-C-08 调度 §5]]）。

## 4. 注解

注解存放关于一个对象的额外信息，比如一段描述，或者给某个工具用的设置。和标签不同，它们不用来挑选任何东西。

| 位置 | 作用在 |
|---|---|
| `metadata.annotations` | 对象本身 |
| `spec.template.metadata.annotations` | Deployment（或类似对象）创建的 Pod |

改动 Deployment 的 Pod 模板里的任何东西，包括注解，都会用新的 Pod 替换旧的（一次 **滚动发布**，rollout）。只改 Deployment 自己的标签和注解则不会（[[k8s-workloads-and-rollouts_zh#2. Deployment 何时产生新版本|III-C-05 工作负载 §2]]）。
