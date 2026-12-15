---
title: "III-C-01 容器总览"
unlisted: true
permalink: notes/kubernetes_and_docker/kubernetes_and_docker_overview_zh
---

[[kubernetes-and-docker-overview_en|III-C-01 English]] · [[infrastructure/kubernetes/index|III-C Kubernetes]] · [[infrastructure/index|III 基础设施]]

**Docker** 把一个程序和它需要的一切打包进一个 **容器镜像**（container image），让它在哪里都跑得一样。**Kubernetes** 在一组机器（一个 **集群**，cluster）上运行很多这样的容器。容器崩溃时，Kubernetes 会重启它们；它还把容器分散到各台机器上，把它们彼此连起来，也连到外面的世界。这组笔记给出两者的实用命令和例子。这一篇总览展示各个部分怎样拼在一起，说明每个例子都遵循的约定，并建议一个阅读顺序。每个主题只在一篇笔记里讲。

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
| Dockerfile、镜像、镜像仓库 | [[docker-images-and-dockerfiles_zh\|III-B-01 Docker 镜像与 Dockerfile]] |
| 工作站上的 Docker | [[docker-engine-setup-and-usage_zh\|III-B-02 Docker Engine 安装与使用]] |
| kubectl 上下文、命名空间、Pod | [[k8s-contexts-namespaces-and-pods_zh\|III-C-02 上下文、命名空间与 Pod]] |
| 把一切连接起来的标签 | [[k8s-labels-selectors-and-annotations_zh\|III-C-03 标签、选择器与注解]] |
| Deployment、ReplicaSet 等控制器 | [[k8s-workloads-and-rollouts_zh\|III-C-05 工作负载与滚动发布]] |
| 调度器 | [[k8s-scheduling-and-node-placement_zh\|III-C-08 调度与节点放置]] |
| Service、NetworkPolicy | [[k8s-services-and-networkpolicy_zh\|III-C-10 Service 与 NetworkPolicy]] |
| Ingress | [[k8s-ingress_zh\|III-C-11 Ingress]] |
| ConfigMap、Secret | [[k8s-configmaps-secrets-and-downward-api_zh\|III-C-12 ConfigMap、Secret 与 Downward API]] |
| PersistentVolumeClaim | [[k8s-volumes-and-persistent-storage_zh\|III-C-13 卷与持久存储]] |

## 2. 本组笔记的约定

- 除非另有说明，例子都作用在你的 **当前命名空间** 里（[[k8s-contexts-namespaces-and-pods_zh#1. 上下文与命名空间|III-C-02 设置方法]]）。
- 把示例里的机器名（`my-second-cluster-worker`）、镜像标签、路径和域名换成你自己的。
- 例子里的镜像标签只是例子。想要能重复出同样的结果，就固定你测试过的确切版本或摘要（digest）。
- 这些例子是学习用的，不是测试过、可以直接部署的包。凡是随版本变化的东西，都对照你的集群和 chart 版本的文档检查一下。

## 3. 阅读顺序

**容器**

1. [[docker-images-and-dockerfiles_zh|III-B-01 Docker 镜像与 Dockerfile]]：镜像名，构建、命名和上传，`CMD` 与 `ENTRYPOINT`，分阶段构建。
2. [[docker-engine-setup-and-usage_zh|III-B-02 Docker Engine 安装与使用]]：安装、`docker` 组、腾出磁盘空间、GPU。

**Kubernetes 对象**

3. [[k8s-contexts-namespaces-and-pods_zh|III-C-02 上下文、命名空间与 Pod]]：命令作用在哪里，以及日常的 Pod 命令。
4. [[k8s-labels-selectors-and-annotations_zh|III-C-03 标签、选择器与注解]]：对象之间怎样找到彼此。
5. [[k8s-workloads-and-rollouts_zh|III-C-05 工作负载与滚动发布]]：各种控制器，以及 Deployment 的更新与回滚。
6. [[k8s-imperative-kubectl-commands_zh|III-C-04 命令式 kubectl 与试运行]]：让 `kubectl` 替你写 YAML 文件。

**让 Pod 运行得更好**

7. [[k8s-scheduling-and-node-placement_zh|III-C-08 调度与节点放置]]：`nodeName`、`nodeSelector`、亲和性、污点。
8. [[k8s-resources-and-autoscaling_zh|III-C-09 资源与自动扩缩容]]：CPU 和内存的 requests 与 limits、Metrics Server、自动扩缩容（HPA/VPA）。
9. [[k8s-init-and-sidecar-containers_zh|III-C-07 Init 容器与边车容器]]：一个 Pod 里放不止一个容器。
10. [[k8s-pod-lifecycle-and-probes_zh|III-C-06 Pod 生命周期、重启与探针]]：Pod 的状态、关闭、容器什么时候重启和重新下载镜像、健康检查。

**网络、配置与存储**

11. [[k8s-services-and-networkpolicy_zh|III-C-10 Service 与 NetworkPolicy]]：固定的地址和流量规则。
12. [[k8s-ingress_zh|III-C-11 Ingress]]：把外面来的网页流量送到对的应用。
13. [[k8s-configmaps-secrets-and-downward-api_zh|III-C-12 ConfigMap、Secret 与 Downward API]]：以环境变量和文件的形式把设置交给容器。
14. [[k8s-volumes-and-persistent-storage_zh|III-C-13 卷与持久存储]]：数据存在哪里，包括 `emptyDir`、PV/PVC/StorageClass 和 `hostPath`。

**完整示例**

15. [[k8s-milvus-on-kind-with-helm_zh|I-E-03 用 kind 和 Helm 部署 Milvus]]：在一台电脑上跑一个多节点集群，安装一个固定版本的 Helm chart，以及怎样连接、暂停和删除这一整套环境。

Helm 本身，包括 chart、values、release 和升级，在 [[helm-overview_zh|III-D-01 Helm 笔记]]中讲解，以 JupyterHub 为贯穿全篇的例子。

## 4. 关于本组笔记

这些笔记最初是一个 Org 文件。转换时，我合并了重复的选择器、亲和性和滚动发布章节。我删掉了过时的 Pod 名称和命令输出，修好了写错的 YAML 和命令选项，并把过时的 Ingress 控制器安装步骤换成了一个先列出所需条件的应用示例。Org 的导出设置去掉了，因为 Markdown 用不上它们。
