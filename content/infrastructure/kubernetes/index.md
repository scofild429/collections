---
title: "III-C Kubernetes"
permalink: notes/kubernetes_and_docker/index
cssclasses: [reading-index]
---

Follow a container image into a Pod. Learn how controllers replace Pods, how the scheduler places them, and how Services, configuration and persistent storage reach them.

- **[[kubernetes-and-docker-overview_en|III-C-01 Containers Overview]]** — Follow the path from an image to a running Pod and review the conventions for the examples. [[kubernetes-and-docker-overview_zh|III-C-01 Kubernetes 与 Docker 总览]]
- **[[k8s-contexts-namespaces-and-pods_en|III-C-02 Contexts and Pods]]** — Check which cluster, user and namespace `kubectl` uses before running everyday Pod commands.
- **[[k8s-labels-selectors-and-annotations_en|III-C-03 Labels, Selectors]]** — Trace how Deployments, Services and nodes select objects by label.
- **[[k8s-imperative-kubectl-commands_en|III-C-04 Imperative kubectl]]** — Generate a manifest with a dry run and inspect it before applying it.
- **[[k8s-workloads-and-rollouts_en|III-C-05 Workloads, Rollouts]]** — Compare Deployments with other controllers. Roll out an update and then roll it back.
- **[[k8s-pod-lifecycle-and-probes_en|III-C-06 Pod Lifecycle]]** — Trace image pulls, Pod phases, health probes, restarts and shutdown.
- **[[k8s-init-and-sidecar-containers_en|III-C-07 Init and Sidecars]]** — Compare how init containers and sidecars work alongside the application in one Pod.
- **[[k8s-scheduling-and-node-placement_en|III-C-08 Pod Scheduling]]** — Determine where a Pod can run using `nodeSelector`, node affinity, taints and tolerations. Keep a single-architecture image on matching nodes with the `kubernetes.io/arch` label.
- **[[k8s-resources-and-autoscaling_en|III-C-09 Resources, Scaling]]** — Set requests and limits, check Metrics Server and compare the three ways to scale.
- **[[k8s-services-and-networkpolicy_en|III-C-10 Service Networking]]** — Give changing Pods one stable address, match the three port fields and check traffic rules.
- **[[k8s-ingress_en|III-C-11 Ingress]]** — Route HTTP and HTTPS by host and path, then work through the TLS example.
- **[[k8s-configmaps-secrets-and-downward-api_en|III-C-12 ConfigMaps, Secrets]]** — Provide configuration as environment variables or files. See how to supply [[security/kubernetes-certificates/index|VI-F a certificate to a Pod]].
- **[[k8s-volumes-and-persistent-storage_en|III-C-13 Volumes and Storage]]** — Compare `emptyDir` with persistent volumes bound through claims. Follow [[ceph-csi-on-kubernetes_en|III-E-14 a volume claim into Ceph]], then run [[k8s-milvus-on-kind-with-helm_en|I-E-03 Milvus on kind]] for a complete deployment.
