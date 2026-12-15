---
title: "III-C-06 Pod 生命周期与探针"
unlisted: true
permalink: notes/kubernetes_and_docker/k8s_pod_lifecycle_and_probes_zh
---

[[k8s-pod-lifecycle-and-probes_en|III-C-06 English]] · [[infrastructure/kubernetes/index|III-C Kubernetes]] · [[kubernetes-and-docker-overview_zh|III-C-01 Kubernetes 与 Docker 总览]]

这一篇回答 Pod 出毛病时你会问的问题。它处在什么状态，怎样查出原因？它是怎么关闭的？它的容器什么时候会重启，镜像什么时候会重新下载？**健康探针**（health probe，对容器的定期检查）又是怎样决定它能不能接收流量、要不要重启的？日常的 Pod 命令见 [[k8s-contexts-namespaces-and-pods_zh#2. Pod 命令|III-C-02 上下文与 Pod §2]]；多容器的启动顺序见 [[k8s-init-and-sidecar-containers_zh|III-C-07 Init 容器与边车容器]]。

## 1. Pod 阶段与排错

| 看到了什么 | 它是什么 |
|---|---|
| `Pending`、`Running`、`Succeeded`、`Failed`、`Unknown` | Pod 的 **阶段**（phase），也就是它的总体状态。`Running` 并不代表它已经准备好接收流量。 |
| `CrashLoopBackOff`、`ImagePullBackOff` | 容器在等待的 **原因**：它一直崩溃，或者镜像下载不下来，所以 Kubernetes 每次重试之间等得越来越久 |
| `OOMKilled` | 容器 **被停掉的原因**：它超出了内存上限（见 [[k8s-resources-and-autoscaling_zh#1. requests 与 limits\|III-C-09 资源 §1]]），不是 Pod 阶段 |

出问题时，先看 `kubectl describe pod`、容器日志和 `kubectl logs --previous`（崩溃的那一次运行的日志）。[Pod 生命周期参考](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) 讲了 Pod 的阶段和每个容器的状态有什么不同。

## 2. 终止与宽限期

删除一个 Pod 时，**kubelet**（每台机器上的 Kubernetes 代理程序）先客气地请里面的程序停下来。过了 **宽限期**（grace period，默认 30 秒）之后，它会杀掉还在运行的一切。你设置的任何关闭钩子，也都得在这段时间内跑完。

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

强制删除会把 Pod 从列表里去掉，但不保证程序在它那台机器上真的已经停了。

## 3. 重启策略

| Pod 重启策略 | 容器行为 |
|---|---|
| `Always` | 只要停了就重启；这是默认值，普通 Deployment 的 Pod 必须用它 |
| `OnFailure` | 只有出错停下（非零退出码）时才重启 |
| `Never` | 停了的容器永远不重启 |

- Job 允许 `OnFailure` 或 `Never`。用 `Never` 时，Job 仍然可能另起一个新 Pod 顶替。
- 单独的 Pod 可以用三者中的任何一种。
- 原生边车和较新的按容器设置的重启选项，是“一条策略管整个 Pod”这条规则的例外。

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
| `Always` | 每次启动都去镜像仓库确认这个名字指向哪个镜像；已经下载的部分仍然可以复用 |
| `IfNotPresent` | 只有机器上还没有这个镜像时才下载 |
| `Never` | 只用机器上已有的；没有就失败 |

如果你不设置，`:latest` 标签或不带标签就是 `Always`，其他标签或摘要就是 `IfNotPresent`。这个默认值在对象创建时就定下了；之后你改了镜像名，它也不会自己变。参见 [容器镜像](https://kubernetes.io/docs/concepts/containers/images/)。镜像名和标签的构成见 [[docker-images-and-dockerfiles_zh#1. 镜像名|III-B-01 Docker 镜像 §1]]。

## 5. 健康探针

kubelet 对每个容器分别运行探针。探针有三种：

| 探针 | 失败时的响应 |
|---|---|
| 就绪（readiness，“能接待客人了吗？”） | 把容器标记为未就绪；Pod 通常不再从它的 Service 收到流量 |
| 存活（liveness，“你还活着吗？”） | 停掉容器，并按重启策略重启它 |
| 启动（startup，“启动完了吗？”） | 在应用启动完成之前，先暂停另外两种探针；如果一直失败，容器会被停掉 |

```mermaid
flowchart LR
  ST["启动探针"] -->|"成功"| BOTH["开始就绪和存活探针"]
  ST -->|"失败达到 failureThreshold 次"| KILL["容器被终止，<br/>按策略重启"]
  BOTH --> R{"就绪探针失败？"}
  R -->|是| UN["从 Service 后端中移除<br/>（不重启）"]
  BOTH --> L{"存活探针失败？"}
  L -->|是| KILL
```

探针可以发一个网页请求（HTTP）、打开一个连接（TCP）、在容器里运行一条命令（exec），或者发一个 gRPC 调用。就绪探针失败，本身永远不会让容器重启。参见 [探针配置](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)。

下面是 NGINX 容器定义的一部分：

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
