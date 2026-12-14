---
title: "I.H.03 用 kind 和 Helm 在本地部署 Milvus"
unlisted: true
permalink: notes/kubernetes_and_docker/k8s_milvus_on_kind_with_helm_zh
---

[[k8s-milvus-on-kind-with-helm_en|I.H.03 English]] · [[artificial-intelligence/engineering/vector-databases/index|I.H.00 向量数据库实验]] · [[kubernetes-and-docker-overview_zh|III.C.01 Kubernetes 与 Docker 总览]]

一个完整示例：在一台机器上创建多节点的 kind 集群，审阅 values 之后，从固定版本的 Helm chart 安装 Milvus 向量数据库。Helm 本身（chart、release、values）的讲解见 [[helm-overview_zh|III.D.01 Helm 笔记]]；chart 创建的 PVC 见 [[k8s-volumes-and-persistent-storage_zh|III.C.13 卷与持久存储]]。使用这个服务器的 Python 示例见 [[milvus-labs_zh|I.H.01 Milvus 实验]]。

```mermaid
flowchart LR
  A["1. kind create cluster<br/>1 个控制平面 + 5 个 worker"] --> B["2. helm show values<br/>针对固定的 chart 版本"]
  B --> C["3. 审阅 milvus-values.yaml"]
  C --> D["4. helm template<br/>（渲染并检查）"]
  D --> E["5. helm install"]
  E --> F["6. kubectl get pods,pvc<br/>helm status"]
  F --> G["7. 端口转发 19530<br/>暂停或卸载"]
```

## 1. 创建 kind 集群

把下面的内容保存为 `kind-milvus.yaml`。这是 kind 的配置文件，不是给 `kubectl apply` 用的清单。

```yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
  - role: worker
  - role: worker
  - role: worker
  - role: worker
```

```bash
kind create cluster --name milvus --config kind-milvus.yaml
kubectl get nodes
kubectl get storageclass
```

五个 worker 容器并不能提供五台机器的容量或故障隔离。请确保主机资源足够，并有一个适合 chart 中 PVC 的默认 StorageClass。参见 [kind 快速入门](https://kind.sigs.k8s.io/docs/user/quick-start/)。

### 1.1 可选：从另一台机器访问 API 服务器

默认情况下，kind 的 API 服务器只监听回环地址，所以只有运行 kind 的那台机器上能用 `kubectl`。要从笔记本使用远程服务器上的集群，API 服务器必须监听笔记本能访问到的地址，而且它的证书必须包含这个地址。下面是另一份 `cluster.yaml`，用来替代 `kind-milvus.yaml`，而不是在它之外追加：

```yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
networking:
  apiServerAddress: "0.0.0.0"
  apiServerPort: 6443
nodes:
  - role: control-plane
    kubeadmConfigPatches:
    - |
      kind: ClusterConfiguration
      apiServer:
        certSANs:
          - "127.0.0.1"           # <--- 本地访问必需（远程服务器上）
          - "localhost"           # <--- 良好实践
          - "203.0.113.10"     # <--- 远程访问必需（你的笔记本）
  - role: worker
  - role: worker
  - role: worker
  - role: worker
```

```bash
kind create cluster --config cluster.yaml
```

- `203.0.113.10` 是文档专用的示例地址；请换成服务器的实际地址。
- `0.0.0.0` 让 API 服务器监听服务器上的所有网络接口。证书中的 SAN 并不提供路由或访问控制。只有确实需要远程访问 API 服务器时才使用这份配置；只在本地使用时，保留默认的回环配置。

## 2. 检查并固定 Helm chart 版本

Milvus 的依赖和 Helm values 随 chart 版本而变化。这个实验的早期版本安装了未固定版本的 chart，并使用了这些覆盖配置：`cluster.enabled=true`、`etcd.replicaCount=3`、`pulsar.enabled=false`、`pulsarv3.enabled=false`、`kafka.enabled=true`、`kafka.replicaCount=3` 和 `minio.mode=distributed`，即启用 Kafka 并禁用两种 Pulsar。不要未经检查就跨版本照搬这些覆盖配置：当前文档使用 Woodpecker 作为默认消息队列，而且并不是所有 Milvus 部署都需要 Kafka。请按所选版本的 [Milvus Helm 安装指南](https://milvus.io/docs/install_cluster-helm.md) 操作。

```bash
helm repo add milvus https://zilliztech.github.io/milvus-helm/
helm repo update
helm search repo milvus/milvus --versions

# 把 CHART_VERSION 设为上面输出中经过审阅的版本。
: "${CHART_VERSION:?Set a Milvus Helm chart version}"
helm show values milvus/milvus --version "$CHART_VERSION" > milvus-values.yaml
```

审阅 `milvus-values.yaml`，包括集群模式、资源需求、持久化、etcd 副本数、对象存储和消息队列。如果选择 Kafka，请核对所选 chart 的确切 values 以及 Milvus 针对该队列的配置；历史上的 `kafka.replicaCount` 覆盖可能会被较新的 chart 忽略。

## 3. 渲染并安装

先渲染再安装：

```bash
helm template my-milvus milvus/milvus \
  --version "$CHART_VERSION" \
  --namespace milvus \
  -f milvus-values.yaml > milvus-rendered.yaml

helm install my-milvus milvus/milvus \
  --version "$CHART_VERSION" \
  --namespace milvus --create-namespace \
  -f milvus-values.yaml

kubectl -n milvus get pods,pvc
helm status my-milvus -n milvus
```

以后要应用修改过的 values 时，用相同的 chart、版本、命名空间和 values 文件运行 `helm upgrade --install`。它会升级这个 release；如果 release 还不存在，就安装它（[[helm-install-and-upgrade_zh|III.D.07 Helm 安装与升级]]）：

```bash
helm upgrade --install my-milvus milvus/milvus \
  --version "$CHART_VERSION" \
  --namespace milvus \
  -f milvus-values.yaml
```

## 4. 连接、暂停与删除

**连接。**Service 的名称取决于 chart 和 release。先列出 Service 找到 Milvus 代理（proxy），再转发它的客户端端口 `19530`；[[milvus-labs_zh|I.H.01 Milvus 实验]] 中的 Python 示例连接的就是 `http://localhost:19530`。把 PROXY_SERVICE 换成代理的 Service 名称：

```bash
kubectl get svc -n milvus
kubectl port-forward svc/PROXY_SERVICE 19530:19530 -n milvus
```

**暂停。**先记下当前的副本数，再把这个 release 的工作负载缩容到零。恢复时，把副本数扩回记下的值。缩容到零不是备份。

```bash
kubectl get deployment,statefulset -l app.kubernetes.io/instance=my-milvus -n milvus

# 缩容匹配的 Deployment
kubectl scale deployment -l app.kubernetes.io/instance=my-milvus --replicas=0 -n milvus

# 缩容匹配的 StatefulSet；资源类型取决于 chart
kubectl scale statefulset -l app.kubernetes.io/instance=my-milvus --replicas=0 -n milvus
```

**卸载。**卸载和暂停是两个不同的步骤：

```bash
helm uninstall my-milvus -n milvus
# 保留下来的卷要单独检查；不要只为了停止实验就删除它们。
kubectl get pvc -l app.kubernetes.io/instance=my-milvus -n milvus
```

**丢弃数据。**只有在确定要丢弃这个实验及其存储的数据时才执行：卸载之后，先按两种标签约定 `release=` 和 `app.kubernetes.io/instance=` 检查 PVC，再删除它们。删除 PVC 可能会连带删除后端的卷，取决于[[k8s-volumes-and-persistent-storage_zh#2. PersistentVolume、PersistentVolumeClaim 与 StorageClass|III.C.13 回收策略]]。

```bash
kubectl get pvc -l release=my-milvus -n milvus
kubectl get pvc -l app.kubernetes.io/instance=my-milvus -n milvus
# 破坏性清理：只对检查过的、可丢弃的实验卷执行。
kubectl delete pvc -l release=my-milvus -n milvus
kubectl delete pvc -l app.kubernetes.io/instance=my-milvus -n milvus
```
