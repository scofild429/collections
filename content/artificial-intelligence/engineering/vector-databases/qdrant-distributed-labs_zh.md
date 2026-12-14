---
title: "I.H.02 Qdrant 分布式实验"
unlisted: true
permalink: ai/ai_engineering/qdrant_distributed_labs_zh
---

[[qdrant-distributed-labs_en|I.H.02 English]] · [[artificial-intelligence/engineering/vector-databases/index|I.H.00 向量数据库实验]] · [[ai-engineering-overview_zh|I.F.01 AI 工程总览]]

Qdrant 分布式模式的动手实验：用 Docker Compose 搭建三节点集群、增加和移除节点，以及在 Kubernetes 上运行五个 Pod 的 StatefulSet。Qdrant 与其他系统的比较见 [[vector-search-and-vector-databases_zh#4. 选择向量搜索系统|I.G.02 选择向量搜索系统]]。

这些配置是学习用的示例。固定版本的 Qdrant `1.16.3` 镜像保留下来作为背景；各组件的互操作性、就绪情况和资源需求都没有经过实际运行测试。每个配置放在各自的实验目录中。

## 1. 端口与节点

每个 Qdrant 容器监听三个端口：

| 端口 | 作用 |
|---|---|
| `6333` | HTTP API |
| `6334` | gRPC API |
| `6335` | 集群中各节点之间的通信 |

设置 `QDRANT__CLUSTER__ENABLED=true` 后，节点以分布式模式启动。两个命令行参数决定它在集群中的位置：

- `--uri` 是节点自己的节点间通信地址，其他节点通过它访问本节点。
- `--bootstrap` 指定加入集群时要联系的已有节点。第一个节点启动时不带这个参数。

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

把下面的内容保存为 `compose.yaml`，并用 `docker compose -p qdrant up -d` 启动，这样第 2.1 节用到的网络名就是 `qdrant_default`。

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

**主机端口：**主机端口 `6334` 和 `6335` 映射到 qdrant-2 和 qdrant-3 的 **HTTP** 端口。尽管数字与容器内 gRPC 和节点通信端口相同，它们并不是 gRPC 或节点间通信的端点。

### 2.1 加入第四个节点

在同一个 Compose 网络上启动节点。行尾的续行符是必需的：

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

加入集群只是建立了成员关系。增加节点既不会复制已有集合的分片，也不会重新平衡它们：需要为集合配置副本，并按需把分片移动或复制到新节点上。

移除一个节点：

1. 把它的分片副本迁移到其他节点，或安全地删除这些副本。
2. 确认剩下的副本是完整的。
3. 通过集群 API 移除这个节点（peer）。
4. 停止该节点。
5. 只有在不再需要其中的数据时，才删除它的卷。

删除节点的存储并不会把它从集群中移除。

来源：[Qdrant 分布式部署](https://qdrant.tech/documentation/scaling/distributed_deployment/)、[remove-peer API](https://api.qdrant.tech/v-1-14-x/api-reference/distributed/remove-peer)。

## 4. 在 Kubernetes 上运行五个 Pod 的 StatefulSet

这个手写的 StatefulSet 是用于演示的实验清单。它需要一个集群，例如 [[k8s-milvus-on-kind-with-helm_zh#1. 创建 kind 集群|I.H.03 创建 kind 集群]] 中的 kind 集群，还需要一个默认 StorageClass（或显式指定一个兼容的 `storageClassName`）来满足 PVC。

- `replicas: 5` 指的是 Pod 的数量，而不是每个数据分片的副本数。
- 无头（headless）Service 在引导阶段公布各个 Pod 的地址，包括尚未就绪的 Pod（`publishNotReadyAddresses: true`）。每个 Pod 都有一个稳定的 DNS 名称，例如 `qdrant-1.qdrant-headless`。
- 启动脚本让 Pod `qdrant-0` 作为初始节点启动；其他 Pod 都从它引导加入。
- 正式上线还需要合适的探针和资源设置。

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

从主机访问 HTTP API：

```bash
kubectl port-forward svc/qdrant-headless 6333:6333
```

对这个 Service 做端口转发时只会选中一个 Pod；转发的连接不会在五个 Pod 之间做负载均衡。
