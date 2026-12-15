---
title: "III-C-02 上下文与 Pod"
unlisted: true
permalink: notes/kubernetes_and_docker/k8s_contexts_namespaces_and_pods_zh
---

[[k8s-contexts-namespaces-and-pods_en|III-C-02 English]] · [[infrastructure/kubernetes/index|III-C Kubernetes]] · [[kubernetes-and-docker-overview_zh|III-C-01 Kubernetes 与 Docker 总览]]

`kubectl` 是你用来控制 Kubernetes 的命令。这一篇讲它怎么知道要在 *哪里* 动手（哪个集群、以哪个用户身份、在哪个命名空间），并列出 **Pod** 的日常命令，Pod 是 Kubernetes 运行的最小单位。Pod 为什么卡住或者不断重启，见 [[k8s-pod-lifecycle-and-probes_zh#1. Pod 阶段与排错|III-C-06 Pod 生命周期 §1]]。

## 1. 上下文与命名空间

```mermaid
flowchart LR
  KC["kubeconfig"] --> CTX["上下文（context）"]
  CTX --> CL["集群引用"]
  CTX --> US["用户引用（凭据）"]
  CTX --> NS["默认命名空间"]
```

kubeconfig 文件里的一个 **上下文**（context）把三样东西捆在一起：用哪个集群、哪个用户，以及默认用哪个命名空间。**命名空间**（namespace）就像集群里的一个文件夹，把一个团队或一个应用的对象和别人的分开。改一个上下文的命名空间，不会改变它的集群或登录身份。一个命名空间必须先存在，你才能在里面创建东西。

```bash
kubectl config current-context
kubectl create namespace app1-ns
kubectl config set-context --current --namespace=app1-ns
kubectl get pods -n app1-ns
kubectl get pods --all-namespaces
```

## 2. Pod 命令

Pod 是 Kubernetes 运行的最小单位：一个或多个总是在同一台机器上一起运行的容器。它们共用一个网络地址，还可以共用文件夹（卷）。下面的命令里，把 `POD` 和 `CONTAINER` 换成 Pod 名称和容器名称。

| 任务 | 命令 |
|---|---|
| 从清单创建 | `kubectl apply -f pod.yaml` |
| 列出 | `kubectl get pods`、`kubectl get pods -o wide` |
| 详情与事件 | `kubectl describe pod POD` |
| 日志 | `kubectl logs POD`（加 `-c CONTAINER` 看某一个容器，`-f` 持续跟着看，`--previous` 看上一次崩溃的那个实例） |
| 在里面开一个 shell | `kubectl exec -it POD -- /bin/sh`（可加 `-c CONTAINER`） |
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

- 你要的 shell 必须在镜像里存在。很小的镜像可能根本没有 shell。
- 如果有控制器在管这个 Pod（比如一个 Deployment），你删掉它之后，控制器可能直接再起一个新的（见 [[k8s-workloads-and-rollouts_zh|III-C-05 工作负载与滚动发布]]）。
