---
title: "Kubernetes and Docker Overview"
---

# Kubernetes and Docker Overview

中文版：[[Kubernetes_and_Docker_Overview_ZH]] · Index: [[Notes/Kubernetes_and_Docker/index|Kubernetes and Docker]]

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
| Dockerfile, image, registry | [[Docker_Images_and_Dockerfiles_EN\|Docker Images and Dockerfiles]] |
| Docker on the workstation | [[Docker_Engine_Setup_and_Usage_EN\|Docker Engine Setup]] |
| kubectl context, namespace, Pod | [[K8s_Contexts_Namespaces_and_Pods_EN\|Contexts, Namespaces and Pods]] |
| Labels that connect everything | [[K8s_Labels_Selectors_and_Annotations_EN\|Labels, Selectors and Annotations]] |
| Deployment, ReplicaSet and other controllers | [[K8s_Workloads_and_Rollouts_EN\|Workloads and Rollouts]] |
| Scheduler | [[K8s_Scheduling_and_Node_Placement_EN\|Scheduling and Node Placement]] |
| Service, NetworkPolicy | [[K8s_Services_and_NetworkPolicy_EN\|Services and NetworkPolicy]] |
| Ingress | [[K8s_Ingress_EN\|Ingress]] |
| ConfigMap, Secret | [[K8s_ConfigMaps_Secrets_and_Downward_API_EN\|ConfigMaps, Secrets and the Downward API]] |
| PersistentVolumeClaim | [[K8s_Volumes_and_Persistent_Storage_EN\|Volumes and Persistent Storage]] |

## 2. Conventions in these notes

- Examples use the **current namespace** unless they say otherwise ([[K8s_Contexts_Namespaces_and_Pods_EN#1. Contexts and namespaces|how to set it]]).
- Replace sample node names (`my-second-cluster-worker`), image tags, paths and domains with values for your environment.
- Image tags in examples are illustrative; pin tested versions or digests for reproducible deployments.
- The examples are study material, not a tested deployment bundle. Check version-sensitive behavior against the documentation for your cluster and your chart versions.

## 3. Reading order

**Containers**

1. [[Docker_Images_and_Dockerfiles_EN|Docker Images and Dockerfiles]]: image names, build/tag/push, `CMD` versus `ENTRYPOINT`, multi-stage builds.
2. [[Docker_Engine_Setup_and_Usage_EN|Docker Engine Setup and Use]]: install, the `docker` group, cleanup, GPUs.

**Kubernetes objects**

3. [[K8s_Contexts_Namespaces_and_Pods_EN|Contexts, Namespaces and Pods]]: where commands act, and the everyday Pod commands.
4. [[K8s_Labels_Selectors_and_Annotations_EN|Labels, Selectors and Annotations]]: how objects find each other.
5. [[K8s_Workloads_and_Rollouts_EN|Workloads and Rollouts]]: controllers, and a Deployment update and rollback.
6. [[K8s_Imperative_kubectl_Commands_EN|Imperative kubectl and Dry Runs]]: generate manifests instead of typing them.

**Running Pods well**

7. [[K8s_Scheduling_and_Node_Placement_EN|Scheduling and Node Placement]]: `nodeName`, `nodeSelector`, affinity, taints.
8. [[K8s_Resources_and_Autoscaling_EN|Resources and Autoscaling]]: requests, limits, Metrics Server, HPA/VPA.
9. [[K8s_Init_and_Sidecar_Containers_EN|Init Containers and Sidecars]]: more than one container per Pod.
10. [[K8s_Pod_Lifecycle_and_Probes_EN|Pod Lifecycle, Restarts and Probes]]: phases, shutdown, restart and pull policies, probes.

**Networking, configuration and storage**

11. [[K8s_Services_and_NetworkPolicy_EN|Services and NetworkPolicy]]: stable addresses and traffic rules.
12. [[K8s_Ingress_EN|Ingress]]: HTTP/HTTPS routing into the cluster.
13. [[K8s_ConfigMaps_Secrets_and_Downward_API_EN|ConfigMaps, Secrets and the Downward API]]: configuration as environment variables and files.
14. [[K8s_Volumes_and_Persistent_Storage_EN|Volumes and Persistent Storage]]: `emptyDir`, PV/PVC/StorageClass, `hostPath`.

**A complete example**

15. [[K8s_Milvus_on_kind_with_Helm_EN|Milvus on kind with Helm]]: a multi-node local cluster, a pinned Helm chart, and connecting, pausing and removing the lab.

Helm itself, with charts, values, releases and upgrades, is covered in the [[Helm_Overview_EN|Helm notes]], with JupyterHub as the running example.

## 4. About these notes

The notes were converted from an Org file. The conversion consolidated repeated selector, affinity and rollout sections; removed stale captured Pod names and command output; fixed malformed YAML and command flags; and replaced the obsolete Ingress controller installation with an application example that states its prerequisites. The Org export settings were dropped because they do not apply to Markdown.
