---
title: "III-C-02 Contexts and Pods"
permalink: notes/kubernetes_and_docker/k8s_contexts_namespaces_and_pods_en
---

[[k8s-contexts-namespaces-and-pods_zh|III-C-02 中文版]] · [[infrastructure/kubernetes/index|III-C Kubernetes]] · [[kubernetes-and-docker-overview_en|III-C-01 Kubernetes and Docker Overview]]

`kubectl` is the command you use to control Kubernetes. This page explains how it knows *where* to act (which cluster, as which user, in which namespace) and lists the everyday commands for **Pods**, the smallest thing Kubernetes runs. Why a Pod is stuck or restarting is explained in [[k8s-pod-lifecycle-and-probes_en#1. Pod phases and debugging|III-C-06 Pod Lifecycle §1]].

## 1. Contexts and namespaces

```mermaid
flowchart LR
  KC["kubeconfig"] --> CTX["Context"]
  CTX --> CL["Cluster reference"]
  CTX --> US["User reference (credentials)"]
  CTX --> NS["Default namespace"]
```

A **context** in your kubeconfig file bundles three things: which cluster, which user and which namespace to use by default. A **namespace** is like a folder inside the cluster that keeps one team's or app's objects apart from another's. Changing a context's namespace doesn't change its cluster or login. A namespace has to exist before you can create things in it.

```bash
kubectl config current-context
kubectl create namespace app1-ns
kubectl config set-context --current --namespace=app1-ns
kubectl get pods -n app1-ns
kubectl get pods --all-namespaces
```

## 2. Pod commands

A Pod is the smallest unit Kubernetes runs: one or more containers that always run together on the same machine. They share one network address and can share folders (volumes). In the commands below, replace `POD` and `CONTAINER` with a Pod name and a container name.

| Task | Command |
|---|---|
| Create from a manifest | `kubectl apply -f pod.yaml` |
| List | `kubectl get pods` |
| List with node and IP address | `kubectl get pods -o wide` |
| Details and events | `kubectl describe pod POD` |
| Logs | `kubectl logs POD` |
| Logs of one container | `kubectl logs POD -c CONTAINER` |
| Follow the logs live | `kubectl logs -f POD` |
| Logs of the last crashed instance | `kubectl logs POD -c CONTAINER --previous` |
| Shell inside | `kubectl exec -it POD -- /bin/sh` |
| Shell inside one container | `kubectl exec -it POD -c CONTAINER -- /bin/sh` |
| Delete | `kubectl delete pod POD` |

- The shell you ask for has to exist in the image. Very small images may not have one at all.
- If a controller manages the Pod (a Deployment, for example), it may simply start a new one after you delete it ([[k8s-workloads-and-rollouts_en|III-C-05 Workloads and Rollouts]]).
