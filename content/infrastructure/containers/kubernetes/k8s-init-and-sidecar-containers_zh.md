---
title: "III.C.07 Kubernetes Init 容器与边车容器"
unlisted: true
permalink: notes/kubernetes_and_docker/k8s_init_and_sidecar_containers_zh
---

[[k8s-init-and-sidecar-containers_en|III.C.07 English]] · [[infrastructure/containers/kubernetes/index|III.C.00 Kubernetes]] · [[kubernetes-and-docker-overview_zh|III.C.01 Kubernetes 与 Docker 总览]]

本篇介绍在一个 Pod 中放多个容器的模式：先运行的 init 容器，以及与应用一起运行的辅助容器（边车、大使、适配器）。Pod 整体如何启动、停止和重启，见 [[k8s-pod-lifecycle-and-probes_zh|III.C.06 Pod 生命周期、重启与探针]]。

## 1. 启动顺序

```mermaid
flowchart LR
  I1["Init 容器 1"] -->|"以 0 退出"| I2["Init 容器 2"]
  I2 -->|"以 0 退出"| APP["应用容器<br/>+ 传统边车<br/>一起启动"]
  NS["原生边车<br/>（restartPolicy: Always 的 init 容器）"] -.->|"先启动，持续运行"| APP
```

## 2. Init 容器

普通的 init 容器按顺序运行，必须全部成功结束后，应用容器才会启动。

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

这里演示的是等待一个 HTTPS 端点，而不是检查集群的 Kubernetes API。请替换成真正的依赖检查。

## 3. 边车、大使与适配器

| 模式 | 作用 |
|---|---|
| 边车（sidecar） | 与主应用一起运行 |
| 大使（ambassador） | 代表应用处理通信 |
| 适配器（adapter） | 把数据或输出转换成另一种格式 |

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

- 各容器共享 Pod 网络，所以 `localhost` 能访问到主容器。
- 这个循环只记录可达性；它不能代替就绪探针或存活探针（[[k8s-pod-lifecycle-and-probes_zh#5. 健康探针|III.C.06 生命周期 §5]]）。
- 传统边车写在 `containers` 中；**原生边车**写在 `initContainers` 中，并设置容器级 `restartPolicy: Always`，有专门的启动/关闭顺序。参见 [边车容器](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/)。
