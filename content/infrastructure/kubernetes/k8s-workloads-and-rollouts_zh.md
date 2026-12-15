---
title: "III-C-05 工作负载与滚动发布"
unlisted: true
permalink: notes/kubernetes_and_docker/k8s_workloads_and_rollouts_zh
---

[[k8s-workloads-and-rollouts_en|III-C-05 English]] · [[infrastructure/kubernetes/index|III-C Kubernetes]] · [[kubernetes-and-docker-overview_zh|III-C-01 Kubernetes 与 Docker 总览]]

你很少会手工创建 Pod。通常是你告诉一个 **控制器**（controller）你想要什么（“让这个应用一直跑三份”），它替你创建和替换 Pod。这一篇列出各种控制器，并一步步演示更新一个 Deployment，以及撤销这次更新（**回滚**，rollback）。控制器通过[[k8s-labels-selectors-and-annotations_zh#2. 选择器|III-C-03 选择器]]找到自己的 Pod；扩缩容见 [[k8s-resources-and-autoscaling_zh#3. 扩缩容方式|III-C-09 资源 §3]]。

## 1. 工作负载控制器

| 工作负载 | 作用 |
|---|---|
| ReplicationController | 让固定数量的 Pod 一直运行的老办法 |
| ReplicaSet | 让固定数量的 Pod 一直运行，选择器更好用；通常由 Deployment 管理 |
| Deployment | 管理 ReplicaSet，每次把几个 Pod 换成新版本，还能回滚 |
| StatefulSet | 运行的每个 Pod 都有固定的名字和自己的存储，比如数据库服务器 |
| DaemonSet | 在每台合适的机器上运行一个 Pod，常用于网络、日志或监控 |
| Job | 运行一个任务直到完成，失败了会重试（[[k8s-pod-lifecycle-and-probes_zh#3. 重启策略\|III-C-06 示例]]） |
| CronJob | 按计划创建 Job |

DaemonSet 不一定在每台机器上都运行：平常的放置规则照样适用。`kube-proxy` 通常作为 DaemonSet 运行，这要看集群的网络是怎么搭的。

## 2. Deployment 何时产生新版本

```mermaid
flowchart LR
  D["Deployment mynginx"] -->|"版本 1"| RS1["ReplicaSet（初始镜像）"]
  D -->|"版本 2：spec.template 改变"| RS2["ReplicaSet（更新后的镜像）"]
  RS1 -.->|"滚动期间缩容"| P1["旧 Pod"]
  RS2 -->|"扩容"| P2["新 Pod"]
```

- 当 `spec.template` 改变时（比如换了新镜像），会产生一个新的 **版本**（revision，一个带编号、可以退回去的版本）。
- 扩缩容，或者只改 Deployment 自己的注解，不会产生新版本。
- 回滚带回的是之前的 Pod 模板。它不会撤销外部数据的改动，也不会撤销 Deployment 每一项设置的改动。

参见 [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)。

## 3. 实验：更新并回滚 Deployment

先把 `INITIAL_IMAGE` 和 `UPDATED_IMAGE` 设成两个你知道能用、而且互不相同的 NGINX 镜像标签或摘要。

```bash
: "${INITIAL_IMAGE:?Set an initial NGINX image reference}"
: "${UPDATED_IMAGE:?Set an updated NGINX image reference}"

kubectl create deployment mynginx --image="$INITIAL_IMAGE" --replicas=2
kubectl annotate deployment mynginx \
  kubernetes.io/change-cause="Initial release" --overwrite
kubectl rollout status deployment/mynginx
kubectl rollout history deployment/mynginx

# 先暂停，写好新的说明和镜像后再开始滚动发布。
kubectl rollout pause deployment/mynginx
kubectl annotate deployment mynginx \
  kubernetes.io/change-cause="Update NGINX image" --overwrite
kubectl set image deployment/mynginx nginx="$UPDATED_IMAGE"
kubectl rollout resume deployment/mynginx
kubectl rollout status deployment/mynginx
kubectl rollout history deployment/mynginx
kubectl exec deployment/mynginx -- nginx -v

# 选择版本之前，先查看保留的各个版本。
kubectl rollout history deployment/mynginx --revision=1
kubectl rollout undo deployment/mynginx --to-revision=1
kubectl rollout status deployment/mynginx
kubectl exec deployment/mynginx -- nginx -v

# 清理实验用的 Deployment。
kubectl delete deployment mynginx
```

## 4. change-cause 与 `set image`

- 发布历史里显示的文字来自 `kubernetes.io/change-cause` 注解；普通的 `description` 注解不会出现在那里。
- 这个注解要自己设置；老的 `--record` 选项已经过时了。
- `kubectl set image` 能用在好几种控制器上，但只有 Deployment 会保留可以回滚的版本。单独的 ReplicaSet 或 ReplicationController 不会。
