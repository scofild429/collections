---
title: "Milvus on a Local kind Cluster with Helm"
---

# Milvus on a Local kind Cluster with Helm

中文版：[[K8s_Milvus_on_kind_with_Helm_ZH]] · Overview: [[Kubernetes_and_Docker_Overview_EN|Kubernetes and Docker Overview]]

A complete example: create a multi-node kind cluster on one machine, then install the Milvus vector database from a pinned Helm chart after reviewing its values. Helm itself (charts, releases, values) is explained in [[Helm_Overview_EN|the Helm notes]]; the PVCs the chart creates are covered in [[K8s_Volumes_and_Persistent_Storage_EN|Volumes and Persistent Storage]].

```mermaid
flowchart LR
  A["1. kind create cluster<br/>1 control plane + 5 workers"] --> B["2. helm show values<br/>for a pinned chart version"]
  B --> C["3. review milvus-values.yaml"]
  C --> D["4. helm template<br/>(render, inspect)"]
  D --> E["5. helm install"]
  E --> F["6. kubectl get pods,pvc<br/>helm status"]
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

Five worker containers do not provide five machines' worth of capacity or failure isolation. Ensure enough host resources and a suitable default StorageClass for the chart's PVCs.

## 2. Inspect and pin the Helm chart

Milvus dependencies and Helm values vary by chart version. The original Kafka/Pulsar overrides should not be copied across releases unchecked: current documentation uses Woodpecker as the default message queue. Follow the [Milvus Helm installation guide](https://milvus.io/docs/install_cluster-helm.md) for the selected release.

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
