---
title: "III.C.05 Kubernetes Workloads and Rollouts"
permalink: notes/kubernetes_and_docker/k8s_workloads_and_rollouts_en
---

[[k8s-workloads-and-rollouts_zh|III.C.05 中文版]] · [[infrastructure/containers/kubernetes/index|III.C.00 Kubernetes]] · [[kubernetes-and-docker-overview_en|III.C.01 Kubernetes and Docker Overview]]

The controllers that create and replace Pods for you, and a hands-on Deployment update and rollback. Controllers find their Pods through [[k8s-labels-selectors-and-annotations_en#2. Selectors|III.C.03 selectors]]; scaling them is in [[k8s-resources-and-autoscaling_en#3. Scaling options|III.C.09 Resources §3]].

## 1. Workload controllers

| Workload | Role |
|---|---|
| ReplicationController | Legacy controller maintaining a requested number of Pods |
| ReplicaSet | Maintains replicas and supports richer selectors; usually managed by a Deployment |
| Deployment | Manages ReplicaSets, rolling updates, and rollback of Pod templates |
| StatefulSet | Manages Pods with stable identities and storage associations |
| DaemonSet | Runs a Pod on each eligible node, often for networking, logging, or monitoring |
| Job | Runs a task to completion, with retry behavior ([[k8s-pod-lifecycle-and-probes_en#3. Restart policies\|III.C.06 example]]) |
| CronJob | Creates Jobs on a schedule |

A DaemonSet need not run on every node: scheduling constraints still apply. `kube-proxy` is commonly deployed as a DaemonSet, depending on the cluster networking implementation.

## 2. When a Deployment creates a revision

```mermaid
flowchart LR
  D["Deployment mynginx"] -->|"revision 1"| RS1["ReplicaSet (initial image)"]
  D -->|"revision 2: spec.template changed"| RS2["ReplicaSet (updated image)"]
  RS1 -.->|"scaled down during the rollout"| P1["old Pods"]
  RS2 -->|"scaled up"| P2["new Pods"]
```

- A new revision is created when `spec.template` changes, such as an image update.
- Scaling or changing a top-level annotation alone does not create a revision.
- Rollback restores a retained Pod template, not external data or every Deployment field.

See [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

## 3. Lab: update and roll back a Deployment

Set `INITIAL_IMAGE` and `UPDATED_IMAGE` to two tested, distinct NGINX image tags or digests first.

```bash
: "${INITIAL_IMAGE:?Set an initial NGINX image reference}"
: "${UPDATED_IMAGE:?Set an updated NGINX image reference}"

kubectl create deployment mynginx --image="$INITIAL_IMAGE" --replicas=2
kubectl annotate deployment mynginx \
  kubernetes.io/change-cause="Initial release" --overwrite
kubectl rollout status deployment/mynginx
kubectl rollout history deployment/mynginx

# Pause to apply the new description and image before starting the rollout.
kubectl rollout pause deployment/mynginx
kubectl annotate deployment mynginx \
  kubernetes.io/change-cause="Update NGINX image" --overwrite
kubectl set image deployment/mynginx nginx="$UPDATED_IMAGE"
kubectl rollout resume deployment/mynginx
kubectl rollout status deployment/mynginx
kubectl rollout history deployment/mynginx
kubectl exec deployment/mynginx -- nginx -v

# Inspect retained revisions before choosing one.
kubectl rollout history deployment/mynginx --revision=1
kubectl rollout undo deployment/mynginx --to-revision=1
kubectl rollout status deployment/mynginx
kubectl exec deployment/mynginx -- nginx -v

# Clean up the lab deployment.
kubectl delete deployment mynginx
```

## 4. Change-cause and `set image`

- `kubernetes.io/change-cause` supplies the history description; a generic `description` annotation does not.
- Use explicit annotations instead of the obsolete `--record` workflow.
- `kubectl set image` supports several workload types, but Deployment revision management is distinct from updating a bare ReplicaSet or ReplicationController.
