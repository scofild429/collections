---
title: "III Infrastructure"
permalink: infra/index
cssclasses: [reading-index]
---

Build and run services across machines. The notes connect repeatable host configuration, container deployment and the storage used by workloads.

- **[[infrastructure/ansible/index|III-A Ansible]]** — Configure many hosts from a control node. Set up the control node with [[ubuntu-pipx-python-applications_en#3. Install Ansible with pipx|VII-D-02 pipx]] and prepare [[ssh-key-mesh-for-ansible-and-hpc_en|VI-D-03 SSH access to the hosts]]. Choose an inventory, write a playbook, inspect the results and reuse roles and collections.
- **[[infrastructure/docker/index|III-B Docker]]** — Build an image, push it to a registry and run it on one machine. The conventions for the container examples are in the [[kubernetes-and-docker-overview_en|III-C-01 Kubernetes and Docker Overview]] ([[kubernetes-and-docker-overview_zh|III-C-01 Kubernetes 与 Docker 总览]]).
- **[[infrastructure/kubernetes/index|III-C Kubernetes]]** — Select a cluster and namespace, roll out workloads, schedule Pods and provide networking, configuration and storage.
- **[[infrastructure/helm/index|III-D Helm]]** — Package the deployment, inspect the rendered manifests and manage releases. Try [[k8s-milvus-on-kind-with-helm_en|I-E-03 Milvus on a local kind cluster with Helm]] for a multi-node deployment on one machine, with a pinned chart and cleanup steps.
- **[[infrastructure/ceph/index|III-E Ceph]]** — Compare block, file and object storage in one managed cluster. Then look up placement, recovery, permissions and cluster operations.
- **[[infrastructure/ipfs/index|III-F IPFS]]** — Start Kubo, add data to a node and retrieve it from peers by content identifier or IPNS name.
