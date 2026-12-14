---
title: "III.C.09 Kubernetes Resources and Autoscaling"
permalink: notes/kubernetes_and_docker/k8s_resources_and_autoscaling_en
---

[[k8s-resources-and-autoscaling_zh|III.C.09 中文版]] · [[infrastructure/containers/kubernetes/index|III.C.00 Kubernetes]] · [[kubernetes-and-docker-overview_en|III.C.01 Kubernetes and Docker Overview]]

How CPU and memory requests and limits work, how to see current usage with Metrics Server, and the three ways to scale (more Pods, bigger Pods, more nodes). Where a Pod lands given its requests is in [[k8s-scheduling-and-node-placement_en|III.C.08 Scheduling and Node Placement]].

## 1. Requests and limits

Resources are commonly configured per container. Pod-level CPU and memory resource settings are also available on supported Kubernetes versions and feature configurations; container-level settings are not the only option. See [Pod-level resources](https://kubernetes.io/docs/tasks/configure-pod-container/assign-pod-level-resources/).

Container fragment:

```yaml
resources:
  requests:
    cpu: 100m
    memory: 128Mi
  limits:
    cpu: 500m
    memory: 256Mi
```

| Setting | Effect |
|---|---|
| Request | Informs scheduling. A container can use more than its request when capacity and limits permit. |
| CPU limit | Enforced through **throttling**. |
| Memory limit | Enforced reactively through OOM handling and can lead to `OOMKilled`. Free memory elsewhere on the node does not make exceeding a container's limit safe. |

Node-pressure eviction is a separate mechanism. See [resource management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/).

## 2. Metrics Server and kubectl top

Metrics Server supplies resource metrics for `kubectl top` and resource-based autoscaling. It is not a full monitoring or historical metrics system. Check its compatibility matrix and kubelet connectivity/TLS requirements before installation. See the [Metrics Server project](https://github.com/kubernetes-sigs/metrics-server).

```bash
# Convenience installation; pin a compatible release for repeatability.
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
kubectl top nodes
kubectl top pods
kubectl top pods --containers
```

## 3. Scaling options

| Type | Manual change | Automation |
|---|---|---|
| Horizontal workload scaling | Change `spec.replicas` | Horizontal Pod Autoscaler (HPA) |
| Vertical workload scaling | Change resource requests/limits | Vertical Pod Autoscaler (VPA), installed separately |
| Node scaling | Add/remove nodes or change node capacity | Node autoscaling infrastructure |

- HPA uses resource, custom, or external metrics. CPU utilization targets are relative to CPU **requests**, so relevant requests must be defined.
- VPA recommends or adjusts resource requests according to its configuration. Pod replacement versus in-place resizing depends on cluster support and update mode.

See [workload autoscaling](https://kubernetes.io/docs/concepts/workloads/autoscaling/).

```bash
kubectl scale deployment mynginx --replicas=3
```

- Changing `replicas` is horizontal scaling, not vertical scaling.
- Resizing a node may require replacement or restart, but can be used in production with appropriate capacity and disruption planning.
- A multi-node local cluster still shares the physical host's resources.
