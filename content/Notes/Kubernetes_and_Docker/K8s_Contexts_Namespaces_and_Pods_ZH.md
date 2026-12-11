---
title: "Kubernetes 上下文、命名空间与 Pod"
unlisted: true
---

# Kubernetes 上下文、命名空间与 Pod

English version: [[K8s_Contexts_Namespaces_and_Pods_EN]] · 总览：[[Kubernetes_and_Docker_Overview_ZH|Kubernetes 与 Docker 总览]]

本篇说明 `kubectl` 命令作用在哪里（集群、用户、命名空间），以及最小可部署单元 Pod 的日常命令。Pod 为什么卡住或不断重启，见 [[K8s_Pod_Lifecycle_and_Probes_ZH#1. Pod 阶段与排错|Pod 生命周期 §1]]。

## 1. 上下文与命名空间

```mermaid
flowchart LR
  KC["kubeconfig"] --> CTX["上下文（context）"]
  CTX --> CL["集群引用"]
  CTX --> US["用户引用（凭据）"]
  CTX --> NS["默认命名空间"]
```

kubeconfig 中的一个上下文把集群引用、用户引用和默认命名空间组合在一起。修改它的命名空间不会改变集群或凭据。在命名空间中创建资源之前，该命名空间必须已经存在。

```bash
kubectl config current-context
kubectl create namespace app1-ns
kubectl config set-context --current --namespace=app1-ns
kubectl get pods -n app1-ns
kubectl get pods --all-namespaces
```

## 2. Pod 命令

Pod 是最小的可部署单元。它的各个容器共享网络，并可以共享挂载的卷。

| 任务 | 命令 |
|---|---|
| 从清单创建 | `kubectl apply -f pod.yaml` |
| 列出 | `kubectl get pods`、`kubectl get pods -o wide` |
| 详情与事件 | `kubectl describe pod <pod-name>` |
| 日志 | `kubectl logs <pod-name>`（加 `-c <container-name>` 指定容器，`-f` 持续跟踪，`--previous` 查看上一次崩溃的实例） |
| 进入 shell | `kubectl exec -it <pod-name> -- /bin/sh`（可加 `-c <container-name>`） |
| 删除 | `kubectl delete pod <pod-name>` |

```bash
kubectl apply -f pod.yaml
kubectl get pods
kubectl get pods -o wide
kubectl describe pod <pod-name>
kubectl logs <pod-name>
kubectl logs <pod-name> -c <container-name>
kubectl logs -f <pod-name>
kubectl logs <pod-name> -c <container-name> --previous
kubectl exec -it <pod-name> -- /bin/sh
kubectl exec -it <pod-name> -c <container-name> -- /bin/sh
kubectl delete pod <pod-name>
```

- 所请求的 shell 必须存在于镜像中。精简镜像可能根本没有 shell。
- 被删除的 Pod 可能会由工作负载控制器重新创建（见 [[K8s_Workloads_and_Rollouts_ZH|工作负载与滚动发布]]）。
