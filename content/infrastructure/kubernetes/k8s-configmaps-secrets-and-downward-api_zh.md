---
title: "III-C-12 ConfigMap 与 Secret"
unlisted: true
permalink: notes/kubernetes_and_docker/k8s_configmaps_secrets_and_downward_api_zh
---

[[k8s-configmaps-secrets-and-downward-api_en|III-C-12 English]] · [[infrastructure/kubernetes/index|III-C Kubernetes]] · [[kubernetes-and-docker-overview_zh|III-C-01 Kubernetes 与 Docker 总览]]

程序需要设置：数据库地址、一句问候语、一个密码。Kubernetes 让你把这些设置放在容器镜像外面，在容器启动时再交给它，可以作为 **环境变量**（程序能读到的带名字的值），也可以作为文件。

这一篇讲存普通设置的 **ConfigMap**、存私密设置的 **Secret**，以及 **Downward API**，它告诉 Pod 一些关于自己的事，比如它自己的名字。最后讲设置改变后，正在运行的 Pod 会怎样。其他卷类型见 [[k8s-volumes-and-persistent-storage_zh|III-C-13 卷与持久存储]]。

## 1. ConfigMap

ConfigMap 存放不需要保密的设置。这个例子传进去两个环境变量，并把一个 HTML 文件放进容器里的一个文件夹（把它作为卷 **挂载** 进去）。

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

像第 1 节那样挂载到一个文件夹上，会把镜像里这个文件夹原有的文件都遮住。要只放一个文件、保留其他文件，把容器的 `volumeMounts` 换成：

```yaml
volumeMounts:
  - name: html-volume
    mountPath: /usr/share/nginx/html/index.html
    subPath: index.html
    readOnly: true
```

缺点是：`subPath` 挂载永远看不到之后的改动（第 4 节）。

## 3. Secret

Secret 存放密码、密钥这类私密数据。和 ConfigMap 一样，它们可以作为环境变量或文件传进去。不过它们是另一种对象，所以要用 `secretKeyRef` 或 `secret` 卷来引用。

Secret 用 **Base64** 存储，这只是把文字伪装一下，谁都能把它变回来。它不是加密。所以还要限制谁能读 Secret，并为存储的数据打开加密。参见 [Secret](https://kubernetes.io/docs/concepts/configuration/secret/)。创建 TLS Secret 的例子见 [[k8s-ingress_zh#2. 前提条件|III-C-11 Ingress §2]]。

## 4. ConfigMap 或 Secret 改变时

| 使用方式 | ConfigMap/Secret 改变后的行为 |
|---|---|
| 环境变量 | 正在运行的程序保留旧值；要换掉 Pod 才能拿到新值 |
| 普通卷（文件） | 文件过一小会儿就会更新；程序得重新读一遍 |
| `subPath` 挂载 | 永远不会自己更新 |

参见 [ConfigMap 的使用与更新](https://kubernetes.io/docs/concepts/configuration/configmap/)。

## 5. Downward API

Downward API 以环境变量或文件的形式，告诉容器一些关于它自己所在 Pod 的事，比如名字、标签或内存上限。它不能用来读另一个容器里程序的实时数据。参见 [Downward API](https://kubernetes.io/docs/concepts/workloads/pods/downward-api/)。

下面是容器定义的一部分：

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
