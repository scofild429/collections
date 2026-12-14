---
title: "III.C.10 Kubernetes Service 与 NetworkPolicy"
unlisted: true
permalink: notes/kubernetes_and_docker/k8s_services_and_networkpolicy_zh
---

[[k8s-services-and-networkpolicy_en|III.C.10 English]] · [[infrastructure/containers/kubernetes/index|III.C.00 Kubernetes]] · [[kubernetes-and-docker-overview_zh|III.C.01 Kubernetes 与 Docker 总览]]

本篇说明 Service 怎样给一组不断变化的 Pod 提供一个稳定的地址、三个端口字段分别是什么意思，以及 NetworkPolicy 如何限制 Pod 之间的流量。从集群外部进来的 HTTP 路由见 [[k8s-ingress_zh|III.C.11 Ingress]]；用命令行生成 Service 见 [[k8s-imperative-kubectl-commands_zh|III.C.04 命令式 kubectl]]。

## 1. Service

Service 为一组后端端点（通常是由[[k8s-labels-selectors-and-annotations_zh#2. 选择器|III.C.03 标签选择器]]选出的 Pod）提供稳定的抽象。大多数 Service 有稳定的虚拟 IP 和 DNS 名称；无头 Service（`clusterIP: None`）和 `ExternalName` 是例外。流量如何分配取决于具体实现和策略，不一定完全均匀。参见 [Service](https://kubernetes.io/docs/concepts/services-networking/service/)。

| 类型 | 用途 |
|---|---|
| `ClusterIP` | 默认类型；提供集群内部的虚拟 IP |
| `NodePort` | 在节点上开放一个端口，通常在 30000–32767 范围内 |
| `LoadBalancer` | 向支持的实现申请一个负载均衡器 |
| `ExternalName` | 返回一个 DNS 别名；不代理流量，也不分配虚拟 IP |

## 2. port、targetPort 与 containerPort

```mermaid
flowchart LR
  C["集群内的客户端"] -->|"Service IP : port（如 9090）"| S["Service"]
  S -->|"targetPort（如 5678）"| P["Pod：在 5678 上监听的进程"]
  P -.-|"containerPort 5678：仅用于说明 / 命名"| P
```

| 字段 | 含义 |
|---|---|
| `port` | Service 监听的端口 |
| `targetPort` | 流量被转发到的后端端口（数字或容器端口的名字） |
| `containerPort` | 在 Pod spec 中说明一个端口并可为其命名；它不会启动监听，也不会发布主机端口 |

这些数字不必都相同。一个数字各不相同的完整例子见 [[k8s-imperative-kubectl-commands_zh#2. 生成并应用 Deployment 和 Service|III.C.04 命令式 kubectl §2]]。

## 3. NetworkPolicy

NetworkPolicy 选择其所在命名空间中的 Pod，并定义允许的入站和/或出站流量。

- 需要兼容的网络插件才能生效。
- 如果没有策略在某个方向上隔离某个 Pod，该方向的流量默认是允许的。
- 适用的各条允许规则是叠加的。

参见 [NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/)。

示例：拒绝当前命名空间中所有 Pod 的入站流量，除非另有策略允许。

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
spec:
  podSelector: {}
  policyTypes:
    - Ingress
```
