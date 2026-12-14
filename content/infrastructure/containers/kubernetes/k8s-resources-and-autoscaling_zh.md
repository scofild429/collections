---
title: "III.C.09 Kubernetes 资源与自动扩缩容"
unlisted: true
permalink: notes/kubernetes_and_docker/k8s_resources_and_autoscaling_zh
---

[[k8s-resources-and-autoscaling_en|III.C.09 English]] · [[infrastructure/containers/kubernetes/index|III.C.00 Kubernetes]] · [[kubernetes-and-docker-overview_zh|III.C.01 Kubernetes 与 Docker 总览]]

本篇说明 CPU 与内存的 requests 和 limits 如何起作用，如何用 Metrics Server 查看当前用量，以及三种扩缩容方式（更多 Pod、更大的 Pod、更多节点）。根据 requests，Pod 会被放到哪里，见 [[k8s-scheduling-and-node-placement_zh|III.C.08 调度与节点放置]]。

## 1. requests 与 limits

资源通常按容器配置。在支持的 Kubernetes 版本和功能配置下，也可以在 Pod 级别设置 CPU 和内存；容器级设置不是唯一选择。参见 [Pod 级资源](https://kubernetes.io/docs/tasks/configure-pod-container/assign-pod-level-resources/)。

容器片段：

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
| request | 供调度参考。在容量和 limit 允许时，容器可以使用超过 request 的资源。 |
| CPU limit | 通过**节流（throttling）**强制执行。 |
| 内存 limit | 通过 OOM 处理被动地强制执行，可能导致 `OOMKilled`。节点上其他地方还有空闲内存，并不意味着超出容器的 limit 是安全的。 |

节点压力驱逐是另一个独立机制。参见 [资源管理](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)。

## 2. Metrics Server 与 kubectl top

Metrics Server 为 `kubectl top` 和基于资源的自动扩缩容提供资源指标。它不是完整的监控或历史指标系统。安装前请查看它的兼容性矩阵，以及与 kubelet 连接/TLS 的要求。参见 [Metrics Server 项目](https://github.com/kubernetes-sigs/metrics-server)。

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
| 工作负载水平扩缩 | 修改 `spec.replicas` | Horizontal Pod Autoscaler（HPA） |
| 工作负载垂直扩缩 | 修改资源 requests/limits | Vertical Pod Autoscaler（VPA），需另行安装 |
| 节点扩缩 | 增减节点或改变节点容量 | 节点自动扩缩基础设施 |

- HPA 使用资源指标、自定义指标或外部指标。CPU 利用率目标是相对于 CPU **request** 计算的，所以必须定义相应的 request。
- VPA 按其配置推荐或调整资源 request。是替换 Pod 还是原地调整大小，取决于集群支持和更新模式。

参见 [工作负载自动扩缩](https://kubernetes.io/docs/concepts/workloads/autoscaling/)。

```bash
kubectl scale deployment mynginx --replicas=3
```

- 修改 `replicas` 是水平扩缩，不是垂直扩缩。
- 调整节点大小可能需要替换或重启节点，但只要做好容量和中断规划，也可以在生产中使用。
- 多节点的本地集群仍然共享同一台物理主机的资源。
