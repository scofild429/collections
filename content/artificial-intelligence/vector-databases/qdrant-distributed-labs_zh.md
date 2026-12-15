---
title: "I-E-02 Qdrant 集群实验"
unlisted: true
permalink: ai/ai_engineering/qdrant_distributed_labs_zh
---

[[qdrant-distributed-labs_en|I-E-02 English]] · [[artificial-intelligence/vector-databases/index|I-E 向量数据库]] · [[ai-engineering-overview_zh|I-C-01 AI 工程总览]]

这些是 Qdrant 向量数据库在好几台机器上同时运行（**分布式模式**）的动手练习。这一组机器里的每一台叫一个 **节点**（node），整组叫一个 **集群**（cluster）。你会用 Docker Compose 搭一个三节点集群，加入和移除一个节点，再在 Kubernetes 上以 StatefulSet 的形式运行五份。Qdrant 和其他系统的比较见 [[vector-search-and-vector-databases_zh#4. 选择向量搜索系统|I-D-02 选择向量搜索系统]]。

这些配置是用来学习的。Qdrant `1.16.3` 镜像版本保持原样；我没有测试过各部分能不能配合工作、要多久才能就绪，也没测过它们需要多少内存和 CPU。每个配置放在单独的文件夹里。

## 1. 端口与节点

每个 Qdrant 容器监听三个端口：

| 端口 | 作用 |
|---|---|
| `6333` | HTTP API |
| `6334` | gRPC API |
| `6335` | 集群里的节点互相通信（每个节点都是其他节点的一个 **对等节点**，peer） |

设置 `QDRANT__CLUSTER__ENABLED=true` 后，节点以分布式模式启动。两个命令行参数让它加入集群：

- `--uri` 是节点自己的地址，其他节点用它来找到这个节点。
- `--bootstrap` 指定一个已经在集群里的节点，加入时去联系它。第一个节点启动时不带这个参数。

## 2. 用 Docker Compose 搭建三节点集群

```mermaid
flowchart LR
  H["主机 127.0.0.1"] -->|":6333"| N1["qdrant-1<br/>初始节点"]
  H -->|":6334"| N2["qdrant-2"]
  H -->|":6335"| N3["qdrant-3"]
  H -->|":6338"| N4["qdrant-4<br/>之后加入"]
  N2 -.->|"经 :6335 引导加入"| N1
  N3 -.->|"经 :6335 引导加入"| N1
  N4 -.->|"经 :6335 引导加入"| N1
```

把下面的内容保存为 `compose.yaml`，并用 `docker compose -p qdrant up -d` 启动。`-p qdrant` 让 Compose 把网络命名为 `qdrant_default`，第 2.1 节要用到它。

```yaml
services:
  # 节点 1：初始引导节点；领导者通过选举产生
  qdrant-1:
    image: qdrant/qdrant:v1.16.3
    container_name: qdrant-1
    ports:
      - "127.0.0.1:6333:6333"
    environment:
      - QDRANT__CLUSTER__ENABLED=true
    # 明确告诉节点 1 它自己的地址
    command: ["./qdrant", "--uri", "http://qdrant-1:6335"]
    volumes:
      - ./storage-1:/qdrant/storage

  # 节点 2：加入者
  qdrant-2:
    image: qdrant/qdrant:v1.16.3
    container_name: qdrant-2
    ports:
      - "127.0.0.1:6334:6333"  # 测试用的另一个主机端口
    environment:
      - QDRANT__CLUSTER__ENABLED=true
    # 用文档中的命令行参数公布可访问的节点 URL
    # 1. --bootstrap：联系一个已有节点，加入集群成员
    # 2. --uri：“我的名字是 qdrant-2”
    command: ["./qdrant", "--bootstrap", "http://qdrant-1:6335", "--uri", "http://qdrant-2:6335"]
    volumes:
      - ./storage-2:/qdrant/storage
    depends_on:
      - qdrant-1

  # 节点 3：加入者
  qdrant-3:
    image: qdrant/qdrant:v1.16.3
    container_name: qdrant-3
    ports:
      - "127.0.0.1:6335:6333"
    environment:
      - QDRANT__CLUSTER__ENABLED=true
    command: ["./qdrant", "--bootstrap", "http://qdrant-1:6335", "--uri", "http://qdrant-3:6335"]
    volumes:
      - ./storage-3:/qdrant/storage
    depends_on:
      - qdrant-1
```

```bash
docker compose -p qdrant up -d
```

**注意端口号：** 在你的电脑上，端口 `6334` 和 `6335` 通往 qdrant-2 和 qdrant-3 的 **HTTP** 端口。它们不是 gRPC 端口，也不是节点间通信的端口，虽然在容器里面这两个数字正是这个意思。

### 2.1 加入第四个节点

在同一个 Compose 网络上启动新节点。行尾的反斜杠要保留，它们把几行连成一条命令：

```bash
mkdir -p storage-4
docker run -d \
  --name qdrant-4 \
  --network qdrant_default \
  -p 127.0.0.1:6338:6333 \
  -v "$PWD/storage-4:/qdrant/storage" \
  -e QDRANT__CLUSTER__ENABLED=true \
  qdrant/qdrant:v1.16.3 \
  ./qdrant --bootstrap http://qdrant-1:6335 --uri http://qdrant-4:6335
```

## 3. 成为成员不等于分配了数据

Qdrant 把每个集合的数据分成几块，叫 **分片**（shard），还可以在别的节点上保存每个分片的额外副本（**副本**，replica）。加入集群只是让一个节点成为成员。它不会把已有的分片复制或挪到这个节点上。你得自己为每个集合设置副本，并把分片挪到或复制到新节点上。

移除一个节点：

1. 把它的分片副本挪到其他节点，或者安全地删掉它们。
2. 确认留下来的副本是完整的。
3. 通过集群 API 移除这个节点（peer）。
4. 停止这个节点。
5. 只有在不再需要它的数据时，才删除它的存储。

删除一个节点的存储，并不会把它从集群里移除。

来源：[Qdrant 分布式部署](https://qdrant.tech/documentation/scaling/distributed_deployment/)、[remove-peer API](https://api.qdrant.tech/v-1-14-x/api-reference/distributed/remove-peer)。

## 4. 在 Kubernetes 上运行五个 Pod 的 StatefulSet

**StatefulSet** 运行好几个 Pod，每个 Pod 都保留自己的名字和自己的磁盘。这个手写的 StatefulSet 是一个实验示例，不是成品配置。它需要一个 Kubernetes 集群，例如 [[k8s-milvus-on-kind-with-helm_zh#1. 创建 kind 集群|I-E-03 创建 kind 集群]] 中的 kind 集群，还需要一个默认 StorageClass（或者手动设置一个合适的 `storageClassName`）给 PVC 用。

- `replicas: 5` 表示五个 Pod，而不是每个分片五个副本。
- **无头 Service**（headless Service）列出每个 Pod 的地址，连还没就绪的 Pod 也列出来（`publishNotReadyAddresses: true`），这样它们在启动时就能互相找到。每个 Pod 都有一个固定的 DNS 名称，例如 `qdrant-1.qdrant-headless`。
- 启动脚本让 Pod `qdrant-0` 作为第一个节点启动；其他 Pod 都通过它加入。
- 真正使用时，还需要健康检查（探针）以及 CPU 和内存限制。

```yaml
apiVersion: v1
kind: Service
metadata:
  name: qdrant-headless
  labels:
    app: qdrant
spec:
  clusterIP: None
  publishNotReadyAddresses: true
  ports:
  - port: 6333
    name: http
  - port: 6334
    name: grpc
  - port: 6335
    name: p2p      # 内部通信端口
  selector:
    app: qdrant
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: qdrant
spec:
  serviceName: "qdrant-headless"
  replicas: 5
  selector:
    matchLabels:
      app: qdrant
  template:
    metadata:
      labels:
        app: qdrant
    spec:
      containers:
      - name: qdrant
        image: qdrant/qdrant:v1.16.3
        ports:
        - containerPort: 6333
        - containerPort: 6334
        - containerPort: 6335
        env:
        # 1. 启用分布式模式
        - name: QDRANT__CLUSTER__ENABLED
          value: "true"
        # 2. 动态获取 Pod 名称（例如 qdrant-0）
        - name: POD_NAME
          valueFrom:
            fieldRef:
              fieldPath: metadata.name
        # 3. 构造引导 URL（所有节点都指向节点 0）
        - name: BOOTSTRAP_PEER
          value: "http://qdrant-0.qdrant-headless:6335"

        # 启动命令
        command:
        - /bin/bash
        - -c
        - |
          # 构造本节点完整的 DNS 名称（例如 http://qdrant-1.qdrant-headless:6335）
          MY_URI="http://${POD_NAME}.qdrant-headless:6335"

          echo "My URI: $MY_URI"

          if [[ "$POD_NAME" == "qdrant-0" ]]; then
            echo "Initial bootstrap peer. Starting without bootstrap..."
            exec ./qdrant --uri "$MY_URI"
          else
            echo "Joining via $BOOTSTRAP_PEER..."
            exec ./qdrant --bootstrap "$BOOTSTRAP_PEER" --uri "$MY_URI"
          fi

        volumeMounts:
        - name: qdrant-storage
          mountPath: /qdrant/storage

  # 为每个 Pod 申请 10GB 磁盘
  volumeClaimTemplates:
  - metadata:
      name: qdrant-storage
    spec:
      accessModes: [ "ReadWriteOnce" ]
      resources:
        requests:
          storage: 10Gi
```

从你的电脑访问 HTTP API：

```bash
kubectl port-forward svc/qdrant-headless 6333:6333
```

对这个 Service 做端口转发，只会选中一个 Pod；它不会把你的连接分摊到五个 Pod 上。
