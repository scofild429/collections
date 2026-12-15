---
title: "I-E-02 Qdrant Cluster Labs"
permalink: ai/ai_engineering/qdrant_distributed_labs_en
---

[[qdrant-distributed-labs_zh|I-E-02 中文版]] · [[artificial-intelligence/vector-databases/index|I-E Vector databases]] · [[ai-engineering-overview_en|I-C-01 AI Engineering Overview]]

These are hands-on exercises with the Qdrant vector database running on several machines at once (**distributed mode**). Each machine in the group is a **node**, and the group is a **cluster**. You'll build a three-node cluster with Docker Compose, add and remove a node, and run five copies on Kubernetes as a StatefulSet. How Qdrant compares with other systems is in [[vector-search-and-vector-databases_en#4. Choosing a vector search system|I-D-02 Choosing a vector search system]].

These setups are for learning. The Qdrant `1.16.3` image version is kept as it was; I haven't tested whether the parts work together, how long they take to be ready or how much memory and CPU they need. Save each setup in its own folder.

## 1. Ports and peers

Each Qdrant container listens on three ports:

| Port | Role |
|---|---|
| `6333` | HTTP API |
| `6334` | gRPC API |
| `6335` | Nodes in the cluster talking to each other (each one is a **peer** of the others) |

With `QDRANT__CLUSTER__ENABLED=true`, a node starts in distributed mode. Two command-line options put it in a cluster:

- `--uri` is the node's own address, which the other nodes use to reach it.
- `--bootstrap` names a node that's already in the cluster, to contact when joining. The first node starts without it.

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

Save the following as `compose.yaml`, and start it with `docker compose -p qdrant up -d`. The `-p qdrant` makes Compose name the network `qdrant_default`, which section 2.1 needs.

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

**Watch the port numbers:** on your machine, ports `6334` and `6335` lead to the **HTTP** port of qdrant-2 and qdrant-3. They're not gRPC or peer ports, even though inside a container those numbers mean exactly that.

### 2.1 Add a fourth node

Start the new node on the same Compose network. Keep the backslashes at the ends of the lines; they join the lines into one command:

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

Qdrant splits each collection's data into pieces called **shards** and can keep extra copies (**replicas**) of each one on other nodes. Joining the cluster only makes a node a member. It doesn't copy any existing shards to it or move any there. You have to set up replication for each collection and move or copy shards to the new node yourself.

To remove a node:

1. Move its shard copies to other nodes, or remove them safely.
2. Check that the copies left behind are complete.
3. Remove the node through the cluster API.
4. Stop the node.
5. Delete its storage only when you no longer need its data.

Deleting a node's storage doesn't remove the node from the cluster.

Sources: [Qdrant distributed deployment](https://qdrant.tech/documentation/scaling/distributed_deployment/), [remove-peer API](https://api.qdrant.tech/v-1-14-x/api-reference/distributed/remove-peer).

## 4. A five-pod StatefulSet on Kubernetes

A **StatefulSet** runs several pods that each keep their own name and their own disk. This hand-written one is a lab example, not a finished setup. It needs a Kubernetes cluster, for example the kind cluster from [[k8s-milvus-on-kind-with-helm_en#1. Create a kind cluster|I-E-03 Create a kind cluster]], and a default StorageClass (or a suitable `storageClassName` set by hand) for the PVCs.

- `replicas: 5` means five pods, not five copies of each shard.
- The **headless Service** lists every pod's address, even pods that aren't ready yet (`publishNotReadyAddresses: true`), so they can find each other while starting. Each pod gets a fixed DNS name such as `qdrant-1.qdrant-headless`.
- The startup script starts pod `qdrant-0` as the first node; every other pod joins through it.
- For real use, you'd also need health checks (probes) and CPU and memory limits.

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

To reach the HTTP API from your machine:

```bash
kubectl port-forward svc/qdrant-headless 6333:6333
```

Port-forwarding to this Service picks one pod; it doesn't spread your connection across all five.
