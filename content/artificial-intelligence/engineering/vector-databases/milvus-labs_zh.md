---
title: "I.H.01 Milvus 实验：单机部署、诊断与冒烟测试"
unlisted: true
permalink: ai/ai_engineering/milvus_labs_zh
---

[[milvus-labs_en|I.H.01 English]] · [[artificial-intelligence/engineering/vector-databases/index|I.H.00 向量数据库实验]] · [[ai-engineering-overview_zh|I.F.01 AI 工程总览]]

Milvus 向量数据库的动手实验：用 Docker Compose 运行 Milvus Standalone，探测正在运行的服务器，以及插入并搜索测试数据。在本地 Kubernetes 集群上运行 Milvus 见 [[k8s-milvus-on-kind-with-helm_zh|I.H.03 用 kind 和 Helm 在本地部署 Milvus]]；Milvus 与其他系统的比较见 [[vector-search-and-vector-databases_zh#4. 选择向量搜索系统|I.G.02 选择向量搜索系统]]。

这些配置是学习用的示例。固定版本的 Milvus `2.5.0` 镜像保留下来作为背景；各组件的互操作性、就绪情况和资源需求都没有经过实际运行测试。每个配置放在各自的实验目录中。

## 1. 用 Docker Compose 运行 Milvus Standalone

把下面的内容保存为 `compose.yaml`。这个实验用 etcd 存元数据，用 MinIO 做对象存储。默认凭据只适用于用完即弃的本地实验，发布的端口都绑定在回环地址上。仅靠依赖的启动顺序并不能保证服务已就绪。

```yaml
services:
  etcd:
    container_name: milvus-etcd
    image: quay.io/coreos/etcd:v3.5.14
    environment:
      - ETCD_AUTO_COMPACTION_MODE=revision
      - ETCD_AUTO_COMPACTION_RETENTION=1000
      - ETCD_QUOTA_BACKEND_BYTES=4294967296
      - ETCD_SNAPSHOT_COUNT=50000
    volumes:
      - ${DOCKER_VOLUME_DIRECTORY:-.}/volumes/etcd:/etcd
    command: etcd -advertise-client-urls=http://127.0.0.1:2379 -listen-client-urls http://0.0.0.0:2379 --data-dir /etcd
    healthcheck:
      test: ["CMD", "etcdctl", "endpoint", "health"]
      interval: 30s
      timeout: 20s
      retries: 3

  minio:
    container_name: milvus-minio
    image: minio/minio:RELEASE.2023-03-20T20-16-18Z
    environment:
      MINIO_ROOT_USER: minioadmin
      MINIO_ROOT_PASSWORD: minioadmin
    ports:
      - "127.0.0.1:9001:9001"
      - "127.0.0.1:9000:9000"
    volumes:
      - ${DOCKER_VOLUME_DIRECTORY:-.}/volumes/minio:/minio_data
    command: minio server /minio_data --console-address ":9001"
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:9000/minio/health/live"]
      interval: 30s
      timeout: 20s
      retries: 3

  standalone:
    container_name: milvus-standalone
    image: milvusdb/milvus:v2.5.0
    command: ["milvus", "run", "standalone"]
    security_opt:
    - seccomp:unconfined
    environment:
      ETCD_ENDPOINTS: etcd:2379
      MINIO_ADDRESS: minio:9000
    volumes:
      - ${DOCKER_VOLUME_DIRECTORY:-.}/volumes/milvus:/var/lib/milvus
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:9091/healthz"]
      interval: 30s
      start_period: 90s
      timeout: 20s
      retries: 3
    ports:
      - "127.0.0.1:19530:19530"
      - "127.0.0.1:9091:9091"
    depends_on:
      - "etcd"
      - "minio"

networks:
  default:
    name: milvus
```

```bash
docker compose up -d
```

## 2. 诊断正在运行的服务器

较早的诊断脚本使用 PyMilvus 的 ORM API：`connections.connect("default", host="localhost", port="19530", timeout=5)`、`utility.get_server_version()` 和 `utility.list_collections()`，然后创建一个四维的集合，含 `INT64` 主键和 `FLOAT_VECTOR` 字段。这些分别是连接、版本、列举和写入探测；其中任何一项单独都不能证明某个后端依赖是健康的。下面基于客户端 API 的探测保留了连接、列举和写入三项检查。

RPC 失败并不能指出是哪个依赖出了问题。要检查服务端点、认证、超时、Pod 事件和服务器日志。列举集合不是对 etcd 健康状况的直接测试；创建集合失败也不能证明 Kafka 挂了。下面的探测会创建一个名称唯一的临时集合，并且只删除这个集合。

```python
from uuid import uuid4
from pymilvus import MilvusClient

def diagnose_milvus():
    client = MilvusClient(uri="http://localhost:19530", timeout=5)
    name = "debug_probe_" + uuid4().hex
    print("Probe name:", name)
    created = False
    try:
        print("Collections:", client.list_collections(timeout=5))
        client.create_collection(collection_name=name, dimension=4, timeout=10)
        created = True
        print("Collection creation succeeded:", name)
    except Exception as exc:
        print("Milvus request failed; inspect server/dependency logs:", exc)
    finally:
        try:
            if created:
                client.drop_collection(collection_name=name, timeout=10)
        finally:
            client.close()

if __name__ == "__main__":
    diagnose_milvus()
```

如果服务器已经提交了创建操作、客户端却超时，清理之前先根据打印出的探测名称查看；仅凭超时无法判断操作是否已完成。

## 3. 插入与搜索的冒烟测试

这个冒烟测试使用名称唯一的集合和强一致性（strong consistency），所以紧接着的搜索能看到刚插入的数据。随机向量测试的是接口，而不是语义相关性。集合会保留下来供检查；用完后只删除这个生成的名称。

```python
from pymilvus import MilvusClient
from uuid import uuid4
import random

# 1. 连接 Milvus（经端口转发的 localhost）
client = MilvusClient(
    uri="http://localhost:19530"
)

# 2. 创建集合
collection_name = "kind_test_" + uuid4().hex

client.create_collection(
    collection_name=collection_name,
    dimension=5,  # 测试用的小向量维度
    metric_type="COSINE",
    consistency_level="Strong"
)

print(f"Collection '{collection_name}' created successfully.")

# 3. 插入模拟数据（向量）
data = [
    {"id": i, "vector": [random.random() for _ in range(5)], "color": "red" if i % 2 == 0 else "blue"}
    for i in range(100)
]

res = client.insert(
    collection_name=collection_name,
    data=data
)

print(f"Inserted {res['insert_count']} entities.")

# 4. 执行向量搜索
# 生成随机查询向量
query_vector = [random.random() for _ in range(5)]

search_res = client.search(
    collection_name=collection_name,
    data=[query_vector],
    limit=3,
    search_params={"metric_type": "COSINE", "params": {}},
    output_fields=["color"]
)

print("\nSearch Results (Top 3 Nearest Neighbors):")
for hits in search_res:
    for hit in hits:
        print(f"ID: {hit['id']}, Score: {hit['distance']:.4f}, Color: {hit['entity'].get('color')}")
```

连接处的注释指的是 kind 实验：在那里端口 `19530` 被转发到 Milvus 代理（[[k8s-milvus-on-kind-with-helm_zh#4. 连接、暂停与删除|I.H.03 连接、暂停与删除]]）；使用 Docker Compose 实验时，同一个 URI 直接访问发布出来的端口。
