---
title: "III-C-05 Workloads, Rollouts"
permalink: notes/kubernetes_and_docker/k8s_workloads_and_rollouts_en
---

[[k8s-workloads-and-rollouts_zh|III-C-05 中文版]] · [[infrastructure/kubernetes/index|III-C Kubernetes]] · [[kubernetes-and-docker-overview_en|III-C-01 Kubernetes and Docker Overview]]

You rarely create Pods by hand. Instead, you tell a **controller** what you want ("keep three copies of this app running") and it creates and replaces Pods for you. This page lists the controllers and walks through updating a Deployment and undoing the update (a **rollback**). Controllers find their Pods through [[k8s-labels-selectors-and-annotations_en#2. Selectors|III-C-03 selectors]]; scaling them is in [[k8s-resources-and-autoscaling_en#3. Scaling options|III-C-09 Resources §3]].

## 1. Workload controllers

| Workload | Role |
|---|---|
| ReplicationController | The old way to keep a set number of Pods running |
| ReplicaSet | Keeps a set number of Pods running, with better selectors; usually managed by a Deployment |
| Deployment | Manages ReplicaSets, swaps Pods for new versions a few at a time and can roll back |
| StatefulSet | Runs Pods that each keep a fixed name and their own storage, such as database servers |
| DaemonSet | Runs one Pod on each suitable machine, often for networking, logging or monitoring |
| Job | Runs a task until it finishes, trying again if it fails ([[k8s-pod-lifecycle-and-probes_en#3. Restart policies\|III-C-06 example]]) |
| CronJob | Creates Jobs on a schedule |

A DaemonSet doesn't have to run on every machine: the usual placement rules still apply. `kube-proxy` often runs as a DaemonSet, depending on how the cluster's networking is set up.

## 2. When a Deployment creates a revision

```mermaid
flowchart LR
  D["Deployment mynginx"] -->|"revision 1"| RS1["ReplicaSet (initial image)"]
  D -->|"revision 2: spec.template changed"| RS2["ReplicaSet (updated image)"]
  RS1 -.->|"scaled down during the rollout"| P1["old Pods"]
  RS2 -->|"scaled up"| P2["new Pods"]
```

- A new **revision** (a numbered version you can go back to) is created when `spec.template` changes, for example a new image.
- Scaling, or changing only the Deployment's own annotations, doesn't create one.
- A rollback brings back an earlier Pod template. It doesn't undo changes to outside data, or to every Deployment setting.

See [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

## 3. Lab: update and roll back a Deployment

First set `INITIAL_IMAGE` and `UPDATED_IMAGE` to two different NGINX image tags or digests that you know work.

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

- The text shown in the rollout history comes from the `kubernetes.io/change-cause` annotation; a general `description` annotation doesn't show up there.
- Set that annotation yourself; the old `--record` option is obsolete.
- `kubectl set image` works on several kinds of controller, but only Deployments keep revisions you can roll back to. A ReplicaSet or ReplicationController on its own doesn't.
