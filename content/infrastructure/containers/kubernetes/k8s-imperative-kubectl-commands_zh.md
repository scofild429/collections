---
title: "III.C.04 命令式 kubectl 与试运行"
unlisted: true
permalink: notes/kubernetes_and_docker/k8s_imperative_kubectl_commands_zh
---

[[k8s-imperative-kubectl-commands_en|III.C.04 English]] · [[infrastructure/containers/kubernetes/index|III.C.00 Kubernetes]] · [[kubernetes-and-docker-overview_zh|III.C.01 Kubernetes 与 Docker 总览]]

本篇介绍如何用 `kubectl create`、`expose` 和试运行（dry run）生成清单，而不必手写，以及几个容易混淆的端口参数。Service 各端口字段的含义见 [[k8s-services-and-networkpolicy_zh#2. port、targetPort 与 containerPort|III.C.10 Service §2]]。

## 1. 客户端与服务端试运行

| 参数 | 效果 |
|---|---|
| `--dry-run=client -o yaml` | 生成清单而不创建对象；不是完整的服务端校验 |
| `--dry-run=server` | 提交一个试运行请求，经过 API 校验和准入处理，但不持久化 |

## 2. 生成并应用 Deployment 和 Service

```bash
kubectl create deployment backend-deploy \
  --image=hashicorp/http-echo \
  --replicas=3 \
  --port=5678 \
  --dry-run=client -o yaml > backend-deploy.yaml

# 先检查并应用生成的 Deployment，再暴露它。
kubectl apply -f backend-deploy.yaml
kubectl expose deployment backend-deploy \
  --type=ClusterIP \
  --port=9090 \
  --target-port=5678 \
  --name=backend-svc \
  --dry-run=client -o yaml > backend-svc.yaml
kubectl apply --dry-run=server -f backend-svc.yaml
kubectl apply -f backend-svc.yaml
```

即使使用客户端试运行，`kubectl expose deployment` 也要读取一个已存在的 Deployment，所以要先应用 Deployment。在这个例子中，发往 Service 端口 9090 的流量会到达应用在 5678 端口上的监听。

## 3. kubectl run、create 与 expose 的端口参数

| 参数 | 声明的是 |
|---|---|
| `kubectl run --port`、`kubectl create deployment --port` | 容器端口 |
| `kubectl expose --port` | Service 端口 |
| `kubectl expose --target-port` | 后端端口。它的默认值是 Service 端口，而不一定是声明的容器端口，所以端口不同时要显式指定。 |

参见 [`kubectl expose`](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_expose/)。

## 4. 指定 NodePort

`kubectl expose` 支持 `--type=NodePort`，但没有参数可以指定具体的节点端口。可以在清单中设置 `spec.ports[].nodePort`，或用下面的命令生成 Service：

```bash
kubectl create service nodeport backend-nodeport \
  --tcp=9090:5678 --node-port=30090 \
  --dry-run=client -o yaml
```

检查生成的选择器；如果它应当指向第 2 节的 Deployment，把它改成 `app: backend-deploy`。
