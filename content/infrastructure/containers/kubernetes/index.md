---
title: "Kubernetes"
---

Follow a container image into a Pod. Learn how controllers replace Pods, how the scheduler places them, and how Services, configuration and persistent storage reach them.

Start with [[kubernetes-and-docker-overview_en|Kubernetes and Docker Overview]] ([[kubernetes-and-docker-overview_zh|Kubernetes 与 Docker 总览]]).

## Kubernetes basics

Where `kubectl` acts, the Pod, and how objects find each other.

1. [[k8s-contexts-namespaces-and-pods_en|Contexts, Namespaces and Pods]] — cluster, user and namespace, and the everyday Pod commands.
2. [[k8s-labels-selectors-and-annotations_en|Labels, Selectors and Annotations]] — how Deployments, Services and nodes select objects.
3. [[k8s-imperative-kubectl-commands_en|Imperative kubectl and Dry Runs]] — generating manifests instead of writing them by hand.

## Workloads and Pods

The controllers that create Pods, and what happens inside a Pod.

1. [[k8s-workloads-and-rollouts_en|Workloads and Rollouts]] — Deployments and other controllers, with an update and a rollback.
2. [[k8s-pod-lifecycle-and-probes_en|Pod Lifecycle, Restarts and Probes]] — Pod phases, shutdown, restarts, image pulls and health probes.
3. [[k8s-init-and-sidecar-containers_en|Init Containers and Sidecars]] — more than one container in a Pod.

## Scheduling and resources

Which node a Pod lands on, and how much CPU and memory it gets.

1. [[k8s-scheduling-and-node-placement_en|Scheduling and Node Placement]] — `nodeSelector`, node affinity, taints and tolerations.
2. [[k8s-resources-and-autoscaling_en|Resources and Autoscaling]] — requests and limits, Metrics Server, and the three ways to scale.

## Networking

Reaching Pods from inside and outside the cluster.

1. [[k8s-services-and-networkpolicy_en|Services and NetworkPolicy]] — one stable address for changing Pods, the three port fields, and traffic rules.
2. [[k8s-ingress_en|Ingress]] — HTTP and HTTPS routing by host and path, with a TLS example.

## Configuration and storage

Handing settings and persistent data to containers.

1. [[k8s-configmaps-secrets-and-downward-api_en|ConfigMaps, Secrets and the Downward API]] — configuration as environment variables or files.
2. [[k8s-volumes-and-persistent-storage_en|Volumes and Persistent Storage]] — from `emptyDir` to persistent volumes bound through claims.

## Related

For a full deployment, run [[k8s-milvus-on-kind-with-helm_en|Milvus on kind]]. For cluster integration, follow [[ceph-csi-on-kubernetes_en|a volume claim into Ceph]] or [[security/access/kubernetes-certificates/index|a certificate into a Pod]].
