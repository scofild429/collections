---
title: "III.C.02 Kubernetes 上下文、命名空间与 Pod"
unlisted: true
permalink: notes/kubernetes_and_docker/k8s_contexts_namespaces_and_pods_zh
---

[[k8s-contexts-namespaces-and-pods_en|III.C.02 English]] · [[infrastructure/containers/kubernetes/index|III.C.00 Kubernetes]] · [[kubernetes-and-docker-overview_zh|III.C.01 Kubernetes 与 Docker 总览]]

本篇说明 `kubectl` 命令作用在哪里（集群、用户、命名空间），以及最小可部署单元 Pod 的日常命令。Pod 为什么卡住或不断重启，见 [[k8s-pod-lifecycle-and-probes_zh#1. Pod 阶段与排错|III.C.06 Pod 生命周期 §1]]。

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

Pod 是最小的可部署单元。它的各个容器共享网络，并可以共享挂载的卷。下面命令中的 `POD` 和 `CONTAINER` 分别代表 Pod 名称和容器名称。

| 任务 | 命令 |
|---|---|
| 从清单创建 | `kubectl apply -f pod.yaml` |
| 列出 | `kubectl get pods`、`kubectl get pods -o wide` |
| 详情与事件 | `kubectl describe pod POD` |
| 日志 | `kubectl logs POD`（加 `-c CONTAINER` 指定容器，`-f` 持续跟踪，`--previous` 查看上一次崩溃的实例） |
| 进入 shell | `kubectl exec -it POD -- /bin/sh`（可加 `-c CONTAINER`） |
| 删除 | `kubectl delete pod POD` |

```bash
kubectl apply -f pod.yaml
kubectl get pods
kubectl get pods -o wide
kubectl describe pod POD
kubectl logs POD
kubectl logs POD -c CONTAINER
kubectl logs -f POD
kubectl logs POD -c CONTAINER --previous
kubectl exec -it POD -- /bin/sh
kubectl exec -it POD -c CONTAINER -- /bin/sh
kubectl delete pod POD
```

- 所请求的 shell 必须存在于镜像中。精简镜像可能根本没有 shell。
- 被删除的 Pod 可能会由工作负载控制器重新创建（见 [[k8s-workloads-and-rollouts_zh|III.C.05 工作负载与滚动发布]]）。
