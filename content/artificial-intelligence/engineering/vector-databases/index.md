---
title: "I.H.00 Vector database labs"
cssclasses: [reading-index]
---

Running vector databases locally makes it easy to test a search on one machine. Start with a standalone Milvus service, then work through a cluster deployment with Milvus or Qdrant.

- **[[milvus-labs_en|I.H.01 Milvus Labs]]** — Start Milvus Standalone with Docker Compose, run a diagnostic probe and test an insert followed by a search. Review [[artificial-intelligence/engineering/semantic-search/index|I.G.00 semantic search]] for the retrieval model and [[infrastructure/containers/docker/index|III.B.00 Docker]] for local setup.
- **[[qdrant-distributed-labs_en|I.H.02 Qdrant Distributed Labs]]** — Build a Compose cluster, add and remove nodes, then run Qdrant as a StatefulSet on Kubernetes.
- **[[k8s-milvus-on-kind-with-helm_en|I.H.03 Milvus on a Local kind Cluster with Helm]]** — Deploy a pinned Helm chart on a multi-node kind cluster. Connect locally or from another machine, then pause or remove the lab. Use the [[infrastructure/containers/kubernetes/index|III.C.00 Kubernetes]] and [[infrastructure/containers/helm/index|III.D.00 Helm]] notes to interpret the manifests and chart.
