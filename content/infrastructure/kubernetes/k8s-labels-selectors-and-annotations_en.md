---
title: "III-C-03 Labels, Selectors"
permalink: notes/kubernetes_and_docker/k8s_labels_selectors_and_annotations_en
---

[[k8s-labels-selectors-and-annotations_zh|III-C-03 中文版]] · [[infrastructure/kubernetes/index|III-C Kubernetes]] · [[kubernetes-and-docker-overview_en|III-C-01 Kubernetes and Docker Overview]]

**Labels** are short name tags, like `app: web`, that you stick on Kubernetes objects. They're how objects find each other: a Deployment finds its Pods, a Service finds the Pods to send traffic to, and a Pod finds suitable machines (nodes). A **selector** is the search rule that picks objects by their labels.

This page covers labels, the two styles of selector and their operators, and **annotations**, which are notes attached to objects. Selecting **nodes** for a Pod is in [[k8s-scheduling-and-node-placement_en|III-C-08 Scheduling and Node Placement]].

## 1. Labels

A label is a key and a value (`app: web`) used to group and pick out objects. You can put labels on Nodes, Pods, Services and other objects, not just Pods. Individual containers can't be picked by label, because Kubernetes doesn't treat them as separate objects.

```bash
kubectl label node my-second-cluster-worker env=prod
kubectl label node my-second-cluster-worker storage=ssd
kubectl label node my-second-cluster-worker storage-          # remove the label
kubectl get pods -l 'app=nginx,environment notin (development)'
```

## 2. Selectors

| Selector style | Used by |
|---|---|
| A simple list of labels that must match exactly | Services, ReplicationControllers |
| `matchLabels` and/or `matchExpressions` | ReplicaSets, Deployments |
| Created for you | Jobs (CronJobs create Jobs) |

Which selector fields you can use depends on the kind of object.

Part of a Deployment's selector, placed under `spec`:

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

Every rule in this selector must match. The labels in the Deployment's Pod template must also fit the selector, or Kubernetes rejects it. See [labels and selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/).

## 3. Selector operators

| Operator | Takes `values`? | Matches |
|---|---|---|
| `In` | Yes | The label's value is one of the listed values |
| `NotIn` | Yes | The label's value isn't in the list, **or the label is missing altogether** |
| `Exists` | No | The label is there (any value) |
| `DoesNotExist` | No | The label isn't there |

Node affinity adds `Gt` and `Lt` ([[k8s-scheduling-and-node-placement_en#5. Node affinity|III-C-08 Scheduling §5]]).

## 4. Annotations

Annotations hold extra information about an object, such as a description or settings for some tool. Unlike labels, they aren't used to select anything.

| Where | Applies to |
|---|---|
| `metadata.annotations` | The object itself |
| `spec.template.metadata.annotations` | The Pods a Deployment (or similar) creates |

Changing anything in a Deployment's Pod template, annotations included, replaces its Pods with new ones (a **rollout**). Changing only the Deployment's own labels and annotations doesn't ([[k8s-workloads-and-rollouts_en#2. When a Deployment creates a revision|III-C-05 Workloads §2]]).
