---
title: "I-E-01 Milvus Labs"
permalink: ai/ai_engineering/milvus_labs_en
---

[[milvus-labs_zh|I-E-01 中文版]] · [[artificial-intelligence/vector-databases/index|I-E Vector databases]] · [[ai-engineering-overview_en|I-C-01 AI Engineering Overview]]

These are hands-on exercises with the Milvus vector database. You'll run a single-server Milvus (**Milvus Standalone**) with Docker Compose, check that a running server responds, and add and search some test data. Running Milvus on a small Kubernetes cluster on your own machine is covered in [[k8s-milvus-on-kind-with-helm_en|I-E-03 Milvus on a Local kind Cluster with Helm]]. How Milvus compares with other systems is in [[vector-search-and-vector-databases_en#4. Choosing a vector search system|I-D-02 Choosing a vector search system]].

These setups are for learning. The Milvus `2.5.0` image version is kept as it was; I haven't tested whether the parts work together, how long they take to be ready or how much memory and CPU they need. Save each setup in its own folder.

## 1. Milvus Standalone with Docker Compose

**Docker Compose** starts several containers together from one file. Save the following as `compose.yaml`. Milvus needs two helpers here: **etcd** keeps the bookkeeping (which collections exist and so on), and **MinIO** stores the data files. The default passwords are only fine for a throwaway lab on your own machine, and the ports are only open to the machine itself (loopback). Starting the helpers first doesn't guarantee they're ready when Milvus needs them.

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

## 2. Diagnose a running server

This check tests three things in turn: that you can connect, that you can list the collections and that you can write. It creates a temporary collection with a unique name and deletes only that one.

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

A request can time out even though the server finished it. If creating the collection times out, look up the printed test name before cleaning up; a timeout alone doesn't tell you whether it worked.

When a request fails, the error doesn't tell you which of the helper services behind Milvus failed. Look at the service addresses, the login, the time limits, the Kubernetes pod events and the server logs. Listing collections isn't a direct test of etcd, and a failed create doesn't prove Kafka is down.

You may still meet PyMilvus's older style of calls: `connections.connect("default", host="localhost", port="19530", timeout=5)`, `utility.get_server_version()` and `utility.list_collections()`, followed by creating a collection with four-number vectors, an `INT64` ID and a `FLOAT_VECTOR` field. They run the same tests and also get the server version. None of them on its own tells you that a particular helper service is healthy.

## 3. Insert and search smoke test

A **smoke test** is a quick check that the basics work. This one uses a collection with a unique name and **strong consistency**, so a search straight after adding data is sure to see it. Random vectors check that the calls work, not that results make sense. The collection is left in place so you can look at it; when you're done, delete only this generated name.

```python
from pymilvus import MilvusClient
from uuid import uuid4
import random

# 1. Connect to Milvus (Localhost via Port-Forward)
client = MilvusClient(
    uri="http://localhost:19530"
)

# 2. Create a Collection
collection_name = "kind_test_" + uuid4().hex

client.create_collection(
    collection_name=collection_name,
    dimension=5,  # Small vector dimension for testing
    metric_type="COSINE",
    consistency_level="Strong"
)

print(f"Collection '{collection_name}' created successfully.")

# 3. Insert Mock Data (Vectors)
data = [
    {"id": i, "vector": [random.random() for _ in range(5)], "color": "red" if i % 2 == 0 else "blue"}
    for i in range(100)
]

res = client.insert(
    collection_name=collection_name,
    data=data
)

print(f"Inserted {res['insert_count']} entities.")

# 4. Perform a Vector Search
# Generate a random query vector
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

The comment on the connection line refers to the kind lab, where port `19530` is forwarded to the Milvus proxy ([[k8s-milvus-on-kind-with-helm_en#4. Connect, pause and remove|I-E-03 connect, pause and remove]]). With the Docker Compose lab, the same address reaches the open port directly.
