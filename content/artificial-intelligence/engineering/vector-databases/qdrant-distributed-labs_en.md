---
title: "I.H.02 Qdrant Distributed Labs"
permalink: ai/ai_engineering/qdrant_distributed_labs_en
---

[[qdrant-distributed-labs_zh|I.H.02 中文版]] · [[artificial-intelligence/engineering/vector-databases/index|I.H.00 Vector database labs]] · [[ai-engineering-overview_en|I.F.01 AI Engineering Overview]]

Hands-on labs for Qdrant in distributed mode: a three-node cluster with Docker Compose, adding and removing a node, and a five-pod StatefulSet on Kubernetes. How Qdrant compares with other systems is in [[vector-search-and-vector-databases_en#4. Choosing a vector search system|I.G.02 Choosing a vector search system]].

These configurations are learning examples. The pinned Qdrant `1.16.3` image is kept for context; interoperability, readiness and resource needs have not been runtime-tested. Save each configuration in its own lab directory.

## 1. Ports and peers

Each Qdrant container listens on three ports:

| Port | Role |
|---|---|
| `6333` | HTTP API |
| `6334` | gRPC API |
| `6335` | Peer communication between the nodes of a cluster |

With `QDRANT__CLUSTER__ENABLED=true`, a node starts in distributed mode. Two command-line flags place it in a cluster:

- `--uri` is the node's own peer address, which the other nodes use to reach it.
- `--bootstrap` names an existing peer to contact when joining. The first node starts without it.

## 2. A three-node cluster with Docker Compose

```mermaid
flowchart LR
  H["Host 127.0.0.1"] -->|":6333"| N1["qdrant-1<br/>initial peer"]
  H -->|":6334"| N2["qdrant-2"]
  H -->|":6335"| N3["qdrant-3"]
  H -->|":6338"| N4["qdrant-4<br/>added later"]
  N2 -.->|"bootstrap via :6335"| N1
  N3 -.->|"bootstrap via :6335"| N1
  N4 -.->|"bootstrap via :6335"| N1
```

Save the following as `compose.yaml`, and start it with `docker compose -p qdrant up -d` so that the network used in section 2.1 is named `qdrant_default`.

```yaml
services:
  # Node 1: Initial bootstrap peer; leadership is elected
  qdrant-1:
    image: qdrant/qdrant:v1.16.3
    container_name: qdrant-1
    ports:
      - "127.0.0.1:6333:6333"
    environment:
      - QDRANT__CLUSTER__ENABLED=true
    # Explicitly tell Node 1 its own address
    command: ["./qdrant", "--uri", "http://qdrant-1:6335"]
    volumes:
      - ./storage-1:/qdrant/storage

  # Node 2: The Joiner
  qdrant-2:
    image: qdrant/qdrant:v1.16.3
    container_name: qdrant-2
    ports:
      - "127.0.0.1:6334:6333"  # Different host port for testing
    environment:
      - QDRANT__CLUSTER__ENABLED=true
    # Advertise reachable peer URLs using the documented CLI flags
    # 1. --bootstrap: Contact an existing peer to join cluster membership
    # 2. --uri: "My name is qdrant-2"
    command: ["./qdrant", "--bootstrap", "http://qdrant-1:6335", "--uri", "http://qdrant-2:6335"]
    volumes:
      - ./storage-2:/qdrant/storage
    depends_on:
      - qdrant-1

  # Node 3: The Joiner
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

**Host ports:** host ports `6334` and `6335` are mapped to the **HTTP** port of qdrant-2 and qdrant-3. They are not gRPC or peer endpoints, even though the numbers match those roles inside a container.

### 2.1 Add a fourth node

Start the node on the same Compose network. The shell continuation characters are required:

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

## 3. Membership is not data placement

Joining the cluster only establishes membership. Adding a peer neither replicates nor rebalances the shards of existing collections: configure collection replication, and move or replicate shards to the new peer as needed.

To remove a node:

1. Migrate its shard replicas to other peers, or remove them safely.
2. Verify that the remaining copies are complete.
3. Remove the peer through the cluster API.
4. Stop the node.
5. Delete its volume only when its data is no longer needed.

Deleting a node's storage does not remove the node from the cluster.

Sources: [Qdrant distributed deployment](https://qdrant.tech/documentation/scaling/distributed_deployment/), [remove-peer API](https://api.qdrant.tech/v-1-14-x/api-reference/distributed/remove-peer).

## 4. A five-pod StatefulSet on Kubernetes

This hand-written StatefulSet is an illustrative lab manifest. It needs a cluster, for example the kind cluster from [[k8s-milvus-on-kind-with-helm_en#1. Create a kind cluster|I.H.03 Create a kind cluster]], and a default StorageClass (or an explicit, compatible `storageClassName`) for the PVCs.

- `replicas: 5` counts pods, not copies of each data shard.
- The headless Service publishes the pod addresses during bootstrap, including pods that are not ready yet (`publishNotReadyAddresses: true`). Each pod gets a stable DNS name such as `qdrant-1.qdrant-headless`.
- The startup script starts pod `qdrant-0` as the initial peer; every other pod bootstraps from it.
- A production rollout also needs suitable probes and resource settings.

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
    name: p2p      # The internal communication port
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
        # 1. Enable Distributed Mode
        - name: QDRANT__CLUSTER__ENABLED
          value: "true"
        # 2. Get the Pod Name (e.g., qdrant-0) dynamically
        - name: POD_NAME
          valueFrom:
            fieldRef:
              fieldPath: metadata.name
        # 3. Construct the Bootstrap URL (Everyone points to node 0)
        - name: BOOTSTRAP_PEER
          value: "http://qdrant-0.qdrant-headless:6335"

        # The Startup Command
        command:
        - /bin/bash
        - -c
        - |
          # Construct my own full DNS name (e.g., http://qdrant-1.qdrant-headless:6335)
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

  # Request 10GB of disk for each pod
  volumeClaimTemplates:
  - metadata:
      name: qdrant-storage
    spec:
      accessModes: [ "ReadWriteOnce" ]
      resources:
        requests:
          storage: 10Gi
```

To reach the HTTP API from the host:

```bash
kubectl port-forward svc/qdrant-headless 6333:6333
```

Port-forwarding this Service selects one pod; it does not balance a forwarded connection across all five pods.
