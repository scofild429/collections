---
title: "III-C-01 Containers Overview"
permalink: notes/kubernetes_and_docker/kubernetes_and_docker_overview_en
---

[[kubernetes-and-docker-overview_zh|III-C-01 中文版]] · [[infrastructure/kubernetes/index|III-C Kubernetes]] · [[infrastructure/index|III Infrastructure]]

**Docker** packs a program and everything it needs into a **container image**, so it runs the same anywhere. **Kubernetes** runs many such containers across a group of machines (a **cluster**). It restarts them when they crash, spreads them out and connects them to each other and to the outside world. These notes give practical commands and examples for both. This overview shows how the pieces fit together, explains the conventions every example follows and suggests a reading order. Each topic is explained in exactly one note.

## 1. How the pieces fit

```mermaid
flowchart LR
  DF["Dockerfile"] -->|"docker build"| IMG["Image"]
  IMG -->|"docker push"| REG["Registry"]
  REG -->|"pulled by the kubelet"| POD
  DEP["Deployment"] --> RS["ReplicaSet"] --> POD["Pods"]
  SCH["Scheduler"] -->|"places on a node"| POD
  SVC["Service"] -->|"selects by label"| POD
  ING["Ingress"] --> SVC
  CM["ConfigMap / Secret"] -->|"env or volume"| POD
  PVC["PersistentVolumeClaim"] -->|"volume"| POD
```

| Piece | Note |
|---|---|
| Dockerfile, image, registry | [[docker-images-and-dockerfiles_en\|III-B-01 Docker Images and Dockerfiles]] |
| Docker on the workstation | [[docker-engine-setup-and-usage_en\|III-B-02 Docker Engine Setup]] |
| kubectl context, namespace, Pod | [[k8s-contexts-namespaces-and-pods_en\|III-C-02 Contexts, Namespaces and Pods]] |
| Labels that connect everything | [[k8s-labels-selectors-and-annotations_en\|III-C-03 Labels, Selectors and Annotations]] |
| Deployment, ReplicaSet and other controllers | [[k8s-workloads-and-rollouts_en\|III-C-05 Workloads and Rollouts]] |
| Scheduler | [[k8s-scheduling-and-node-placement_en\|III-C-08 Scheduling and Node Placement]] |
| Service, NetworkPolicy | [[k8s-services-and-networkpolicy_en\|III-C-10 Services and NetworkPolicy]] |
| Ingress | [[k8s-ingress_en\|III-C-11 Ingress]] |
| ConfigMap, Secret | [[k8s-configmaps-secrets-and-downward-api_en\|III-C-12 ConfigMaps, Secrets and the Downward API]] |
| PersistentVolumeClaim | [[k8s-volumes-and-persistent-storage_en\|III-C-13 Volumes and Persistent Storage]] |

## 2. Conventions in these notes

- Examples act in your **current namespace** unless they say otherwise ([[k8s-contexts-namespaces-and-pods_en#1. Contexts and namespaces|III-C-02 how to set it]]).
- Replace sample machine names (`my-second-cluster-worker`), image tags, paths and domains with your own.
- Image tags in the examples are just examples. For results you can repeat, fix exact versions or digests that you've tested.
- The examples are for learning, not a tested package to deploy. Anything that changes between versions, check against the documentation for your cluster and chart versions.

## 3. Reading order

**Containers**

1. [[docker-images-and-dockerfiles_en|III-B-01 Docker Images and Dockerfiles]]: image names, building, naming and uploading, `CMD` versus `ENTRYPOINT`, building in stages.
2. [[docker-engine-setup-and-usage_en|III-B-02 Docker Engine Setup and Use]]: installing, the `docker` group, freeing disk space, GPUs.

**Kubernetes objects**

3. [[k8s-contexts-namespaces-and-pods_en|III-C-02 Contexts, Namespaces and Pods]]: where commands act, and the everyday Pod commands.
4. [[k8s-labels-selectors-and-annotations_en|III-C-03 Labels, Selectors and Annotations]]: how objects find each other.
5. [[k8s-workloads-and-rollouts_en|III-C-05 Workloads and Rollouts]]: controllers, and a Deployment update and rollback.
6. [[k8s-imperative-kubectl-commands_en|III-C-04 Imperative kubectl and Dry Runs]]: let `kubectl` write the YAML files for you.

**Running Pods well**

7. [[k8s-scheduling-and-node-placement_en|III-C-08 Scheduling and Node Placement]]: `nodeName`, `nodeSelector`, affinity, taints.
8. [[k8s-resources-and-autoscaling_en|III-C-09 Resources and Autoscaling]]: CPU and memory requests and limits, Metrics Server, automatic scaling (HPA/VPA).
9. [[k8s-init-and-sidecar-containers_en|III-C-07 Init Containers and Sidecars]]: more than one container per Pod.
10. [[k8s-pod-lifecycle-and-probes_en|III-C-06 Pod Lifecycle, Restarts and Probes]]: Pod states, shutting down, when containers restart and images are downloaded, health checks.

**Networking, configuration and storage**

11. [[k8s-services-and-networkpolicy_en|III-C-10 Services and NetworkPolicy]]: stable addresses and traffic rules.
12. [[k8s-ingress_en|III-C-11 Ingress]]: sending web traffic from outside to the right app.
13. [[k8s-configmaps-secrets-and-downward-api_en|III-C-12 ConfigMaps, Secrets and the Downward API]]: handing settings to containers as environment variables and files.
14. [[k8s-volumes-and-persistent-storage_en|III-C-13 Volumes and Persistent Storage]]: `emptyDir`, PV/PVC/StorageClass, `hostPath`: where data is kept.

**A complete example**

15. [[k8s-milvus-on-kind-with-helm_en|I-E-03 Milvus on kind with Helm]]: a cluster with several nodes on one computer, a Helm chart fixed to one version, and connecting, pausing and removing it all.

Helm itself (charts, values, releases and upgrades) is covered in the [[helm-overview_en|III-D-01 Helm notes]], using JupyterHub as the example throughout.

## 4. About these notes

These notes started as one Org file. When converting them, I merged the repeated sections on selectors, affinity and rollouts. I removed out-of-date Pod names and command output, fixed broken YAML and command options, and replaced the outdated Ingress controller install with an app example that lists what it needs first. The Org export settings were dropped because Markdown doesn't use them.
