---
title: "III.C.06 Kubernetes Pod 生命周期、重启与探针"
unlisted: true
permalink: notes/kubernetes_and_docker/k8s_pod_lifecycle_and_probes_zh
---

[[k8s-pod-lifecycle-and-probes_en|III.C.06 English]] · [[infrastructure/containers/kubernetes/index|III.C.00 Kubernetes]] · [[kubernetes-and-docker-overview_zh|III.C.01 Kubernetes 与 Docker 总览]]

本篇说明 Pod 处于什么状态以及如何排错、它如何关闭、容器何时被重启或重新拉取镜像，以及健康探针如何决定就绪与重启。日常的 Pod 命令见 [[k8s-contexts-namespaces-and-pods_zh#2. Pod 命令|III.C.02 上下文与 Pod §2]]；多容器的启动顺序见 [[k8s-init-and-sidecar-containers_zh|III.C.07 Init 容器与边车容器]]。

## 1. Pod 阶段与排错

| 看到的内容 | 它是什么 |
|---|---|
| `Pending`、`Running`、`Succeeded`、`Failed`、`Unknown` | Pod 的**阶段**。`Running` 并不意味着已就绪。 |
| `CrashLoopBackOff`、`ImagePullBackOff` | 容器显示的等待/退避**原因** |
| `OOMKilled` | 容器的**终止原因**（超出内存 limit，见 [[k8s-resources-and-autoscaling_zh#1. requests 与 limits\|III.C.09 资源 §1]]），不是 Pod 阶段 |

先用 `kubectl describe pod`、容器日志和 `kubectl logs --previous` 排查。[Pod 生命周期参考](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) 说明了 Pod 阶段与容器状态的区别。

## 2. 终止与宽限期

默认的终止宽限期是 30 秒。kubelet 通常先请求优雅关闭，宽限期过后再强制停止剩余进程。生命周期钩子也占用这段时间。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: nginx-graceful
spec:
  terminationGracePeriodSeconds: 30
  containers:
    - name: nginx
      image: nginx:alpine
```

```bash
kubectl delete pod nginx-graceful
# 强制删除会立即移除 API 对象，不等待关闭确认。
kubectl delete pod mypod --force --grace-period=0
```

强制删除并不能保证节点上的进程已经停止。

## 3. 重启策略

| Pod 重启策略 | 容器行为 |
|---|---|
| `Always` | 任何退出后都重启；默认值，普通 Deployment 的 Pod 必须用它 |
| `OnFailure` | 非零退出后重启 |
| `Never` | 不重启已终止的容器 |

- Job 允许 `OnFailure` 或 `Never`。使用 `Never` 时，Job 控制器仍可能创建替代的 Pod。
- 独立的 Pod 可以使用三者中的任何一种。
- 原生边车和较新的按容器重启功能，是纯 Pod 级模型的例外。

参见 [Pod 生命周期](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)。

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: batch-job-example
spec:
  backoffLimit: 3
  template:
    spec:
      restartPolicy: OnFailure
      containers:
        - name: processor
          image: busybox:stable
          command: [sh, -c, "echo Processing complete"]
```

## 4. 镜像拉取策略

| 策略 | 行为 |
|---|---|
| `Always` | 每次启动都解析镜像引用；已缓存的内容仍可复用 |
| `IfNotPresent` | 只有本地没有该镜像时才拉取 |
| `Never` | 只使用本地内容；没有则失败 |

未指定时，`:latest` 或不带标签默认为 `Always`；其他标签或摘要默认为 `IfNotPresent`。默认值在对象创建时确定，之后镜像引用变化时不会自动改变。参见 [容器镜像](https://kubernetes.io/docs/concepts/containers/images/)。镜像名和标签的构成见 [[docker-images-and-dockerfiles_zh#1. 镜像名|III.B.01 Docker 镜像 §1]]。

## 5. 健康探针

探针由 kubelet 针对单个容器执行。

| 探针 | 失败时的响应 |
|---|---|
| 就绪（readiness） | 把容器标记为未就绪；Pod 通常不再接收 Service 流量 |
| 存活（liveness） | 终止容器，并按重启策略重启 |
| 启动（startup） | 启动成功之前暂缓就绪/存活探针；反复失败会触发终止 |

```mermaid
flowchart LR
  ST["启动探针"] -->|"成功"| BOTH["开始就绪和存活探针"]
  ST -->|"失败达到 failureThreshold 次"| KILL["容器被终止，<br/>按策略重启"]
  BOTH --> R{"就绪探针失败？"}
  R -->|是| UN["从 Service 后端中移除<br/>（不重启）"]
  BOTH --> L{"存活探针失败？"}
  L -->|是| KILL
```

探针的处理方式包括 HTTP、TCP、exec 命令和 gRPC。就绪探针失败本身不会重启容器。参见 [探针配置](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)。

NGINX 的容器片段：

```yaml
ports:
  - name: http
    containerPort: 80
startupProbe:
  httpGet:
    path: /
    port: http
  periodSeconds: 5
  failureThreshold: 30
readinessProbe:
  httpGet:
    path: /
    port: http
  periodSeconds: 5
livenessProbe:
  httpGet:
    path: /
    port: http
  periodSeconds: 10
```
