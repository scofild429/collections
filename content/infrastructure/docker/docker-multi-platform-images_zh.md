---
title: "III-B-03 多架构镜像"
unlisted: true
---

[[docker-multi-platform-images_en|III-B-03 English]] · [[infrastructure/docker/index|III-B Docker]] · [[kubernetes-and-docker-overview_zh|III-C-01 容器总览]]

一个镜像名，比如 `ubuntu:24.04`，可以同时服务 Intel/AMD 和 ARM 机器，Docker 会为它所在的机器挑出合适的版本。这一篇讲 Docker 怎样表示一个 **平台**（platform），一个标签怎样指向几个针对不同平台的镜像，怎样查看或强制指定平台，以及怎样为几个平台构建同一个镜像。各平台为什么不同，见 [[cpu-architecture-overview_zh|VII-I-01 CPU 架构]]；最基本的镜像构建见 [[docker-images-and-dockerfiles_zh|III-B-02 Docker 镜像]]。

## 1. 平台

OCI/Docker 的 **平台** 通常写成 `OS/architecture[/variant]`，比如 `linux/amd64`、`linux/arm64`、`linux/arm/v7` 或 `windows/amd64`。方括号里的部分可以没有。其他工具怎么称呼同样的架构，见 [[cpu-architecture-names_zh#2. 各个工具里的名字|VII-I-02 架构名称 第 2 节]]。

## 2. 一个标签，多个镜像

多平台的标签指向一个 **镜像索引**（image index）：一张清单，每个平台对应一份 **清单文件**（manifest），每份清单文件描述这个平台的镜像。可以想象一本书出了好几种译本，书名只有一个：你报出书名，拿到的是你那种语言的版本。Docker 通常会挑出和 Docker 守护进程所在平台相符的版本。

```mermaid
flowchart TD
    A["ubuntu:24.04 镜像索引"] --> B["linux/amd64 清单文件"]
    A --> C["linux/arm64 清单文件"]
    A --> D["其他平台的清单文件"]
    B --> E["Intel 或 AMD 的 Linux 主机"]
    C --> F["ARM64 的 Linux 主机"]
```

Kubernetes 用的也是这套机制。如果镜像只支持一个平台，就要靠调度规则把 Pod 放到合适的节点上（[[k8s-scheduling-and-node-placement_zh#4.1 让 Pod 跑在正确的 CPU 架构上|III-C-08 Pod 调度 第 4.1 节]]）。

## 3. 查看和选择平台

```bash
docker pull ubuntu:24.04
docker buildx imagetools inspect ubuntu:24.04        # 列出索引里的各个平台
docker image inspect ubuntu:24.04 --format '{{.Os}}/{{.Architecture}}'   # 你拉下来的是哪一个

docker run --rm --platform linux/amd64 ubuntu:24.04 uname -m
```

在原生的 x86-64 Linux 上，最后一条命令应该输出 `x86_64`。如果一个镜像没有你这个平台的版本，Docker 会报 `no matching manifest for linux/amd64`（[[binary-compatibility-and-abi_zh#5. 常见错误|VII-I-04 常见错误 第 5 节]]）。

## 4. 运行另一种架构的镜像

在 Intel 主机上运行 ARM64 容器，需要合适的模拟支持。光加 `--platform` 不会装上模拟器：

```bash
docker run --rm --platform linux/arm64 ubuntu:24.04 uname -m
```

模拟和虚拟化、和普通容器有什么不同，见 [[binary-compatibility-and-abi_zh#4. 原生、虚拟化、模拟还是容器|VII-I-04 ABI 与二进制程序 第 4 节]]。

## 5. 为多个平台构建

构建多平台镜像，需要一个合适的构建器（builder）、一个 Dockerfile，以及一个你能推送的镜像仓库：

```bash
docker buildx build --platform linux/amd64,linux/arm64 \
  -t registry.example.com/myapp:1.0 --push .
```

构建器可以用三种办法产出每个平台的版本：在这种架构的原生构建节点上构建、交叉编译（[[cross-compilation-and-cpu-targets_zh|VII-I-05 针对 CPU 构建]]），或者用 QEMU 模拟。

## 6. 参考资料

- [Docker 多平台构建](https://docs.docker.com/build/building/multi-platform/)
