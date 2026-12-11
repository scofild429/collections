---
title: "用 kind 和 Helm 在本地部署 Milvus"
unlisted: true
---

# 用 kind 和 Helm 在本地部署 Milvus

English version: [[K8s_Milvus_on_kind_with_Helm_EN]] · 总览：[[Kubernetes_and_Docker_Overview_ZH|Kubernetes 与 Docker 总览]]

一个完整示例：在一台机器上创建多节点的 kind 集群，审阅 values 之后，从固定版本的 Helm chart 安装 Milvus 向量数据库。Helm 本身（chart、release、values）的讲解见 [[Helm_Overview_ZH|Helm 笔记]]；chart 创建的 PVC 见 [[K8s_Volumes_and_Persistent_Storage_ZH|卷与持久存储]]。

```mermaid
flowchart LR
  A["1. kind create cluster<br/>1 个控制平面 + 5 个 worker"] --> B["2. helm show values<br/>针对固定的 chart 版本"]
  B --> C["3. 审阅 milvus-values.yaml"]
  C --> D["4. helm template<br/>（渲染并检查）"]
  D --> E["5. helm install"]
  E --> F["6. kubectl get pods,pvc<br/>helm status"]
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

五个 worker 容器并不能提供五台机器的容量或故障隔离。请确保主机资源足够，并有一个适合 chart 中 PVC 的默认 StorageClass。

## 2. 检查并固定 Helm chart 版本

Milvus 的依赖和 Helm values 随 chart 版本而变化。原笔记中的 Kafka/Pulsar 覆盖配置不应未经检查就跨版本照搬：当前文档使用 Woodpecker 作为默认消息队列。请按所选版本的 [Milvus Helm 安装指南](https://milvus.io/docs/install_cluster-helm.md) 操作。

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
