---
title: "Kubernetes Contexts, Namespaces and Pods"
---

# Kubernetes Contexts, Namespaces and Pods

中文版：[[K8s_Contexts_Namespaces_and_Pods_ZH]] · Overview: [[Kubernetes_and_Docker_Overview_EN|Kubernetes and Docker Overview]]

Where a `kubectl` command acts (cluster, user, namespace) and the everyday commands for the smallest deployable unit, the Pod. Why a Pod is stuck or restarting is explained in [[K8s_Pod_Lifecycle_and_Probes_EN#1. Pod phases and debugging|Pod Lifecycle §1]].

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

A Pod is the smallest deployable unit. Its containers share networking and can share mounted volumes.

| Task | Command |
|---|---|
| Create from a manifest | `kubectl apply -f pod.yaml` |
| List | `kubectl get pods`, `kubectl get pods -o wide` |
| Details and events | `kubectl describe pod <pod-name>` |
| Logs | `kubectl logs <pod-name>` (add `-c <container-name>` for one container, `-f` to follow, `--previous` for the last crashed instance) |
| Shell inside | `kubectl exec -it <pod-name> -- /bin/sh` (add `-c <container-name>`) |
| Delete | `kubectl delete pod <pod-name>` |

```bash
kubectl apply -f pod.yaml
kubectl get pods
kubectl get pods -o wide
kubectl describe pod <pod-name>
kubectl logs <pod-name>
kubectl logs <pod-name> -c <container-name>
kubectl logs -f <pod-name>
kubectl logs <pod-name> -c <container-name> --previous
kubectl exec -it <pod-name> -- /bin/sh
kubectl exec -it <pod-name> -c <container-name> -- /bin/sh
kubectl delete pod <pod-name>
```

- The requested shell must exist in the image. Minimal images may have no shell.
- A workload controller may replace a deleted Pod ([[K8s_Workloads_and_Rollouts_EN|Workloads and Rollouts]]).
