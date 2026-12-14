---
title: "III.C.08 Kubernetes Scheduling and Node Placement"
permalink: notes/kubernetes_and_docker/k8s_scheduling_and_node_placement_en
---

[[k8s-scheduling-and-node-placement_zh|III.C.08 中文版]] · [[infrastructure/containers/kubernetes/index|III.C.00 Kubernetes]] · [[kubernetes-and-docker-overview_en|III.C.01 Kubernetes and Docker Overview]]

How to control which node a Pod runs on: direct assignment, static Pods, `nodeSelector`, node affinity, and taints with tolerations. All of them work with node **labels**, explained in [[k8s-labels-selectors-and-annotations_en|III.C.03 Labels, Selectors and Annotations]]. Resource requests also limit where a Pod fits ([[k8s-resources-and-autoscaling_en#1. Requests and limits|III.C.09 Resources §1]]).

## 1. Choosing a mechanism

| Mechanism | What it controls |
|---|---|
| `nodeName` | Direct assignment to a node, bypassing the scheduler (§2) |
| `nodeSelector` | Hard requirement: all specified node labels must match (§4) |
| Required node affinity | Hard requirement with richer label expressions (§5) |
| Preferred node affinity | Weighted preferences among feasible nodes (§5) |
| Taints and tolerations | Whether a Pod can tolerate a node's scheduling or eviction restrictions (§6) |

```mermaid
flowchart TD
  P["New Pod"] --> NN{"spec.nodeName set?"}
  NN -->|yes| K["Kubelet on that node<br/>(scheduler bypassed)"]
  NN -->|no| F["Filter nodes:<br/>nodeSelector, required affinity,<br/>untolerated taints, resources"]
  F --> S["Score the remaining nodes:<br/>preferred affinity weights, …"]
  S --> B["Bind to the best node"]
```

A toleration permits placement; it does not attract a Pod to a node or guarantee placement. Combine it with node affinity when a workload must run on dedicated nodes.

## 2. Manual assignment with nodeName

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: nginx-manual
spec:
  nodeName: my-second-cluster-worker2
  containers:
    - name: nginx
      image: nginx:alpine
```

Direct assignment bypasses scheduler checks, including `NoSchedule` taints. The kubelet can still reject a Pod, and an untolerated `NoExecute` taint can evict it.

## 3. Static Pods

Static Pods are managed directly by the kubelet from a configured source.

- The directory is commonly `/etc/kubernetes/manifests` on kubeadm clusters, but is configurable.
- The kubelet creates a **mirror Pod** in the API for visibility.
- Deleting the mirror does not stop the static Pod; change or remove its source manifest.

See [static Pods](https://kubernetes.io/docs/tasks/configure-pod-container/static-pod/).

## 4. nodeSelector

Label the intended node:

```bash
kubectl label node my-second-cluster-worker storage=ssd --overwrite
```

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: storage-aware-nginx
spec:
  replicas: 3
  selector:
    matchLabels:
      app: storage-aware-nginx
  template:
    metadata:
      labels:
        app: storage-aware-nginx
    spec:
      nodeSelector:
        storage: ssd
      containers:
        - name: nginx
          image: nginx:alpine
```

All `nodeSelector` entries must match the same node. Matching labels do not override resource constraints or taints.

## 5. Node affinity

Pod-spec fragment, under `spec` for a Pod or `spec.template.spec` for a Deployment:

```yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: storage
              operator: In
              values: [ssd, hdd]
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 10
        preference:
          matchExpressions:
            - key: storage
              operator: In
              values: [ssd]
      - weight: 5
        preference:
          matchExpressions:
            - key: storage
              operator: In
              values: [hdd]
```

| Rule | Meaning |
|---|---|
| Expressions within one term | **AND** |
| Separate required `nodeSelectorTerms` | **OR** |
| `nodeSelector` and node affinity both set | Both must be satisfied |
| `IgnoredDuringExecution` | Later label changes do not evict an already running Pod |
| Preferred rules | Contribute to scheduler scoring rather than guaranteeing a node choice |

Operators: `In`, `NotIn`, `Exists` and `DoesNotExist` work as for label selectors ([[k8s-labels-selectors-and-annotations_en#3. Selector operators|III.C.03 Labels §3]]; `NotIn` also matches nodes without the key). Node affinity adds:

| Operator | Match |
|---|---|
| `Gt`, `Lt` | Label value is an integer greater or less than the specified integer |

Zone selection uses the same mechanism with `topology.kubernetes.io/zone`. See [assigning Pods to nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/).

## 6. Taints and tolerations

Taints belong to Nodes; tolerations belong to Pods. Taints are separate from labels.

```bash
kubectl taint node my-second-cluster-worker storage=ssd:NoSchedule
kubectl taint node my-second-cluster-worker2 storage=hdd:NoSchedule
kubectl taint node my-second-cluster-worker storage=ssd:NoSchedule-    # remove the taint
```

| Effect | Behavior for a Pod without a matching toleration |
|---|---|
| `NoSchedule` | Prevents new scheduling; does not evict existing Pods |
| `PreferNoSchedule` | Scheduler tries to avoid the node |
| `NoExecute` | Prevents scheduling and evicts existing Pods |

Pod-spec fragment:

```yaml
tolerations:
  - key: storage
    operator: Equal
    value: ssd
    effect: NoSchedule
```

- `Equal` matches the key and value; `Exists` ignores the value.
- A specified effect must match; omitting the toleration's effect matches all effects for the matching key/value.
- Every relevant untolerated taint still matters.
- `tolerationSeconds` applies only to `NoExecute`: it limits how long the Pod tolerates that taint before eviction. Omitting it tolerates that matching taint indefinitely, not all possible eviction causes.

See [taints and tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/).
