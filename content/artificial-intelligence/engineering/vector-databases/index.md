---
title: "Vector database labs"
---

Running vector databases locally makes it easy to test a search on one machine. Start with a standalone Milvus service, then work through a cluster deployment with Milvus or Qdrant.

1. [[milvus-labs_en|Milvus Labs]] — Milvus Standalone with Docker Compose, a diagnostic probe, and an insert-and-search smoke test.
2. [[k8s-milvus-on-kind-with-helm_en|Milvus on a Local kind Cluster with Helm]] — a multi-node kind cluster (optionally reachable from another machine), a pinned Helm chart, and connecting, pausing and removing the lab.
3. [[qdrant-distributed-labs_en|Qdrant Distributed Labs]] — a Compose cluster, adding and removing nodes, and a StatefulSet on Kubernetes.

## Related

The labs use [[infrastructure/containers/docker/index|Docker]], [[infrastructure/containers/kubernetes/index|Kubernetes]] and [[infrastructure/containers/helm/index|Helm]]. See [[artificial-intelligence/engineering/semantic-search/index|semantic search]] for the retrieval model behind them.
