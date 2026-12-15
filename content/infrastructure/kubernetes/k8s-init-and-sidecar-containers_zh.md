---
title: "III-C-07 Init 容器与边车"
unlisted: true
permalink: notes/kubernetes_and_docker/k8s_init_and_sidecar_containers_zh
---

[[k8s-init-and-sidecar-containers_en|III-C-07 English]] · [[infrastructure/kubernetes/index|III-C Kubernetes]] · [[kubernetes-and-docker-overview_zh|III-C-01 Kubernetes 与 Docker 总览]]

一个 Pod 里可以放不止一个容器。这一篇讲几种常见的用法：**init 容器**，在你的应用启动之前运行并结束（比如等数据库起来）；以及在你的应用旁边一起运行的辅助容器（**边车**、**大使** 和 **适配器**）。Pod 整体怎样启动、停止和重启，见 [[k8s-pod-lifecycle-and-probes_zh|III-C-06 Pod 生命周期、重启与探针]]。

## 1. 启动顺序

```mermaid
flowchart LR
  I1["Init 容器 1"] -->|"以 0 退出"| I2["Init 容器 2"]
  I2 -->|"以 0 退出"| APP["应用容器<br/>+ 传统边车<br/>一起启动"]
  NS["原生边车<br/>（restartPolicy: Always 的 init 容器）"] -.->|"先启动，持续运行"| APP
```

## 2. Init 容器

普通的 init 容器一个接一个地运行，每一个都必须成功结束，应用容器才会启动。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: init-demo
spec:
  initContainers:
    - name: check-api
      image: curlimages/curl:latest
      command:
        - sh
        - -c
        - |
          until curl -fsS --max-time 5 https://kubernetes.io/ >/dev/null; do
            echo 'Waiting for endpoint...'
            sleep 5
          done
  containers:
    - name: main-app
      image: nginx:alpine
```

这个例子只是等一个网址能通过 HTTPS 回应；它并不检查集群自己的 Kubernetes API。请换成对你的应用真正依赖的东西的检查。

## 3. 边车、大使与适配器

| 模式 | 作用 |
|---|---|
| 边车（sidecar） | 在主应用旁边运行并帮它的忙（比如把它的日志送出去） |
| 大使（ambassador） | 代表应用和外面打交道，像个中间人 |
| 适配器（adapter） | 把应用的数据或输出转换成另一种格式 |

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sidecar-health-demo
spec:
  containers:
    - name: main-app
      image: nginx:alpine
      ports:
        - containerPort: 80
    - name: health-logger
      image: curlimages/curl:latest
      command:
        - sh
        - -c
        - |
          while true; do
            if curl -fsS --max-time 3 http://localhost:80/ >/dev/null; then
              echo 'Main app is reachable'
            else
              echo 'Main app is unreachable'
            fi
            sleep 5
          done
```

- 一个 Pod 里的容器共用一个网络，所以 `localhost` 就能连到主容器。
- 这个循环只记录应用有没有回应。它不能代替就绪探针或存活探针（[[k8s-pod-lifecycle-and-probes_zh#5. 健康探针|III-C-06 生命周期 §5]]）。
- 传统的边车写在 `containers` 下。较新的 **原生边车**（native sidecar）写在 `initContainers` 下，并给这个容器设置 `restartPolicy: Always`。它们在应用之前启动，在应用之后停止。参见 [边车容器](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/)。
