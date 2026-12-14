---
title: "III.C.01 Kubernetes 与 Docker 总览"
unlisted: true
permalink: notes/kubernetes_and_docker/kubernetes_and_docker_overview_zh
---

[[kubernetes-and-docker-overview_en|III.C.01 English]] · [[infrastructure/containers/kubernetes/index|III.C.00 Kubernetes]] · [[infrastructure/containers/index|III.B–D.– Kubernetes 与 Docker]]

本组笔记收集用 Docker 构建容器镜像、在 Kubernetes 上运行它们的实用说明、命令和示例。本篇展示各对象如何组合在一起，说明所有示例遵循的约定，并给出阅读顺序。每个主题只在一篇笔记中讲解。

## 1. 各部分如何组合

```mermaid
flowchart LR
  DF["Dockerfile"] -->|"docker build"| IMG["镜像"]
  IMG -->|"docker push"| REG["镜像仓库"]
  REG -->|"由 kubelet 拉取"| POD
  DEP["Deployment"] --> RS["ReplicaSet"] --> POD["Pod"]
  SCH["调度器"] -->|"放到某个节点上"| POD
  SVC["Service"] -->|"按标签选择"| POD
  ING["Ingress"] --> SVC
  CM["ConfigMap / Secret"] -->|"环境变量或卷"| POD
  PVC["PersistentVolumeClaim"] -->|"卷"| POD
```

| 部分 | 笔记 |
|---|---|
| Dockerfile、镜像、镜像仓库 | [[docker-images-and-dockerfiles_zh\|III.B.01 Docker 镜像与 Dockerfile]] |
| 工作站上的 Docker | [[docker-engine-setup-and-usage_zh\|III.B.02 Docker Engine 安装与使用]] |
| kubectl 上下文、命名空间、Pod | [[k8s-contexts-namespaces-and-pods_zh\|III.C.02 上下文、命名空间与 Pod]] |
| 把一切连接起来的标签 | [[k8s-labels-selectors-and-annotations_zh\|III.C.03 标签、选择器与注解]] |
| Deployment、ReplicaSet 等控制器 | [[k8s-workloads-and-rollouts_zh\|III.C.05 工作负载与滚动发布]] |
| 调度器 | [[k8s-scheduling-and-node-placement_zh\|III.C.08 调度与节点放置]] |
| Service、NetworkPolicy | [[k8s-services-and-networkpolicy_zh\|III.C.10 Service 与 NetworkPolicy]] |
| Ingress | [[k8s-ingress_zh\|III.C.11 Ingress]] |
| ConfigMap、Secret | [[k8s-configmaps-secrets-and-downward-api_zh\|III.C.12 ConfigMap、Secret 与 Downward API]] |
| PersistentVolumeClaim | [[k8s-volumes-and-persistent-storage_zh\|III.C.13 卷与持久存储]] |

## 2. 本组笔记的约定

- 除非另有说明，示例都作用于**当前命名空间**（[[k8s-contexts-namespaces-and-pods_zh#1. 上下文与命名空间|III.C.02 设置方法]]）。
- 把示例中的节点名（`my-second-cluster-worker`）、镜像标签、路径和域名换成你环境中的值。
- 示例中的镜像标签只是示意；要可复现的部署，请固定经过测试的版本或摘要（digest）。
- 这些示例是学习材料，不是经过测试的部署包。与版本相关的行为，请对照你的集群和所选 chart 版本的文档核实。

## 3. 阅读顺序

**容器**

1. [[docker-images-and-dockerfiles_zh|III.B.01 Docker 镜像与 Dockerfile]]：镜像名、构建/打标签/推送、`CMD` 与 `ENTRYPOINT`、多阶段构建。
2. [[docker-engine-setup-and-usage_zh|III.B.02 Docker Engine 安装与使用]]：安装、`docker` 组、清理、GPU。

**Kubernetes 对象**

3. [[k8s-contexts-namespaces-and-pods_zh|III.C.02 上下文、命名空间与 Pod]]：命令作用在哪里，以及日常的 Pod 命令。
4. [[k8s-labels-selectors-and-annotations_zh|III.C.03 标签、选择器与注解]]：对象之间如何找到彼此。
5. [[k8s-workloads-and-rollouts_zh|III.C.05 工作负载与滚动发布]]：各种控制器，以及 Deployment 的更新与回滚。
6. [[k8s-imperative-kubectl-commands_zh|III.C.04 命令式 kubectl 与试运行]]：生成清单，而不是手写。

**让 Pod 运行得更好**

7. [[k8s-scheduling-and-node-placement_zh|III.C.08 调度与节点放置]]：`nodeName`、`nodeSelector`、亲和性、污点。
8. [[k8s-resources-and-autoscaling_zh|III.C.09 资源与自动扩缩容]]：requests、limits、Metrics Server、HPA/VPA。
9. [[k8s-init-and-sidecar-containers_zh|III.C.07 Init 容器与边车容器]]：一个 Pod 中的多个容器。
10. [[k8s-pod-lifecycle-and-probes_zh|III.C.06 Pod 生命周期、重启与探针]]：阶段、关闭、重启与拉取策略、探针。

**网络、配置与存储**

11. [[k8s-services-and-networkpolicy_zh|III.C.10 Service 与 NetworkPolicy]]：稳定的访问地址和流量规则。
12. [[k8s-ingress_zh|III.C.11 Ingress]]：进入集群的 HTTP/HTTPS 路由。
13. [[k8s-configmaps-secrets-and-downward-api_zh|III.C.12 ConfigMap、Secret 与 Downward API]]：以环境变量和文件形式提供配置。
14. [[k8s-volumes-and-persistent-storage_zh|III.C.13 卷与持久存储]]：`emptyDir`、PV/PVC/StorageClass、`hostPath`。

**完整示例**

15. [[k8s-milvus-on-kind-with-helm_zh|I.H.03 用 kind 和 Helm 部署 Milvus]]：多节点本地集群、固定版本的 Helm chart，以及连接、暂停和删除实验环境。

Helm 本身，包括 chart、values、release 和升级，在 [[helm-overview_zh|III.D.01 Helm 笔记]]中讲解，以 JupyterHub 为贯穿全篇的例子。

## 4. 关于本组笔记

这些笔记由一个 Org 文件转换而来。转换时合并了重复的选择器、亲和性和滚动发布章节；删除了过时的 Pod 名称和命令输出截取；修正了格式错误的 YAML 和命令参数；并把已过时的 Ingress 控制器安装步骤替换为一个写明前提条件的应用示例。Org 导出设置因不适用于 Markdown 而被省略。
