---
title: "I-E-01 Milvus 实验"
unlisted: true
permalink: ai/ai_engineering/milvus_labs_zh
---

[[milvus-labs_en|I-E-01 English]] · [[artificial-intelligence/vector-databases/index|I-E 向量数据库]] · [[ai-engineering-overview_zh|I-C-01 AI 工程总览]]

这些是 Milvus 向量数据库的动手练习。你会用 Docker Compose 运行一个单服务器的 Milvus（**Milvus Standalone**），检查一个正在运行的服务器有没有响应，再插入并搜索一些测试数据。在你自己电脑上的小型 Kubernetes 集群里运行 Milvus，见 [[k8s-milvus-on-kind-with-helm_zh|I-E-03 用 kind 和 Helm 在本地部署 Milvus]]。Milvus 和其他系统的比较见 [[vector-search-and-vector-databases_zh#4. 选择向量搜索系统|I-D-02 选择向量搜索系统]]。

这些配置是用来学习的。Milvus `2.5.0` 镜像版本保持原样；我没有测试过各部分能不能配合工作、要多久才能就绪，也没测过它们需要多少内存和 CPU。每个配置放在单独的文件夹里。

## 1. 用 Docker Compose 运行 Milvus Standalone

**Docker Compose** 用一个文件同时启动好几个容器。把下面的内容保存为 `compose.yaml`。Milvus 在这里需要两个帮手：**etcd** 负责记账（有哪些集合等等），**MinIO** 存放数据文件。默认密码只适合在你自己电脑上用完就扔的实验，端口也只对本机开放（回环地址）。先启动帮手，并不能保证 Milvus 需要它们时它们已经准备好了。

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

以前的检查用的是 PyMilvus 旧式的调用：`connections.connect("default", host="localhost", port="19530", timeout=5)`、`utility.get_server_version()` 和 `utility.list_collections()`，然后创建一个集合，里面有一个 `INT64` ID 字段和一个四维的 `FLOAT_VECTOR` 字段。这些调用分别测试能不能连上、拿到版本、列出集合和写入。单靠其中任何一项，都没法说明 Milvus 背后某个具体的帮手服务是健康的。下面的检查用的是新式的客户端写法，保留了连接、列举和写入三项测试。

请求失败时，错误信息不会告诉你是哪个帮手出了问题。要去看服务地址、登录、超时设置、Kubernetes Pod 事件和服务器日志。列出集合并不能直接测试 etcd，创建失败也不能证明 Kafka 挂了。这个检查会创建一个名字唯一的临时集合，并且只删除这一个。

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

请求可能已经在服务器上完成，客户端却仍然报告超时。如果创建集合超时了，清理之前先按打印出来的测试名称查一下；光凭超时，你不知道它到底成功了没有。

## 3. 插入与搜索的冒烟测试

**冒烟测试**（smoke test）是快速检查一下基本功能能不能用。这个测试用一个名字唯一的集合和 **强一致性**（strong consistency），所以加完数据马上搜索，一定能看到它。随机向量检查的是调用能不能用，而不是结果有没有意义。集合会留下来让你查看；用完后，只删除这个生成的名称。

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

连接那一行的注释指的是 kind 实验，在那里端口 `19530` 被转发到 Milvus 代理（[[k8s-milvus-on-kind-with-helm_zh#4. 连接、暂停与删除|I-E-03 连接、暂停与删除]]）。用 Docker Compose 实验时，同一个地址直接连到开放的端口。
