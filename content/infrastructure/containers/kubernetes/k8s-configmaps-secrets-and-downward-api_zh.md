---
title: "III.C.12 Kubernetes ConfigMap、Secret 与 Downward API"
unlisted: true
permalink: notes/kubernetes_and_docker/k8s_configmaps_secrets_and_downward_api_zh
---

[[k8s-configmaps-secrets-and-downward-api_en|III.C.12 English]] · [[infrastructure/containers/kubernetes/index|III.C.00 Kubernetes]] · [[kubernetes-and-docker-overview_zh|III.C.01 Kubernetes 与 Docker 总览]]

本篇说明怎样以环境变量或文件的形式把配置交给容器：ConfigMap 存放普通配置，Secret 存放机密配置，Downward API 提供 Pod 自身的元数据。还说明配置改变时正在运行的 Pod 会怎样。其他卷类型见 [[k8s-volumes-and-persistent-storage_zh|III.C.13 卷与持久存储]]。

## 1. ConfigMap

ConfigMap 存放非机密的配置。这个例子注入两个环境变量，并通过目录卷挂载一个 HTML 文件。

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: frontend-cm
data:
  APP: frontend
  ENVIRONMENT: production
  index.html: |
    <!DOCTYPE html>
    <html>
      <head><title>Welcome</title></head>
      <body><h1>Hello from Kubernetes!</h1></body>
    </html>
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: frontend-deploy
spec:
  replicas: 3
  selector:
    matchLabels:
      app: frontend
  template:
    metadata:
      labels:
        app: frontend
    spec:
      containers:
        - name: frontend-container
          image: nginx:alpine
          env:
            - name: APP
              valueFrom:
                configMapKeyRef:
                  name: frontend-cm
                  key: APP
            - name: ENVIRONMENT
              valueFrom:
                configMapKeyRef:
                  name: frontend-cm
                  key: ENVIRONMENT
          volumeMounts:
            - name: html-volume
              mountPath: /usr/share/nginx/html
              readOnly: true
      volumes:
        - name: html-volume
          configMap:
            name: frontend-cm
            items:
              - key: index.html
                path: index.html
```

## 2. 用 subPath 只挂载一个文件

第 1 节的目录挂载会遮住镜像中该目录下原有的文件。要只挂载一个文件、保留其他文件，把容器的 `volumeMounts` 换成：

```yaml
volumeMounts:
  - name: html-volume
    mountPath: /usr/share/nginx/html/index.html
    subPath: index.html
    readOnly: true
```

`subPath` 挂载收不到更新（第 4 节）。

## 3. Secret

Secret 存放机密数据，同样可以通过环境变量或卷使用。它们是独立的 API 对象：使用 `secretKeyRef` 或 `secret` 卷来源。

Base64 编码不是加密；请配置合适的访问控制和静态加密。参见 [Secret](https://kubernetes.io/docs/concepts/configuration/secret/)。创建 TLS Secret 的例子见 [[k8s-ingress_zh#2. 前提条件|III.C.11 Ingress §2]]。

## 4. ConfigMap 或 Secret 改变时

| 使用方式 | ConfigMap/Secret 改变后的行为 |
|---|---|
| 环境变量 | 已有进程中的值不会改变；要替换 Pod 才能获得更新 |
| 普通卷投射 | 更新最终会传播过来；应用必须重新读取或重新加载文件 |
| `subPath` 挂载 | 收不到自动投射的更新 |

参见 [ConfigMap 的使用与更新](https://kubernetes.io/docs/concepts/configuration/configmap/)。

## 5. Downward API

Downward API 把选定的 Pod 元数据和资源字段以环境变量或挂载文件的形式提供给容器。它不是收集另一个容器实时应用指标的通道。参见 [Downward API](https://kubernetes.io/docs/concepts/workloads/pods/downward-api/)。

容器片段：

```yaml
env:
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
  - name: POD_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
```
