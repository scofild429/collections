---
title: "III-C-13 卷与持久存储"
unlisted: true
permalink: notes/kubernetes_and_docker/k8s_volumes_and_persistent_storage_zh
---

[[k8s-volumes-and-persistent-storage_en|III-C-13 English]] · [[infrastructure/kubernetes/index|III-C Kubernetes]] · [[kubernetes-and-docker-overview_zh|III-C-01 Kubernetes 与 Docker 总览]]

容器往自己文件里写的任何东西，在容器被替换时都会丢失。**卷**（volume）是放在容器外面的文件夹。这一篇从随 Pod 一起消失的临时空间（`emptyDir`）讲起，一直讲到 **持久卷**（persistent volume）：一种比 Pod 活得更久的存储，Pod 通过一个 **声明**（claim）来申请它。最后是一个用一台机器上的文件夹（`hostPath`）做的实验。承载配置的卷（ConfigMap、Secret、Downward API）见 [[k8s-configmaps-secrets-and-downward-api_zh|III-C-12 ConfigMap、Secret 与 Downward API]]。

## 1. emptyDir

`emptyDir` 是属于某一个 Pod 的临时文件夹。

- 容器重启后它还在，但 Pod 从它所在的机器上移除时就会被删掉。
- Pod 里挂载它的所有容器看到的是同一批文件，所以可以用它来共享数据。
- 设置 `medium: Memory` 后，它放在内存里而不是磁盘上，并算进 Pod 的内存用量。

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
| PersistentVolume（PV） | 整个集群 | 一块已经准备好的真实存储，以及它能做什么 |
| PersistentVolumeClaim（PVC） | 一个命名空间 | 对存储的申请（“10 GiB，可写”）；会和一个 PV 配上对（**绑定**，bound） |
| StorageClass | 整个集群 | 按需创建存储的配方，带着它的设置 |
| Pod 卷 | 一个 Pod | 指向一个 PVC（或其他来源），供容器挂载 |

```mermaid
flowchart LR
  POD["Pod 卷<br/>persistentVolumeClaim.claimName"] --> PVC["PVC<br/>大小、访问模式、类"]
  PVC -->|"绑定到兼容的"| PV["PV"]
  SC["StorageClass"] -->|"动态供应时创建"| PV
  ADM["管理员"] -->|"静态供应时创建"| PV
```

- StorageClass 并不代替 PV。PVC 申请时，它会自动 **创建** PV（**动态供应**，dynamic provisioning）。
- 给声明匹配卷时，Kubernetes 会考虑存储类、容量、访问模式、卷模式和其他条件。`volumeName` 要的是某一个特定的 PV，但它仍然得符合条件。
- 关键字段：PV 上的 `spec.capacity.storage` 和 `spec.persistentVolumeReclaimPolicy`；PVC 上的 `spec.resources.requests.storage`。
- `Retain` 在声明删除后保留存储，等你手工清理。`Delete` 在供应器支持时，要求把卷和它背后的存储一起删掉。
- 真实的动态供应器可以看 Ceph CSI，它提供 CephFS 和 RBD 两种 StorageClass，见 [[ceph-csi-on-kubernetes_zh|III-E-14 Kubernetes 上的 Ceph CSI]]。
- Kubernetes 不会真的删掉还有 Pod 在用的 PVC，也不会删掉还在绑定中的 PV；它会等着（保护性 **finalizer**）。删除存储之前，先停掉在用它的东西。

参见 [持久卷](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)。

## 3. 实验：绑定到声明的 hostPath 卷

`hostPath` 挂载某一台特定机器上的文件夹。其他机器上的 Pod 看到的是另一个（或者空的）文件夹，而不是这些数据。它还让 Pod 能访问机器自己的文件。所以只在这样的实验里用它；实际使用时，请选一种在可用性和安全性上都满足你需要的存储。

这个例子确保 Pod 运行在存着数据的那台机器上（节点标签怎么用见 [[k8s-scheduling-and-node-placement_zh#4. nodeSelector|III-C-08 调度 §4]]）。把两处的主机名都换成你真实的某个节点名。`manual` 只是随便起的一个类名，用来把 PV 和 PVC 连在一起，因为这个 PV 是手工创建的。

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

- 如果你想让 NGINX 显示一个页面，就在这个文件夹里放一个 `index.html`。
- `ReadWriteOnce` 的意思是可以由一台 **机器** 写入，不一定只能由一个 Pod 写入。
- 你声明的容量并不会真的限制能往这个文件夹里写多少。

## 4. 直接挂载 hostPath

要不经过 PVC 直接挂载机器上的文件夹，把 Pod 的卷来源换成这个：

```yaml
volumes:
  - name: web-data
    hostPath:
      path: /opt/volume/nginx
      type: DirectoryOrCreate
```

正确的名字是 `mountPath` 和 `claimName`。小心两个容易打错的地方：`volumeMounts` 下写成 `path`，以及 `persistentVolumeClaim` 下写成 `chainName`。
