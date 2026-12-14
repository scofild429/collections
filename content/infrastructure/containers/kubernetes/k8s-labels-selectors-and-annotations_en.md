---
title: "III.C.03 Kubernetes Labels, Selectors and Annotations"
permalink: notes/kubernetes_and_docker/k8s_labels_selectors_and_annotations_en
---

[[k8s-labels-selectors-and-annotations_zh|III.C.03 中文版]] · [[infrastructure/containers/kubernetes/index|III.C.00 Kubernetes]] · [[kubernetes-and-docker-overview_en|III.C.01 Kubernetes and Docker Overview]]

Labels are how Kubernetes objects find each other: a Deployment finds its Pods, a Service finds its endpoints, a Pod finds suitable nodes. This note covers labels, the two selector styles and their operators, and annotations. Selecting **nodes** for a Pod is in [[k8s-scheduling-and-node-placement_en|III.C.08 Scheduling and Node Placement]].

## 1. Labels

Labels are key-value metadata used to group and select Kubernetes objects. They can be attached to Nodes, Pods, Services, and other objects; they are not limited to Pods. Containers are not independently selectable API objects.

```bash
kubectl label node my-second-cluster-worker env=prod
kubectl label node my-second-cluster-worker storage=ssd
kubectl label node my-second-cluster-worker storage-          # remove the label
kubectl get pods -l 'app=nginx,environment notin (development)'
```

## 2. Selectors

| Selector style | Used by |
|---|---|
| Simple equality-based map | Services, ReplicationControllers |
| `matchLabels` and/or `matchExpressions` | ReplicaSets, Deployments |
| Generated automatically | Jobs (CronJobs create Jobs) |

Supported selector fields depend on the API resource.

Deployment selector fragment, placed under `spec`:

```yaml
selector:
  matchLabels:
    app: nginx
  matchExpressions:
    - key: environment
      operator: NotIn
      values: [development]
    - key: tier
      operator: Exists
    - key: debug
      operator: DoesNotExist
```

All requirements in this selector must match, and the Pod template labels must satisfy it. See [labels and selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/).

## 3. Selector operators

| Operator | Takes `values`? | Matches |
|---|---|---|
| `In` | Yes | Label value belongs to the set |
| `NotIn` | Yes | Label value is outside the set, **or the key is absent** |
| `Exists` | No | Label key exists |
| `DoesNotExist` | No | Label key is absent |

Node affinity adds `Gt` and `Lt` ([[k8s-scheduling-and-node-placement_en#5. Node affinity|III.C.08 Scheduling §5]]).

## 4. Annotations

Annotations store descriptive or tool-specific metadata.

| Where | Applies to |
|---|---|
| `metadata.annotations` | The object itself |
| `spec.template.metadata.annotations` | Pods created by a workload |

Changing a Deployment's Pod template triggers a rollout; changing only its top-level metadata does not ([[k8s-workloads-and-rollouts_en#2. When a Deployment creates a revision|III.C.05 Workloads §2]]).
