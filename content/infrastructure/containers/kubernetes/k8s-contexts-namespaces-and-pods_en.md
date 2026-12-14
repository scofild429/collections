---
title: "III.C.02 Kubernetes Contexts, Namespaces and Pods"
permalink: notes/kubernetes_and_docker/k8s_contexts_namespaces_and_pods_en
---

[[k8s-contexts-namespaces-and-pods_zh|III.C.02 中文版]] · [[infrastructure/containers/kubernetes/index|III.C.00 Kubernetes]] · [[kubernetes-and-docker-overview_en|III.C.01 Kubernetes and Docker Overview]]

Where a `kubectl` command acts (cluster, user, namespace) and the everyday commands for the smallest deployable unit, the Pod. Why a Pod is stuck or restarting is explained in [[k8s-pod-lifecycle-and-probes_en#1. Pod phases and debugging|III.C.06 Pod Lifecycle §1]].

## 1. Contexts and namespaces

```mermaid
flowchart LR
  KC["kubeconfig"] --> CTX["Context"]
  CTX --> CL["Cluster reference"]
  CTX --> US["User reference (credentials)"]
  CTX --> NS["Default namespace"]
```

A kubeconfig context groups a cluster reference, a user reference, and a default namespace. Changing its namespace does not change its cluster or credentials. Namespaces must exist before you create namespaced resources in them.

```bash
kubectl config current-context
kubectl create namespace app1-ns
kubectl config set-context --current --namespace=app1-ns
kubectl get pods -n app1-ns
kubectl get pods --all-namespaces
```

## 2. Pod commands

A Pod is the smallest deployable unit. Its containers share networking and can share mounted volumes. In the commands below, `POD` and `CONTAINER` stand for a Pod name and a container name.

| Task | Command |
|---|---|
| Create from a manifest | `kubectl apply -f pod.yaml` |
| List | `kubectl get pods`, `kubectl get pods -o wide` |
| Details and events | `kubectl describe pod POD` |
| Logs | `kubectl logs POD` (add `-c CONTAINER` for one container, `-f` to follow, `--previous` for the last crashed instance) |
| Shell inside | `kubectl exec -it POD -- /bin/sh` (add `-c CONTAINER`) |
| Delete | `kubectl delete pod POD` |

```bash
kubectl apply -f pod.yaml
kubectl get pods
kubectl get pods -o wide
kubectl describe pod POD
kubectl logs POD
kubectl logs POD -c CONTAINER
kubectl logs -f POD
kubectl logs POD -c CONTAINER --previous
kubectl exec -it POD -- /bin/sh
kubectl exec -it POD -c CONTAINER -- /bin/sh
kubectl delete pod POD
```

- The requested shell must exist in the image. Minimal images may have no shell.
- A workload controller may replace a deleted Pod ([[k8s-workloads-and-rollouts_en|III.C.05 Workloads and Rollouts]]).
