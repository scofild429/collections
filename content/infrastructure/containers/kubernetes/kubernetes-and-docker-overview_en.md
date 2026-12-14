---
title: "Kubernetes and Docker Overview"
permalink: notes/kubernetes_and_docker/kubernetes_and_docker_overview_en
---

[[kubernetes-and-docker-overview_zh|中文版]] · [[infrastructure/containers/kubernetes/index|Kubernetes]] · [[infrastructure/containers/index|Kubernetes and Docker]]

Practical notes, commands and examples for building container images with Docker and running them on Kubernetes. This overview shows how the objects fit together, states the conventions every example follows, and gives a reading order. Each topic is explained in exactly one note.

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
| Dockerfile, image, registry | [[docker-images-and-dockerfiles_en\|Docker Images and Dockerfiles]] |
| Docker on the workstation | [[docker-engine-setup-and-usage_en\|Docker Engine Setup]] |
| kubectl context, namespace, Pod | [[k8s-contexts-namespaces-and-pods_en\|Contexts, Namespaces and Pods]] |
| Labels that connect everything | [[k8s-labels-selectors-and-annotations_en\|Labels, Selectors and Annotations]] |
| Deployment, ReplicaSet and other controllers | [[k8s-workloads-and-rollouts_en\|Workloads and Rollouts]] |
| Scheduler | [[k8s-scheduling-and-node-placement_en\|Scheduling and Node Placement]] |
| Service, NetworkPolicy | [[k8s-services-and-networkpolicy_en\|Services and NetworkPolicy]] |
| Ingress | [[k8s-ingress_en\|Ingress]] |
| ConfigMap, Secret | [[k8s-configmaps-secrets-and-downward-api_en\|ConfigMaps, Secrets and the Downward API]] |
| PersistentVolumeClaim | [[k8s-volumes-and-persistent-storage_en\|Volumes and Persistent Storage]] |

## 2. Conventions in these notes

- Examples use the **current namespace** unless they say otherwise ([[k8s-contexts-namespaces-and-pods_en#1. Contexts and namespaces|how to set it]]).
- Replace sample node names (`my-second-cluster-worker`), image tags, paths and domains with values for your environment.
- Image tags in examples are illustrative; pin tested versions or digests for reproducible deployments.
- The examples are study material, not a tested deployment bundle. Check version-sensitive behavior against the documentation for your cluster and your chart versions.

## 3. Reading order

**Containers**

1. [[docker-images-and-dockerfiles_en|Docker Images and Dockerfiles]]: image names, build/tag/push, `CMD` versus `ENTRYPOINT`, multi-stage builds.
2. [[docker-engine-setup-and-usage_en|Docker Engine Setup and Use]]: install, the `docker` group, cleanup, GPUs.

**Kubernetes objects**

3. [[k8s-contexts-namespaces-and-pods_en|Contexts, Namespaces and Pods]]: where commands act, and the everyday Pod commands.
4. [[k8s-labels-selectors-and-annotations_en|Labels, Selectors and Annotations]]: how objects find each other.
5. [[k8s-workloads-and-rollouts_en|Workloads and Rollouts]]: controllers, and a Deployment update and rollback.
6. [[k8s-imperative-kubectl-commands_en|Imperative kubectl and Dry Runs]]: generate manifests instead of typing them.

**Running Pods well**

7. [[k8s-scheduling-and-node-placement_en|Scheduling and Node Placement]]: `nodeName`, `nodeSelector`, affinity, taints.
8. [[k8s-resources-and-autoscaling_en|Resources and Autoscaling]]: requests, limits, Metrics Server, HPA/VPA.
9. [[k8s-init-and-sidecar-containers_en|Init Containers and Sidecars]]: more than one container per Pod.
10. [[k8s-pod-lifecycle-and-probes_en|Pod Lifecycle, Restarts and Probes]]: phases, shutdown, restart and pull policies, probes.

**Networking, configuration and storage**

11. [[k8s-services-and-networkpolicy_en|Services and NetworkPolicy]]: stable addresses and traffic rules.
12. [[k8s-ingress_en|Ingress]]: HTTP/HTTPS routing into the cluster.
13. [[k8s-configmaps-secrets-and-downward-api_en|ConfigMaps, Secrets and the Downward API]]: configuration as environment variables and files.
14. [[k8s-volumes-and-persistent-storage_en|Volumes and Persistent Storage]]: `emptyDir`, PV/PVC/StorageClass, `hostPath`.

**A complete example**

15. [[k8s-milvus-on-kind-with-helm_en|Milvus on kind with Helm]]: a multi-node local cluster, a pinned Helm chart, and connecting, pausing and removing the lab.

Helm itself, with charts, values, releases and upgrades, is covered in the [[helm-overview_en|Helm notes]], with JupyterHub as the running example.

## 4. About these notes

The notes were converted from an Org file. The conversion consolidated repeated selector, affinity and rollout sections; removed stale captured Pod names and command output; fixed malformed YAML and command flags; and replaced the obsolete Ingress controller installation with an application example that states its prerequisites. The Org export settings were dropped because they do not apply to Markdown.
