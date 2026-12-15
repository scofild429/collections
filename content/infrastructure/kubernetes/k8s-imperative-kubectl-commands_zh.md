---
title: "III-C-04 命令式 kubectl"
unlisted: true
permalink: notes/kubernetes_and_docker/k8s_imperative_kubectl_commands_zh
---

[[k8s-imperative-kubectl-commands_en|III-C-04 English]] · [[infrastructure/kubernetes/index|III-C Kubernetes]] · [[kubernetes-and-docker-overview_zh|III-C-01 Kubernetes 与 Docker 总览]]

**清单**（manifest）是一个 YAML 文件，描述你想让 Kubernetes 运行的东西。你不必从头写一份，可以让 `kubectl create` 和类似的命令 `expose` 通过 **试运行**（dry run）帮你写出来：试运行会告诉你会创建什么，但并不真的创建。这一篇讲怎么做，并理清几个容易搞混的端口参数。Service 各端口字段的含义见 [[k8s-services-and-networkpolicy_zh#2. port、targetPort 与 containerPort|III-C-10 Service §2]]。

## 1. 客户端与服务端试运行

| 参数 | 效果 |
|---|---|
| `--dry-run=client -o yaml` | 在你的电脑上写出清单，什么都不创建；集群不会完整地检查它 |
| `--dry-run=server` | 发给集群，用它所有的规则检查一遍，但什么都不保存 |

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

即使是客户端试运行，`kubectl expose deployment` 也要从集群里读出这个 Deployment。所以要先应用 Deployment。在这个例子里，发到 Service 9090 端口的流量会到达应用，应用在 5678 端口上监听。

## 3. kubectl run、create 与 expose 的端口参数

| 参数 | 声明的是 |
|---|---|
| `kubectl run --port`、`kubectl create deployment --port` | 容器监听的端口 |
| `kubectl expose --port` | Service 监听的端口 |
| `kubectl expose --target-port` | 流量转发到的端口。如果不写，它就和 Service 端口一样，而那不一定是容器的端口，所以两者不同时一定要设置。 |

参见 [`kubectl expose`](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_expose/)。

## 4. 指定 NodePort

**NodePort** 类型的 Service 会在集群的每台机器上打开同一个端口。`kubectl expose` 可以用 `--type=NodePort` 建一个，但没法选端口号。可以在清单里设置 `spec.ports[].nodePort`，或者用下面的命令生成 Service：

```bash
kubectl create service nodeport backend-nodeport \
  --tcp=9090:5678 --node-port=30090 \
  --dry-run=client -o yaml
```

检查生成的选择器（Service 靠它按标签找到 Pod）。如果它应该把流量发给第 2 节的 Deployment，就把它改成 `app: backend-deploy`。
