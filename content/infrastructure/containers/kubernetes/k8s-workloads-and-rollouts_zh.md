---
title: "III.C.05 Kubernetes 工作负载与滚动发布"
unlisted: true
permalink: notes/kubernetes_and_docker/k8s_workloads_and_rollouts_zh
---

[[k8s-workloads-and-rollouts_en|III.C.05 English]] · [[infrastructure/containers/kubernetes/index|III.C.00 Kubernetes]] · [[kubernetes-and-docker-overview_zh|III.C.01 Kubernetes 与 Docker 总览]]

本篇介绍替你创建和替换 Pod 的各种控制器，以及一次动手的 Deployment 更新与回滚。控制器通过[[k8s-labels-selectors-and-annotations_zh#2. 选择器|III.C.03 选择器]]找到自己的 Pod；扩缩容见 [[k8s-resources-and-autoscaling_zh#3. 扩缩容方式|III.C.09 资源 §3]]。

## 1. 工作负载控制器

| 工作负载 | 作用 |
|---|---|
| ReplicationController | 维持指定数量 Pod 的旧式控制器 |
| ReplicaSet | 维持副本数，支持更丰富的选择器；通常由 Deployment 管理 |
| Deployment | 管理 ReplicaSet、滚动更新和 Pod 模板的回滚 |
| StatefulSet | 管理具有稳定身份和存储关联的 Pod |
| DaemonSet | 在每个符合条件的节点上运行一个 Pod，常用于网络、日志或监控 |
| Job | 运行任务直到完成，带重试行为（[[k8s-pod-lifecycle-and-probes_zh#3. 重启策略\|III.C.06 示例]]） |
| CronJob | 按计划创建 Job |

DaemonSet 不一定在每个节点上运行：调度约束仍然适用。`kube-proxy` 通常以 DaemonSet 部署，具体取决于集群的网络实现。

## 2. Deployment 何时产生新版本

```mermaid
flowchart LR
  D["Deployment mynginx"] -->|"版本 1"| RS1["ReplicaSet（初始镜像）"]
  D -->|"版本 2：spec.template 改变"| RS2["ReplicaSet（更新后的镜像）"]
  RS1 -.->|"滚动期间缩容"| P1["旧 Pod"]
  RS2 -->|"扩容"| P2["新 Pod"]
```

- 当 `spec.template` 改变（例如更新镜像）时，会产生一个新版本（revision）。
- 只扩缩容或只修改顶层注解，不会产生新版本。
- 回滚恢复的是保留下来的 Pod 模板，而不是外部数据或 Deployment 的每个字段。

参见 [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)。

## 3. 实验：更新并回滚 Deployment

先把 `INITIAL_IMAGE` 和 `UPDATED_IMAGE` 设为两个经过测试、互不相同的 NGINX 镜像标签或摘要。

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

- 历史中的说明来自 `kubernetes.io/change-cause`；普通的 `description` 注解不起作用。
- 使用显式注解，而不是已过时的 `--record` 做法。
- `kubectl set image` 支持多种工作负载类型，但 Deployment 的版本管理不同于直接更新一个裸 ReplicaSet 或 ReplicationController。
