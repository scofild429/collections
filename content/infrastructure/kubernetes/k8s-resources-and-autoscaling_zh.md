---
title: "III-C-09 资源与扩缩容"
unlisted: true
permalink: notes/kubernetes_and_docker/k8s_resources_and_autoscaling_zh
---

[[k8s-resources-and-autoscaling_en|III-C-09 English]] · [[infrastructure/kubernetes/index|III-C Kubernetes]] · [[kubernetes-and-docker-overview_zh|III-C-01 Kubernetes 与 Docker 总览]]

每个容器都要用 CPU 和内存，而机器的资源是有限的。这一篇讲 **requests**（容器保证能拿到的量）和 **limits**（它最多能用的量），怎样用 Metrics Server 看当前用量，以及需求上涨时的三种扩容办法：更多 Pod、更大的 Pod 或更多机器。调度器怎样根据 requests 决定 Pod 放在哪里，见 [[k8s-scheduling-and-node-placement_zh|III-C-08 调度与节点放置]]。

## 1. requests 与 limits

requests 和 limits 通常给每个容器单独设置。较新的 Kubernetes 版本在打开相应功能后，也允许你给整个 Pod 设置 CPU 和内存。参见 [Pod 级资源](https://kubernetes.io/docs/tasks/configure-pod-container/assign-pod-level-resources/)。

下面是容器定义的一部分：

```yaml
resources:
  requests:
    cpu: 100m
    memory: 128Mi
  limits:
    cpu: 500m
    memory: 256Mi
```

| 设置 | 作用 |
|---|---|
| request | 用来决定哪台机器有地方放这个 Pod。如果机器有空余而 limit 也允许，容器可以用得比 request 多。 |
| CPU limit | 超出时，容器会被放慢（**节流**，throttling）。 |
| 内存 limit | 事后才执行：超出的容器会因为内存不足被杀掉，显示为 `OOMKilled`。机器上别处还有空闲内存也救不了它。 |

另外，当一整台机器资源不够时，Kubernetes 可能把 Pod 从它上面挪走（节点压力 **驱逐**，eviction）。参见 [资源管理](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)。

## 2. Metrics Server 与 kubectl top

Metrics Server 收集当前的 CPU 和内存用量，`kubectl top` 和自动扩缩容都靠它。它只知道现在，所以不是一个带历史记录的完整监控系统。安装前先查一下它支持哪些 Kubernetes 版本，以及它连到 kubelet 需要什么（包括它们的证书）。参见 [Metrics Server 项目](https://github.com/kubernetes-sigs/metrics-server)。

```bash
# 便捷安装；为了可重复，请固定一个兼容的版本。
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
kubectl top nodes
kubectl top pods
kubectl top pods --containers
```

## 3. 扩缩容方式

| 类型 | 手动修改 | 自动化 |
|---|---|---|
| 水平（更多 Pod） | 修改 `spec.replicas` | Horizontal Pod Autoscaler（HPA） |
| 垂直（更大的 Pod） | 修改 requests 和 limits | Vertical Pod Autoscaler（VPA），需要另外安装 |
| 更多或更大的机器 | 增减节点，或改变它们的大小 | 节点自动扩缩工具 |

- HPA 可以根据 CPU 和内存扩缩，也可以根据你提供的其他指标扩缩。CPU 目标是 CPU **request** 的一个百分比，所以必须设置 request。
- VPA 按它的设置给出 request 建议或直接修改 request。它是换掉 Pod 还是原地调整大小，要看集群支持什么、你选的是哪种模式。

参见 [工作负载自动扩缩](https://kubernetes.io/docs/concepts/workloads/autoscaling/)。

```bash
kubectl scale deployment mynginx --replicas=3
```

- 修改 `replicas` 是水平扩缩（更多份），不是垂直扩缩（每份更大）。
- 调整机器大小可能意味着替换或重启它。只要事先安排好备用容量和中断时间，实际使用中也没问题。
- 一个有好几个“节点”的本地集群，用的仍然是同一台物理电脑的 CPU 和内存。
