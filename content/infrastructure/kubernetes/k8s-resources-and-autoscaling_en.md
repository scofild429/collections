---
title: "III-C-09 Resources, Scaling"
permalink: notes/kubernetes_and_docker/k8s_resources_and_autoscaling_en
---

[[k8s-resources-and-autoscaling_zh|III-C-09 中文版]] · [[infrastructure/kubernetes/index|III-C Kubernetes]] · [[kubernetes-and-docker-overview_en|III-C-01 Kubernetes and Docker Overview]]

Every container uses CPU and memory, and machines only have so much. This page explains **requests** (what a container is guaranteed) and **limits** (the most it may use), how to see current usage with Metrics Server and the three ways to grow when demand rises: more Pods, bigger Pods or more machines. Where a Pod lands given its requests is in [[k8s-scheduling-and-node-placement_en|III-C-08 Scheduling and Node Placement]].

## 1. Requests and limits

Requests and limits are usually set for each container. Newer Kubernetes versions, with the right features switched on, also let you set CPU and memory for the Pod as a whole. See [Pod-level resources](https://kubernetes.io/docs/tasks/configure-pod-container/assign-pod-level-resources/).

Part of a container definition:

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
| Request | Used to decide which machine has room for the Pod. A container may use more than its request if the machine has spare capacity and the limit allows. |
| CPU limit | Enforced by slowing the container down (**throttling**). |
| Memory limit | Enforced after the fact: a container that goes over is killed for being out of memory, shown as `OOMKilled`. Free memory elsewhere on the machine doesn't save it. |

Separately, when a whole machine runs short, Kubernetes may move Pods off it (node-pressure **eviction**). See [resource management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/).

## 2. Metrics Server and kubectl top

Metrics Server collects current CPU and memory use, which `kubectl top` and automatic scaling rely on. It only knows the present, so it isn't a full monitoring system with history. Before installing, check which Kubernetes versions it supports and what it needs to reach the kubelets (including their certificates). See the [Metrics Server project](https://github.com/kubernetes-sigs/metrics-server).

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
| Horizontal (more Pods) | Change `spec.replicas` | Horizontal Pod Autoscaler (HPA) |
| Vertical (bigger Pods) | Change requests and limits | Vertical Pod Autoscaler (VPA), installed separately |
| More or bigger machines | Add or remove nodes, or change their size | Node autoscaling tools |

- HPA can follow CPU and memory, or other figures you supply. A CPU target is a percentage of the CPU **request**, so the request has to be set.
- VPA suggests or changes requests, depending on how it's set up. Whether it replaces Pods or resizes them in place depends on what the cluster supports and the mode you choose.

See [workload autoscaling](https://kubernetes.io/docs/concepts/workloads/autoscaling/).

```bash
kubectl scale deployment mynginx --replicas=3
```

- Changing `replicas` is horizontal scaling (more copies), not vertical (bigger copies).
- Resizing a machine may mean replacing or restarting it. That's fine in real use if you plan for the spare capacity and the interruption.
- A local cluster with several "nodes" still shares one physical computer's CPU and memory.
