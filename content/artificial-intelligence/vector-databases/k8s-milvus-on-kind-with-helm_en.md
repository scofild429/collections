---
title: "I-E-03 Milvus on kind"
permalink: notes/kubernetes_and_docker/k8s_milvus_on_kind_with_helm_en
---

[[k8s-milvus-on-kind-with-helm_zh|I-E-03 中文版]] · [[artificial-intelligence/vector-databases/index|I-E Vector databases]] · [[kubernetes-and-docker-overview_en|III-C-01 Kubernetes and Docker Overview]]

This page is a complete walk-through. **kind** ("Kubernetes in Docker") runs a small Kubernetes cluster on one machine by pretending each Docker container is a separate computer. You'll create such a cluster with several "nodes", then install the Milvus vector database into it with **Helm**, Kubernetes' package installer. You'll pin an exact package version and read its settings before installing. Helm itself (charts, releases, values) is explained in [[helm-overview_en|III-D-01 the Helm notes]]. The storage claims (PVCs) the package creates are covered in [[k8s-volumes-and-persistent-storage_en|III-C-13 Volumes and Persistent Storage]]. Python examples that use the installed server are in [[milvus-labs_en|I-E-01 Milvus Labs]].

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

Save this as `kind-milvus.yaml`. It's a settings file for kind itself; don't feed it to `kubectl apply`.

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

Five worker containers still share one machine. They don't give you five machines' worth of power, and if the machine fails, they all fail together. Make sure the machine has enough memory, CPU and disk, and a default StorageClass (the rule for creating disks on demand) that the chart's PVCs can use. See the [kind quick start](https://kind.sigs.k8s.io/docs/user/quick-start/).

### 1.1 Optional: reach the API server from another machine

The **API server** is the cluster's front door: `kubectl` sends every command to it. By default, kind's API server only listens on loopback (the machine talking to itself), so `kubectl` only works on the machine that runs kind. To control a cluster on a remote server from your laptop, the API server has to listen on an address your laptop can reach, and its certificate has to list that address. This is a separate `cluster.yaml` to use instead of `kind-milvus.yaml`, not something to add to it:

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

- `203.0.113.10` is an address reserved for examples; replace it with your server's real address.
- `0.0.0.0` makes the API server listen on every network connection the server has. Listing the address in the certificate (its SAN) doesn't control who can reach it. Use this only when you really want remote access; otherwise keep the default, local-only setup.

## 2. Inspect and pin the Helm chart

What Milvus depends on, and which settings its chart accepts, change from one chart version to the next. An earlier version of this lab installed whatever chart version was newest, with these settings changed: `cluster.enabled=true`, `etcd.replicaCount=3`, `pulsar.enabled=false`, `pulsarv3.enabled=false`, `kafka.enabled=true`, `kafka.replicaCount=3` and `minio.mode=distributed`, which turned Kafka on and both kinds of Pulsar off. Don't copy these settings to another version without checking. Today's documentation uses Woodpecker as the default **message queue** (the service Milvus parts use to pass messages), and Milvus doesn't always need Kafka. Follow the [Milvus Helm installation guide](https://milvus.io/docs/install_cluster-helm.md) for the selected release.

```bash
helm repo add milvus https://zilliztech.github.io/milvus-helm/
helm repo update
helm search repo milvus/milvus --versions

# Set CHART_VERSION to a reviewed version from the preceding output.
: "${CHART_VERSION:?Set a Milvus Helm chart version}"
helm show values milvus/milvus --version "$CHART_VERSION" > milvus-values.yaml
```

Read through `milvus-values.yaml` before installing. Look at cluster mode, how much CPU and memory it asks for, whether data is kept on disk, how many etcd copies run, the object storage and the message queue. If you pick Kafka, check the exact settings your chart version uses and the Milvus settings for that queue. Newer charts may silently ignore an old `kafka.replicaCount` setting.

## 3. Render and install

First have Helm show you exactly what it would create (render it), without installing anything:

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

To apply changed settings later, run `helm upgrade --install` with the same chart, version, namespace and values file. It updates the installation, or installs it if it isn't there yet ([[helm-install-and-upgrade_en|III-D-07 Helm Install and Upgrade]]):

```bash
helm upgrade --install my-milvus milvus/milvus \
  --version "$CHART_VERSION" \
  --namespace milvus \
  -f milvus-values.yaml
```

## 4. Connect, pause and remove

**Connect.** The service names depend on the chart and on what you called the installation. List the services to find the Milvus proxy (the part clients talk to). Then forward its port `19530` to your machine; the Python examples in [[milvus-labs_en|I-E-01 Milvus Labs]] connect to `http://localhost:19530`. Replace PROXY_SERVICE with the proxy's service name:

```bash
kubectl get svc -n milvus
kubectl port-forward svc/PROXY_SERVICE 19530:19530 -n milvus
```

**Pause.** Write down how many copies of each part are running, then scale them all to zero. To resume, scale them back to the numbers you wrote down. Scaling to zero stops things; it isn't a backup.

```bash
kubectl get deployment,statefulset -l app.kubernetes.io/instance=my-milvus -n milvus

# Scale matching Deployments
kubectl scale deployment -l app.kubernetes.io/instance=my-milvus --replicas=0 -n milvus

# Scale matching StatefulSets; resource kinds depend on the chart
kubectl scale statefulset -l app.kubernetes.io/instance=my-milvus --replicas=0 -n milvus
```

**Uninstall.** Removing the installation is a different step from pausing:

```bash
helm uninstall my-milvus -n milvus
# Inspect retained volumes separately; do not delete them just to stop a lab.
kubectl get pvc -l app.kubernetes.io/instance=my-milvus -n milvus
```

**Throw away the data.** Do this only if you really want to delete the lab and everything stored in it. After uninstalling, look at the PVCs under both kinds of label, `release=` and `app.kubernetes.io/instance=`, before deleting them. Deleting a PVC can also delete the disk behind it, depending on the [[k8s-volumes-and-persistent-storage_en#2. PersistentVolumes, claims and StorageClasses|III-C-13 reclaim policy]].

```bash
kubectl get pvc -l release=my-milvus -n milvus
kubectl get pvc -l app.kubernetes.io/instance=my-milvus -n milvus
# Destructive cleanup: run only for the inspected, disposable lab volumes.
kubectl delete pvc -l release=my-milvus -n milvus
kubectl delete pvc -l app.kubernetes.io/instance=my-milvus -n milvus
```
