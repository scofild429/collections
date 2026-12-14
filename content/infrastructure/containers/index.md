---
title: "Containers"
permalink: notes/kubernetes_and_docker/index
---

Follow an image from a local Docker build to a Kubernetes workload. Use Helm when the application needs a set of versioned manifests and repeatable upgrades.

Start with [[kubernetes-and-docker-overview_en|Kubernetes and Docker Overview]] ([[kubernetes-and-docker-overview_zh|Kubernetes 与 Docker 总览]]) for the conventions used throughout the examples.

## Topics

1. **[[infrastructure/containers/docker/index|Docker]]** — Build an image, push it to a registry and run it on one machine.
2. **[[infrastructure/containers/kubernetes/index|Kubernetes]]** — Select a cluster and namespace, roll out workloads, schedule Pods and provide networking, configuration and storage.
3. **[[infrastructure/containers/helm/index|Helm]]** — Package the deployment, inspect the rendered manifests and manage releases.

## Worked example

Bring the pieces together on one machine with [[k8s-milvus-on-kind-with-helm_en|Milvus on a local kind cluster with Helm]]. The lab includes a multi-node cluster, a pinned chart and cleanup steps.
