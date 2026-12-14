---
title: "I-E Vector databases"
cssclasses: [reading-index]
---

Running vector databases locally makes it easy to test a search on one machine. Start with a standalone Milvus service, then work through a cluster deployment with Milvus or Qdrant.

- **[[milvus-labs_en|I-E-01 Milvus Labs]]** — Start Milvus Standalone with Docker Compose, run a diagnostic probe and test an insert followed by a search. Review [[artificial-intelligence/semantic-search/index|I-D semantic search]] for the retrieval model and [[infrastructure/docker/index|III-B Docker]] for local setup.
- **[[qdrant-distributed-labs_en|I-E-02 Qdrant Cluster Labs]]** — Build a Compose cluster, add and remove nodes, then run Qdrant as a StatefulSet on Kubernetes.
- **[[k8s-milvus-on-kind-with-helm_en|I-E-03 Milvus on kind]]** — Deploy a pinned Helm chart on a multi-node kind cluster. Connect locally or from another machine, then pause or remove the lab. Use the [[infrastructure/kubernetes/index|III-C Kubernetes]] and [[infrastructure/helm/index|III-D Helm]] notes to interpret the manifests and chart.
