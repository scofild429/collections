---
title: "I.H.03 Milvus on a Local kind Cluster with Helm"
permalink: notes/kubernetes_and_docker/k8s_milvus_on_kind_with_helm_en
---

[[k8s-milvus-on-kind-with-helm_zh|I.H.03 中文版]] · [[artificial-intelligence/engineering/vector-databases/index|I.H.00 Vector database labs]] · [[kubernetes-and-docker-overview_en|III.C.01 Kubernetes and Docker Overview]]

A complete example: create a multi-node kind cluster on one machine, then install the Milvus vector database from a pinned Helm chart after reviewing its values. Helm itself (charts, releases, values) is explained in [[helm-overview_en|III.D.01 the Helm notes]]; the PVCs the chart creates are covered in [[k8s-volumes-and-persistent-storage_en|III.C.13 Volumes and Persistent Storage]]. Python examples that use the installed server are in [[milvus-labs_en|I.H.01 Milvus Labs]].

```mermaid
flowchart LR
  A["1. kind create cluster<br/>1 control plane + 5 workers"] --> B["2. helm show values<br/>for a pinned chart version"]
  B --> C["3. review milvus-values.yaml"]
  C --> D["4. helm template<br/>(render, inspect)"]
  D --> E["5. helm install"]
  E --> F["6. kubectl get pods,pvc<br/>helm status"]
  F --> G["7. port-forward 19530<br/>pause or uninstall"]
```

## 1. Create a kind cluster

Save this as `kind-milvus.yaml`. It is a kind configuration file, not a manifest for `kubectl apply`.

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

Five worker containers do not provide five machines' worth of capacity or failure isolation. Ensure enough host resources and a suitable default StorageClass for the chart's PVCs. See the [kind quick start](https://kind.sigs.k8s.io/docs/user/quick-start/).

### 1.1 Optional: reach the API server from another machine

By default, the kind API server listens on loopback, so `kubectl` works only on the machine that runs kind. To use a cluster on a remote server from your laptop, the API server must listen on an address the laptop can reach, and its certificate must list that address. The following is an alternative `cluster.yaml`, not an addition to `kind-milvus.yaml`:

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
          - "127.0.0.1"           # <--- Crucial for Local access (Remote Server)
          - "localhost"           # <--- Good practice
          - "203.0.113.10"     # <--- Crucial for Remote access (Your Laptop)
  - role: worker
  - role: worker
  - role: worker
  - role: worker
```

```bash
kind create cluster --config cluster.yaml
```

- `203.0.113.10` is a documentation address; replace it with the server's actual address.
- `0.0.0.0` makes the API server listen on every interface of the server. A certificate SAN does not provide routing or access control. Use this configuration only for an intentionally remote API server; for local-only use, keep the default loopback configuration.

## 2. Inspect and pin the Helm chart

Milvus dependencies and Helm values vary by chart version. An earlier version of this lab installed an unpinned chart with these overrides: `cluster.enabled=true`, `etcd.replicaCount=3`, `pulsar.enabled=false`, `pulsarv3.enabled=false`, `kafka.enabled=true`, `kafka.replicaCount=3` and `minio.mode=distributed`, which enabled Kafka and disabled both Pulsar variants. Do not copy these overrides across releases unchecked: current documentation uses Woodpecker as the default message queue, and Kafka is not a universal Milvus dependency. Follow the [Milvus Helm installation guide](https://milvus.io/docs/install_cluster-helm.md) for the selected release.

```bash
helm repo add milvus https://zilliztech.github.io/milvus-helm/
helm repo update
helm search repo milvus/milvus --versions

# Set CHART_VERSION to a reviewed version from the preceding output.
: "${CHART_VERSION:?Set a Milvus Helm chart version}"
helm show values milvus/milvus --version "$CHART_VERSION" > milvus-values.yaml
```

Review `milvus-values.yaml`, including cluster mode, resource requirements, persistence, etcd replicas, object storage, and the message queue. If choosing Kafka, check the selected chart's exact values and the Milvus configuration for that queue; a historical `kafka.replicaCount` override may be ignored by newer charts.

## 3. Render and install

Render before installing:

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

To apply edited values later, run `helm upgrade --install` with the same chart, version, namespace and values file. It upgrades the release, or installs it if it does not exist yet ([[helm-install-and-upgrade_en|III.D.07 Helm Install and Upgrade]]):

```bash
helm upgrade --install my-milvus milvus/milvus \
  --version "$CHART_VERSION" \
  --namespace milvus \
  -f milvus-values.yaml
```

## 4. Connect, pause and remove

**Connect.** Service names depend on the chart and the release. List the services to find the Milvus proxy, then forward its client port `19530`; the Python examples in [[milvus-labs_en|I.H.01 Milvus Labs]] connect to `http://localhost:19530`. Replace PROXY_SERVICE with the proxy's service name:

```bash
kubectl get svc -n milvus
kubectl port-forward svc/PROXY_SERVICE 19530:19530 -n milvus
```

**Pause.** Record the current replica counts first, then scale the release's workloads to zero. To resume, scale them back to the recorded counts. Scaling to zero is not a backup.

```bash
kubectl get deployment,statefulset -l app.kubernetes.io/instance=my-milvus -n milvus

# Scale matching Deployments
kubectl scale deployment -l app.kubernetes.io/instance=my-milvus --replicas=0 -n milvus

# Scale matching StatefulSets; resource kinds depend on the chart
kubectl scale statefulset -l app.kubernetes.io/instance=my-milvus --replicas=0 -n milvus
```

**Uninstall.** Uninstalling is a separate step from pausing:

```bash
helm uninstall my-milvus -n milvus
# Inspect retained volumes separately; do not delete them just to stop a lab.
kubectl get pvc -l app.kubernetes.io/instance=my-milvus -n milvus
```

**Discard the data.** Only when you intend to discard the lab and its stored data: after uninstalling, inspect the PVCs under both label conventions, `release=` and `app.kubernetes.io/instance=`, before deleting them. Deleting a PVC can delete its backing volume, depending on the [[k8s-volumes-and-persistent-storage_en#2. PersistentVolumes, claims and StorageClasses|III.C.13 reclaim policy]].

```bash
kubectl get pvc -l release=my-milvus -n milvus
kubectl get pvc -l app.kubernetes.io/instance=my-milvus -n milvus
# Destructive cleanup: run only for the inspected, disposable lab volumes.
kubectl delete pvc -l release=my-milvus -n milvus
kubectl delete pvc -l app.kubernetes.io/instance=my-milvus -n milvus
```
