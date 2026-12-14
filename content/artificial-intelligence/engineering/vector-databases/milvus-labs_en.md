---
title: "I.H.01 Milvus Labs: Standalone, Diagnostics and a Smoke Test"
permalink: ai/ai_engineering/milvus_labs_en
---

[[milvus-labs_zh|I.H.01 中文版]] · [[artificial-intelligence/engineering/vector-databases/index|I.H.00 Vector database labs]] · [[ai-engineering-overview_en|I.F.01 AI Engineering Overview]]

Hands-on labs for the Milvus vector database: run Milvus Standalone with Docker Compose, probe a running server, and insert and search test data. Running Milvus on a local Kubernetes cluster is covered in [[k8s-milvus-on-kind-with-helm_en|I.H.03 Milvus on a Local kind Cluster with Helm]]; how Milvus compares with other systems is in [[vector-search-and-vector-databases_en#4. Choosing a vector search system|I.G.02 Choosing a vector search system]].

These configurations are learning examples. The pinned Milvus `2.5.0` image is kept for context; interoperability, readiness and resource needs have not been runtime-tested. Save each configuration in its own lab directory.

## 1. Milvus Standalone with Docker Compose

Save the following as `compose.yaml`. This lab uses etcd for metadata and MinIO for object storage. The default credentials are for a disposable local lab, and the published ports are bound to loopback. Dependency startup order alone does not guarantee readiness.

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

An older diagnostic used the PyMilvus ORM APIs `connections.connect("default", host="localhost", port="19530", timeout=5)`, `utility.get_server_version()` and `utility.list_collections()`, followed by creating a four-dimensional collection with an `INT64` primary key and a `FLOAT_VECTOR` field. These are connection, version, listing and write probes; none of them alone establishes the health of a particular backend dependency. The client-API probe below keeps the connection, listing and write checks.

A failed RPC does not identify which dependency failed. Check the service endpoints, authentication, timeouts, pod events and server logs. Listing collections is not a direct etcd health test, and a failed collection creation does not prove that Kafka is down. The probe creates a uniquely named temporary collection and removes only that collection.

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

If the creation times out after the server has committed it, look up the printed probe name before cleaning up; a timeout alone does not tell you whether the operation completed.

## 3. Insert and search smoke test

This smoke test uses a unique collection and strong consistency, so the search that follows immediately can see the insert. Random vectors test the interface, not semantic relevance. The collection is left in place for inspection; when finished, drop only this generated name.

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

The connection comment refers to the kind lab, where port `19530` is forwarded to the Milvus proxy ([[k8s-milvus-on-kind-with-helm_en#4. Connect, pause and remove|I.H.03 connect, pause and remove]]); with the Docker Compose lab, the same URI reaches the published port directly.
