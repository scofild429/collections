---
title: "Kubernetes and Docker"
---

# Kubernetes and Docker

Practical notes for building container images with Docker and running them on Kubernetes. Start with [[Kubernetes_and_Docker_Overview_EN|Kubernetes and Docker Overview]], which shows how the objects fit together, states the conventions every example follows, and gives a reading order. Every note below links to its Chinese version at the top.

中文：从 [[Kubernetes_and_Docker_Overview_ZH|Kubernetes 与 Docker 总览]] 开始；每篇笔记顶部都有中文版链接。

## Docker

Building images and running containers on one machine.

1. [[Docker_Images_and_Dockerfiles_EN|Docker Images and Dockerfiles]]: image names, build/tag/push, the main Dockerfile instructions, and multi-stage builds.
2. [[Docker_Engine_Setup_and_Usage_EN|Docker Engine Setup and Use]]: installing Docker on Ubuntu, everyday commands, cleaning up, and GPUs in containers.

## Kubernetes basics

Where `kubectl` acts, the Pod, and how objects find each other.

1. [[K8s_Contexts_Namespaces_and_Pods_EN|Contexts, Namespaces and Pods]]: cluster, user and namespace, and the everyday Pod commands.
2. [[K8s_Labels_Selectors_and_Annotations_EN|Labels, Selectors and Annotations]]: how Deployments, Services and nodes select objects.
3. [[K8s_Imperative_kubectl_Commands_EN|Imperative kubectl and Dry Runs]]: generating manifests instead of writing them by hand.

## Workloads and Pods

The controllers that create Pods, and what happens inside a Pod.

1. [[K8s_Workloads_and_Rollouts_EN|Workloads and Rollouts]]: Deployments and other controllers, with an update and a rollback.
2. [[K8s_Pod_Lifecycle_and_Probes_EN|Pod Lifecycle, Restarts and Probes]]: Pod phases, shutdown, restarts, image pulls and health probes.
3. [[K8s_Init_and_Sidecar_Containers_EN|Init Containers and Sidecars]]: more than one container in a Pod.

## Scheduling and resources

Which node a Pod lands on, and how much CPU and memory it gets.

1. [[K8s_Scheduling_and_Node_Placement_EN|Scheduling and Node Placement]]: `nodeSelector`, node affinity, taints and tolerations.
2. [[K8s_Resources_and_Autoscaling_EN|Resources and Autoscaling]]: requests and limits, Metrics Server, and the three ways to scale.

## Networking

Reaching Pods from inside and outside the cluster.

1. [[K8s_Services_and_NetworkPolicy_EN|Services and NetworkPolicy]]: one stable address for changing Pods, the three port fields, and traffic rules.
2. [[K8s_Ingress_EN|Ingress]]: HTTP and HTTPS routing by host and path, with a TLS example.

## Configuration and storage

Handing settings and persistent data to containers.

1. [[K8s_ConfigMaps_Secrets_and_Downward_API_EN|ConfigMaps, Secrets and the Downward API]]: configuration as environment variables or files.
2. [[K8s_Volumes_and_Persistent_Storage_EN|Volumes and Persistent Storage]]: from `emptyDir` to persistent volumes bound through claims.

## Worked example

Everything above, put together on one machine.

1. [[K8s_Milvus_on_kind_with_Helm_EN|Milvus on a Local kind Cluster with Helm]]: a multi-node kind cluster (optionally reachable from another machine), a pinned Helm chart, and connecting, pausing and removing the lab.
