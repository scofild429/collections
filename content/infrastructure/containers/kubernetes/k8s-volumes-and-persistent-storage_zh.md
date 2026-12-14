---
title: "III.C.13 Kubernetes 卷与持久存储"
unlisted: true
permalink: notes/kubernetes_and_docker/k8s_volumes_and_persistent_storage_zh
---

[[k8s-volumes-and-persistent-storage_en|III.C.13 English]] · [[infrastructure/containers/kubernetes/index|III.C.00 Kubernetes]] · [[kubernetes-and-docker-overview_zh|III.C.01 Kubernetes 与 Docker 总览]]

本篇介绍 Pod 的存储：从随 Pod 一起消失的临时空间（`emptyDir`），到通过声明绑定的持久卷，并附一个 `hostPath` 实验示例。承载配置的卷（ConfigMap、Secret、Downward API）见 [[k8s-configmaps-secrets-and-downward-api_zh|III.C.12 ConfigMap、Secret 与 Downward API]]。

## 1. emptyDir

`emptyDir` 提供以 Pod 为范围的临时存储。

- 容器重启后数据仍在，但 Pod 从节点上移除时会被删除。
- 挂载同一个卷的各容器看到相同的文件。
- 以内存为介质的 `emptyDir`（`medium: Memory`）会占用内存。

参见 [卷](https://kubernetes.io/docs/concepts/storage/volumes/#emptydir)。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: emptydir-example
spec:
  containers:
    - name: writer
      image: busybox:stable
      command: [sh, -c, "echo shared-data > /data/message; sleep 3600"]
      volumeMounts:
        - name: temp-storage
          mountPath: /data
    - name: reader
      image: busybox:stable
      command: [sh, -c, "sleep 3600"]
      volumeMounts:
        - name: temp-storage
          mountPath: /data
  volumes:
    - name: temp-storage
      emptyDir: {}
```

## 2. PersistentVolume、PersistentVolumeClaim 与 StorageClass

| 对象 | 范围 | 用途 |
|---|---|---|
| PersistentVolume（PV） | 集群 | 表示已供应的存储及其能力 |
| PersistentVolumeClaim（PVC） | 命名空间 | 申请容量和访问特性；绑定到一个 PV |
| StorageClass | 集群 | 定义供应行为和参数 |
| Pod 卷 | Pod | 引用一个 PVC 或其他卷来源，供容器挂载 |

```mermaid
flowchart LR
  POD["Pod 卷<br/>persistentVolumeClaim.claimName"] --> PVC["PVC<br/>大小、访问模式、类"]
  PVC -->|"绑定到兼容的"| PV["PV"]
  SC["StorageClass"] -->|"动态供应时创建"| PV
  ADM["管理员"] -->|"静态供应时创建"| PV
```

- StorageClass 不能代替 PV：动态供应会为 PVC **创建** PV。
- 绑定时会考虑存储类、容量、访问模式、卷模式及其他约束。`volumeName` 指定一个特定的 PV，但不会跳过兼容性检查。
- 关键字段：PV 上的 `spec.capacity.storage` 和 `spec.persistentVolumeReclaimPolicy`；PVC 上的 `spec.resources.requests.storage`。
- `Retain` 保留存储，等待手动回收；`Delete` 在供应器支持时，请求删除卷及其后端存储。
- 一个真实的动态供应器，即带 CephFS 和 RBD StorageClass 的 Ceph CSI，见 [[ceph-csi-on-kubernetes_zh|III.E.14 Kubernetes 上的 Ceph CSI]]。
- 保护性 finalizer 会推迟删除正在使用的 PVC 或已绑定的 PV。删除存储之前，先停止使用它的工作负载。

参见 [持久卷](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)。

## 3. 实验：绑定到声明的 hostPath 卷

`hostPath` 挂载某个特定节点上的路径。不同节点上的 Pod 不共享它的数据。它会暴露主机文件，这里只适合作为本地实验示例；在生产环境中，请使用满足可用性和安全要求的存储。

这个例子明确地把使用者放到存有数据的节点上（节点标签机制见 [[k8s-scheduling-and-node-placement_zh#4. nodeSelector|III.C.08 调度 §4]]）；请把两处主机名都换成实际的节点标签值。`manual` 是这个静态供应示例中随意取的、用于匹配的类名。

```yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: log-volume
spec:
  capacity:
    storage: 1Gi
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: manual
  hostPath:
    path: /opt/volume/nginx
    type: DirectoryOrCreate
  nodeAffinity:
    required:
      nodeSelectorTerms:
        - matchExpressions:
            - key: kubernetes.io/hostname
              operator: In
              values: [my-second-cluster-worker]
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: my-pvc
spec:
  storageClassName: manual
  volumeName: log-volume
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
---
apiVersion: v1
kind: Pod
metadata:
  name: volume-demo
spec:
  nodeSelector:
    kubernetes.io/hostname: my-second-cluster-worker
  containers:
    - name: nginx
      image: nginx:alpine
      volumeMounts:
        - name: web-data
          mountPath: /usr/share/nginx/html
  volumes:
    - name: web-data
      persistentVolumeClaim:
        claimName: my-pvc
```

- 如果要让 NGINX 提供页面，该目录中必须有 `index.html`。
- `ReadWriteOnce` 表示可由一个**节点**写入，而不一定只能由一个 Pod 写入。
- 容量声明并不会给主机目录施加磁盘配额。

## 4. 直接挂载 hostPath

不经过 PVC、直接挂载主机路径时，把 Pod 的卷来源换成下面的片段：

```yaml
volumes:
  - name: web-data
    hostPath:
      path: /opt/volume/nginx
      type: DirectoryOrCreate
```

正确的键是 `mountPath` 和 `claimName`，而不是 `volumeMounts` 下的 `path`，或 `persistentVolumeClaim` 下的 `chainName`。
