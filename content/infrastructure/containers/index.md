---
title: "III.B–D.– Containers"
permalink: notes/kubernetes_and_docker/index
cssclasses: [reading-index]
---

Follow an image from a local Docker build to a Kubernetes workload. Use Helm when the application needs a set of versioned manifests and repeatable upgrades.

- **[[infrastructure/containers/docker/index|III.B.00 Docker]]** — Start with the conventions in [[kubernetes-and-docker-overview_en|III.C.01 Kubernetes and Docker Overview]] ([[kubernetes-and-docker-overview_zh|III.C.01 Kubernetes 与 Docker 总览]]). Build an image, push it to a registry and run it on one machine.
- **[[infrastructure/containers/kubernetes/index|III.C.00 Kubernetes]]** — Select a cluster and namespace, roll out workloads, schedule Pods and provide networking, configuration and storage.
- **[[infrastructure/containers/helm/index|III.D.00 Helm]]** — Package the deployment, inspect the rendered manifests and manage releases. Try [[k8s-milvus-on-kind-with-helm_en|I.H.03 Milvus on a local kind cluster with Helm]] for a multi-node deployment on one machine, with a pinned chart and cleanup steps.
