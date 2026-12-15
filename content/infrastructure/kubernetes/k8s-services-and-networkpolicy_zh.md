---
title: "III-C-10 Service 网络"
unlisted: true
permalink: notes/kubernetes_and_docker/k8s_services_and_networkpolicy_zh
---

[[k8s-services-and-networkpolicy_en|III-C-10 English]] · [[infrastructure/kubernetes/index|III-C Kubernetes]] · [[kubernetes-and-docker-overview_zh|III-C-01 Kubernetes 与 Docker 总览]]

Pod 来来去去，每个新 Pod 都会拿到一个新地址。**Service** 解决了这个问题：它给一组不断变化的 Pod 一个固定的地址，就像公司的总机号码，打过去总能找到当班的人。这一篇讲 Service、三个端口字段的意思，以及 **NetworkPolicy** 怎样限制哪些 Pod 能和哪些 Pod 说话。从集群外面进来的 HTTP 路由见 [[k8s-ingress_zh|III-C-11 Ingress]]；用命令行生成 Service 见 [[k8s-imperative-kubectl-commands_zh|III-C-04 命令式 kubectl]]。

## 1. Service

Service 站在一组目的地前面，这些目的地通常是由[[k8s-labels-selectors-and-annotations_zh#2. 选择器|III-C-03 标签选择器]]挑出来的 Pod。大多数 Service 都有一个固定的内部 IP 地址和一个 DNS 名称。例外是无头 Service（`clusterIP: None`）和 `ExternalName`。流量怎样分给各个 Pod 取决于具体设置，不一定完全平均。参见 [Service](https://kubernetes.io/docs/concepts/services-networking/service/)。

| 类型 | 用途 |
|---|---|
| `ClusterIP` | 默认类型；一个只能在集群内部访问的地址 |
| `NodePort` | 在机器上打开一个端口，通常在 30000 到 32767 之间 |
| `LoadBalancer` | 向云平台或其他提供方要一个负载均衡器放在前面 |
| `ExternalName` | 只是外部名字的一个 DNS 别名；它不转发流量，也没有自己的地址 |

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
| `targetPort` | 流量被送到的 Pod 端口（一个数字，或容器端口的名字） |
| `containerPort` | 在 Pod 定义里记下一个端口，可以给它起名字；它不会让任何东西开始监听，也不会在机器上打开端口 |

这三个数字不必相同。一个数字各不相同的完整例子见 [[k8s-imperative-kubectl-commands_zh#2. 生成并应用 Deployment 和 Service|III-C-04 命令式 kubectl §2]]。

## 3. NetworkPolicy

NetworkPolicy 是给 Pod 用的防火墙规则。它挑出所在命名空间里的 Pod，并规定允许哪些进来的（**入站**，ingress）和出去的（**出站**，egress）流量。

- 只有集群的网络插件支持它时才起作用；否则它会被悄悄忽略。
- 如果某个方向上没有策略管着一个 Pod，这个方向的流量全部允许。
- 当几条策略同时适用时，只要其中任何一条允许，就是允许。

参见 [NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/)。

示例：挡住进入当前命名空间里每个 Pod 的所有流量，除非另有策略允许。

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
