---
title: "III-C-08 Pod Scheduling"
permalink: notes/kubernetes_and_docker/k8s_scheduling_and_node_placement_en
---

[[k8s-scheduling-and-node-placement_zh|III-C-08 中文版]] · [[infrastructure/kubernetes/index|III-C Kubernetes]] · [[kubernetes-and-docker-overview_en|III-C-01 Kubernetes and Docker Overview]]

Normally the **scheduler** picks a machine (**node**) for each Pod by itself. This page shows the ways to steer that choice: naming the node directly, static Pods, `nodeSelector`, node affinity, and taints with tolerations. All of them rely on node **labels**, explained in [[k8s-labels-selectors-and-annotations_en|III-C-03 Labels, Selectors and Annotations]]. Resource requests also limit where a Pod fits ([[k8s-resources-and-autoscaling_en#1. Requests and limits|III-C-09 Resources §1]]).

## 1. Choosing a mechanism

| Mechanism | What it controls |
|---|---|
| `nodeName` | Put the Pod on this exact node, skipping the scheduler (§2) |
| `nodeSelector` | A must: the node has to have all these labels (§4) |
| Required node affinity | A must, with more flexible label rules (§5) |
| Preferred node affinity | Nice-to-haves with weights, among the nodes that fit (§5) |
| Taints and tolerations | A node can keep Pods away; a Pod can say it accepts that (§6) |

```mermaid
flowchart TD
  P["New Pod"] --> NN{"spec.nodeName set?"}
  NN -->|yes| K["Kubelet on that node<br/>(scheduler bypassed)"]
  NN -->|no| F["Filter nodes:<br/>nodeSelector, required affinity,<br/>untolerated taints, resources"]
  F --> S["Score the remaining nodes:<br/>preferred affinity weights, …"]
  S --> B["Bind to the best node"]
```

A toleration only *allows* a Pod onto a node; it doesn't draw the Pod there or guarantee it lands there. If an app must run only on its own reserved nodes, combine the toleration with node affinity.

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

Naming the node skips all the scheduler's checks, including `NoSchedule` taints. The node's kubelet can still refuse the Pod, and a `NoExecute` taint the Pod doesn't tolerate can still throw it off.

## 3. Static Pods

Static Pods are run directly by one node's kubelet, from files in a set location, without going through the rest of Kubernetes.

- On kubeadm clusters, that folder is usually `/etc/kubernetes/manifests`, but it can be changed.
- The kubelet creates a **mirror Pod** in the API so you can see the static Pod with `kubectl`.
- Deleting the mirror doesn't stop the static Pod. To stop it, change or remove its file.

See [static Pods](https://kubernetes.io/docs/tasks/configure-pod-container/static-pod/).

## 4. nodeSelector

Put a label on the node you want:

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

One node has to match every `nodeSelector` entry. Matching labels don't override lack of room (CPU, memory) or taints.

### 4.1 Keep a Pod on the right CPU architecture

Every node already carries [well-known labels](https://kubernetes.io/docs/reference/labels-annotations-taints/) for its operating system and CPU architecture. Show them as extra columns:

```bash
kubectl get nodes -L kubernetes.io/arch,kubernetes.io/os
```

For a Pod whose image exists only for amd64, constrain the Pod spec:

```yaml
spec:
  nodeSelector:
    kubernetes.io/os: linux
    kubernetes.io/arch: amd64
```

For a Deployment, put `nodeSelector` under `spec.template.spec`, as in the example above. For ARM64, change the architecture value to `arm64`.

The scheduler doesn't generally check which platforms an image supports before it places the Pod. A multi-platform image lets the container runtime pick the matching variant ([[docker-multi-platform-images_en#2. One tag, several images|III-B-03 Multi-Arch Images §2]]); a single-platform workload needs a rule like this one. A workload that needs a CPU feature such as AVX2 may need extra node labels and affinity rules (§5), because the architecture label doesn't say which extensions a node has ([[cpu-instruction-set-extensions_en#3. x86-64 feature levels|VII-I-03 CPU Extensions §3]]).

## 5. Node affinity

Part of a Pod definition; put it under `spec` for a Pod or `spec.template.spec` for a Deployment:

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
| Several expressions in one term | All must match (**AND**) |
| Several required `nodeSelectorTerms` | Any one is enough (**OR**) |
| `nodeSelector` and node affinity both set | Both must be met |
| `IgnoredDuringExecution` | If a node's labels change later, Pods already running there stay |
| Preferred rules | Add points when the scheduler compares nodes; they don't guarantee the choice |

Operators: `In`, `NotIn`, `Exists` and `DoesNotExist` work as for label selectors ([[k8s-labels-selectors-and-annotations_en#3. Selector operators|III-C-03 Labels §3]]; `NotIn` also matches nodes without the key). Node affinity adds:

| Operator | Match |
|---|---|
| `Gt`, `Lt` | The label's value is a whole number greater than, or less than, the one given |

Choosing a zone (for example, one data center out of several) works the same way, with the `topology.kubernetes.io/zone` label. See [assigning Pods to nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/).

## 6. Taints and tolerations

A **taint** is a "keep out" sign on a node; a **toleration** on a Pod says "that sign doesn't apply to me". Taints go on Nodes, tolerations on Pods, and taints are separate from labels.

```bash
kubectl taint node my-second-cluster-worker storage=ssd:NoSchedule
kubectl taint node my-second-cluster-worker2 storage=hdd:NoSchedule
kubectl taint node my-second-cluster-worker storage=ssd:NoSchedule-    # remove the taint
```

| Effect | Behavior for a Pod without a matching toleration |
|---|---|
| `NoSchedule` | No new Pods are placed there; Pods already running stay |
| `PreferNoSchedule` | The scheduler tries to avoid the node |
| `NoExecute` | No new Pods, and Pods already running are removed (**evicted**) |

Part of a Pod definition:

```yaml
tolerations:
  - key: storage
    operator: Equal
    value: ssd
    effect: NoSchedule
```

- `Equal` must match the key and the value; `Exists` only needs the key.
- If the toleration names an effect, it has to match. If it leaves the effect out, it covers every effect for that key and value.
- Any other taint on the node that the Pod doesn't tolerate still keeps it out.
- `tolerationSeconds` only applies to `NoExecute`: it's how long the Pod may stay after the taint appears before it's evicted. Leave it out and the Pod stays for good, as far as that taint goes; other reasons can still evict it.

See [taints and tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/).
