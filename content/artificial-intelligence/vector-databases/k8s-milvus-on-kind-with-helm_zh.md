---
title: "I-E-03 在 kind 上部署 Milvus"
unlisted: true
permalink: notes/kubernetes_and_docker/k8s_milvus_on_kind_with_helm_zh
---

[[k8s-milvus-on-kind-with-helm_en|I-E-03 English]] · [[artificial-intelligence/vector-databases/index|I-E 向量数据库]] · [[kubernetes-and-docker-overview_zh|III-C-01 Kubernetes 与 Docker 总览]]

这一篇是一个从头到尾的完整示例。**kind**（“Kubernetes in Docker”）在一台机器上运行一个小型 Kubernetes 集群，办法是把每个 Docker 容器假装成一台单独的电脑。你会创建一个有好几个“节点”的这种集群，然后用 Kubernetes 的软件包安装工具 **Helm** 把 Milvus 向量数据库装进去。安装之前，你会把软件包固定在一个确切的版本，并先读一遍它的设置。

Helm 本身（chart、release、values）的讲解见 [[helm-overview_zh|III-D-01 Helm 笔记]]。这个软件包创建的存储申请（PVC）见 [[k8s-volumes-and-persistent-storage_zh|III-C-13 卷与持久存储]]。使用装好的服务器的 Python 示例见 [[milvus-labs_zh|I-E-01 Milvus 实验]]。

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

把下面的内容保存为 `kind-milvus.yaml`。这是 kind 自己的设置文件，不要把它交给 `kubectl apply`。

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

五个 worker 容器仍然共用一台机器。它们给不了你五台机器的能力，而且这台机器一坏，它们就一起坏。要确保这台机器有足够的内存、CPU 和磁盘，还要有一个默认的 StorageClass（按需创建磁盘的规则）供 chart 的 PVC 使用。参见 [kind 快速入门](https://kind.sigs.k8s.io/docs/user/quick-start/)。

### 1.1 可选：从另一台机器访问 API 服务器

**API 服务器**（API server）是集群的大门：`kubectl` 把每条命令都发给它。默认情况下，kind 的 API 服务器只监听回环地址（机器自己跟自己说话），所以只有在运行 kind 的那台机器上才能用 `kubectl`。要从你的笔记本控制远程服务器上的集群，API 服务器必须监听笔记本能访问到的地址，而且它的证书里必须列出这个地址。下面是另一份 `cluster.yaml`，用来代替 `kind-milvus.yaml`，而不是加到它里面：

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

- `203.0.113.10` 是专门留给示例用的地址；请换成你服务器的真实地址。
- `0.0.0.0` 让 API 服务器监听服务器上的每一个网络接口。把地址写进证书（它的 SAN）并不能控制谁能访问它。只有真的需要远程访问时才用这份配置；否则保留默认的、只在本机可用的设置。

## 2. 检查并固定 Helm chart 版本

Milvus 依赖什么、它的 chart 接受哪些设置，每个 chart 版本都可能不一样。所以先选定一个版本，读懂它的设置，然后一直用这个版本。请按所选版本的 [Milvus Helm 安装指南](https://milvus.io/docs/install_cluster-helm.md) 操作。

```bash
helm repo add milvus https://zilliztech.github.io/milvus-helm/
helm repo update
helm search repo milvus/milvus --versions

# 把 CHART_VERSION 设为上面输出中经过审阅的版本。
: "${CHART_VERSION:?Set a Milvus Helm chart version}"
helm show values milvus/milvus --version "$CHART_VERSION" > milvus-values.yaml
```

安装之前，把 `milvus-values.yaml` 从头到尾读一遍。看看集群模式、它要多少 CPU 和内存、数据是否保存在磁盘上、etcd 运行几份、对象存储和消息队列。**消息队列**（message queue）是 Milvus 各部分之间传消息用的服务。现在的文档默认使用 Woodpecker，所以 Milvus 并不总是需要 Kafka。如果选 Kafka，要查清楚你这个 chart 版本用的确切设置，以及 Milvus 针对这个队列的设置。较新的 chart 可能会悄悄忽略旧的 `kafka.replicaCount` 设置。

这个实验的早期版本打开了 Kafka，关掉了两种 Pulsar，用的是这些设置：`cluster.enabled=true`、`etcd.replicaCount=3`、`pulsar.enabled=false`、`pulsarv3.enabled=false`、`kafka.enabled=true`、`kafka.replicaCount=3` 和 `minio.mode=distributed`。把它们用到别的 chart 版本之前，一定要先检查。

## 3. 渲染并安装

先让 Helm 把它会创建的东西原原本本地给你看一遍（渲染），什么都不安装：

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

以后要应用改过的设置时，用同样的 chart、版本、命名空间和 values 文件运行 `helm upgrade --install`。它会更新这次安装；如果还没装，就装上（[[helm-install-and-upgrade_zh|III-D-07 Helm 安装与升级]]）：

```bash
helm upgrade --install my-milvus milvus/milvus \
  --version "$CHART_VERSION" \
  --namespace milvus \
  -f milvus-values.yaml
```

## 4. 连接、暂停与删除

**连接。** Service 的名称取决于 chart，以及你给这次安装起的名字。先列出 Service，找到 Milvus 代理（proxy，客户端连的那一部分）。然后把它的端口 `19530` 转发到你的电脑上；[[milvus-labs_zh|I-E-01 Milvus 实验]] 中的 Python 示例连接的就是 `http://localhost:19530`。把 PROXY_SERVICE 换成代理的 Service 名称：

```bash
kubectl get svc -n milvus
kubectl port-forward svc/PROXY_SERVICE 19530:19530 -n milvus
```

**暂停。** 先记下每个部分正在运行几份，然后把它们全部缩到零。要恢复时，再扩回记下的数字。缩到零只是让它们停下来，不是备份。

```bash
kubectl get deployment,statefulset -l app.kubernetes.io/instance=my-milvus -n milvus

# 缩容匹配的 Deployment
kubectl scale deployment -l app.kubernetes.io/instance=my-milvus --replicas=0 -n milvus

# 缩容匹配的 StatefulSet；资源类型取决于 chart
kubectl scale statefulset -l app.kubernetes.io/instance=my-milvus --replicas=0 -n milvus
```

**卸载。** 删除这次安装和暂停是两个不同的步骤：

```bash
helm uninstall my-milvus -n milvus
# 保留下来的卷要单独检查；不要只为了停止实验就删除它们。
kubectl get pvc -l app.kubernetes.io/instance=my-milvus -n milvus
```

**丢弃数据。** 只有你真的想删掉这个实验和里面存的所有东西时才做这一步。卸载之后，先按两种标签 `release=` 和 `app.kubernetes.io/instance=` 查看 PVC，再删除它们。删除 PVC 会不会连带删除它背后的磁盘，取决于[[k8s-volumes-and-persistent-storage_zh#2. PersistentVolume、PersistentVolumeClaim 与 StorageClass|III-C-13 回收策略]]。

```bash
kubectl get pvc -l release=my-milvus -n milvus
kubectl get pvc -l app.kubernetes.io/instance=my-milvus -n milvus
# 破坏性清理：只对检查过的、可丢弃的实验卷执行。
kubectl delete pvc -l release=my-milvus -n milvus
kubectl delete pvc -l app.kubernetes.io/instance=my-milvus -n milvus
```
