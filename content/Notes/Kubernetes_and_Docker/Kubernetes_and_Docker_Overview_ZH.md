---
title: "Kubernetes 与 Docker 总览"
unlisted: true
---

# Kubernetes 与 Docker 总览

English version: [[Kubernetes_and_Docker_Overview_EN]] · 索引：[[Notes/Kubernetes_and_Docker/index|Kubernetes 与 Docker]]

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
| Dockerfile、镜像、镜像仓库 | [[Docker_Images_and_Dockerfiles_ZH\|Docker 镜像与 Dockerfile]] |
| 工作站上的 Docker | [[Docker_Engine_Setup_and_Usage_ZH\|Docker Engine 安装与使用]] |
| kubectl 上下文、命名空间、Pod | [[K8s_Contexts_Namespaces_and_Pods_ZH\|上下文、命名空间与 Pod]] |
| 把一切连接起来的标签 | [[K8s_Labels_Selectors_and_Annotations_ZH\|标签、选择器与注解]] |
| Deployment、ReplicaSet 等控制器 | [[K8s_Workloads_and_Rollouts_ZH\|工作负载与滚动发布]] |
| 调度器 | [[K8s_Scheduling_and_Node_Placement_ZH\|调度与节点放置]] |
| Service、NetworkPolicy | [[K8s_Services_and_NetworkPolicy_ZH\|Service 与 NetworkPolicy]] |
| Ingress | [[K8s_Ingress_ZH\|Ingress]] |
| ConfigMap、Secret | [[K8s_ConfigMaps_Secrets_and_Downward_API_ZH\|ConfigMap、Secret 与 Downward API]] |
| PersistentVolumeClaim | [[K8s_Volumes_and_Persistent_Storage_ZH\|卷与持久存储]] |

## 2. 本组笔记的约定

- 除非另有说明，示例都作用于**当前命名空间**（[[K8s_Contexts_Namespaces_and_Pods_ZH#1. 上下文与命名空间|设置方法]]）。
- 把示例中的节点名（`my-second-cluster-worker`）、镜像标签、路径和域名换成你环境中的值。
- 示例中的镜像标签只是示意；要可复现的部署，请固定经过测试的版本或摘要（digest）。
- 这些示例是学习材料，不是经过测试的部署包。与版本相关的行为，请对照你的集群和所选 chart 版本的文档核实。

## 3. 阅读顺序

**容器**

1. [[Docker_Images_and_Dockerfiles_ZH|Docker 镜像与 Dockerfile]]：镜像名、构建/打标签/推送、`CMD` 与 `ENTRYPOINT`、多阶段构建。
2. [[Docker_Engine_Setup_and_Usage_ZH|Docker Engine 安装与使用]]：安装、`docker` 组、清理、GPU。

**Kubernetes 对象**

3. [[K8s_Contexts_Namespaces_and_Pods_ZH|上下文、命名空间与 Pod]]：命令作用在哪里，以及日常的 Pod 命令。
4. [[K8s_Labels_Selectors_and_Annotations_ZH|标签、选择器与注解]]：对象之间如何找到彼此。
5. [[K8s_Workloads_and_Rollouts_ZH|工作负载与滚动发布]]：各种控制器，以及 Deployment 的更新与回滚。
6. [[K8s_Imperative_kubectl_Commands_ZH|命令式 kubectl 与试运行]]：生成清单，而不是手写。

**让 Pod 运行得更好**

7. [[K8s_Scheduling_and_Node_Placement_ZH|调度与节点放置]]：`nodeName`、`nodeSelector`、亲和性、污点。
8. [[K8s_Resources_and_Autoscaling_ZH|资源与自动扩缩容]]：requests、limits、Metrics Server、HPA/VPA。
9. [[K8s_Init_and_Sidecar_Containers_ZH|Init 容器与边车容器]]：一个 Pod 中的多个容器。
10. [[K8s_Pod_Lifecycle_and_Probes_ZH|Pod 生命周期、重启与探针]]：阶段、关闭、重启与拉取策略、探针。

**网络、配置与存储**

11. [[K8s_Services_and_NetworkPolicy_ZH|Service 与 NetworkPolicy]]：稳定的访问地址和流量规则。
12. [[K8s_Ingress_ZH|Ingress]]：进入集群的 HTTP/HTTPS 路由。
13. [[K8s_ConfigMaps_Secrets_and_Downward_API_ZH|ConfigMap、Secret 与 Downward API]]：以环境变量和文件形式提供配置。
14. [[K8s_Volumes_and_Persistent_Storage_ZH|卷与持久存储]]：`emptyDir`、PV/PVC/StorageClass、`hostPath`。

**完整示例**

15. [[K8s_Milvus_on_kind_with_Helm_ZH|用 kind 和 Helm 部署 Milvus]]：多节点本地集群、固定版本的 Helm chart，以及连接、暂停和删除实验环境。

Helm 本身，包括 chart、values、release 和升级，在 [[Helm_Overview_ZH|Helm 笔记]]中讲解，以 JupyterHub 为贯穿全篇的例子。

## 4. 关于本组笔记

这些笔记由一个 Org 文件转换而来。转换时合并了重复的选择器、亲和性和滚动发布章节；删除了过时的 Pod 名称和命令输出截取；修正了格式错误的 YAML 和命令参数；并把已过时的 Ingress 控制器安装步骤替换为一个写明前提条件的应用示例。Org 导出设置因不适用于 Markdown 而被省略。
