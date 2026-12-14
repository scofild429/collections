---
title: "III.B.01 Docker 镜像与 Dockerfile"
unlisted: true
permalink: notes/kubernetes_and_docker/docker_images_and_dockerfiles_zh
---

[[docker-images-and-dockerfiles_en|III.B.01 English]] · [[infrastructure/containers/docker/index|III.B.00 Docker]] · [[kubernetes-and-docker-overview_zh|III.C.01 Kubernetes 与 Docker 总览]]

本篇说明镜像名如何解析、如何构建/打标签/推送镜像、主要 Dockerfile 指令的作用，以及多阶段构建为什么有用。Docker 的安装和日常容器命令见 [[docker-engine-setup-and-usage_zh|III.B.02 Docker Engine 安装与使用]]；Kubernetes 如何拉取镜像见 [[k8s-pod-lifecycle-and-probes_zh#4. 镜像拉取策略|III.C.06 Pod 生命周期 §4]]。

## 1. 镜像名

| 你写的 | Docker 实际使用的 |
|---|---|
| `nginx` | `docker.io/library/nginx:latest` |
| `my-user/my-app` | Docker Hub，命名空间 `my-user`（不加 `library/`） |

## 2. 构建、打标签和推送

```bash
docker pull nginx:alpine
docker build -t my-app:dev .
docker build -t my-app:dev -f /path/to/Dockerfile /path/to/build-context

docker tag my-app:dev my-user/my-app:v1
docker login
docker push my-user/my-app:v1
```

```mermaid
flowchart LR
  CTX["构建上下文<br/>+ Dockerfile"] -->|"docker build -t my-app:dev"| L["本地镜像 my-app:dev"]
  L -->|"docker tag"| T["第二个名字 my-user/my-app:v1<br/>（同一个镜像）"]
  T -->|"docker push"| HUB["镜像仓库"]
```

- `-t` 指定镜像名和可选的标签。
- 打标签只是给镜像再加一个引用，不会重命名或删除原来的引用。
- `docker push` 接受的是目标镜像引用，而不是“源 + 目标”两个参数。
- `COPY` 和 `ADD` 的本地来源通常来自构建上下文。`COPY --from` 可以读取另一个构建阶段、镜像或具名上下文；`ADD` 还支持远程来源。参见 [Dockerfile 参考](https://docs.docker.com/reference/dockerfile/)。

## 3. Dockerfile 指令

| 指令 | 作用 |
|---|---|
| `EXPOSE 5000` | 说明容器端口；并不在主机上发布它 |
| `CMD echo "Hello World"` | Shell 形式；经过 shell 执行，支持 shell 展开 |
| `CMD ["echo", "Hello World"]` | Exec 形式；直接运行可执行文件 |
| `ENTRYPOINT ["executable"]` | 指定可执行文件；运行时参数通常替换 `CMD` 的参数 |

`docker run -p 80:5000 my-app:dev` 即使没有 `EXPOSE`，也会把主机端口 80 发布到容器端口 5000。应用必须监听容器网络可以访问到的地址，通常是 `0.0.0.0`。（发布的端口会绕过 UFW，见 [[linux-firewall-ufw-and-firewalld_zh#4. Docker 会绕过 UFW|IV.G.02 防火墙 §4]]。）

## 4. CMD 与 ENTRYPOINT

| `docker run IMAGE ARGS…` 时，镜像中有 | 实际运行的是 |
|---|---|
| 只有 `CMD` | `ARGS` 替换 `CMD` |
| Exec 形式的 `ENTRYPOINT`（可另有 `CMD`） | 入口程序，以 `ARGS`（没有则用 `CMD`）作为参数 |
| `--entrypoint …` | 覆盖入口程序本身 |

拼写是 **ENTRYPOINT**，不是 ENTRYPORT。Shell 形式的入口程序在参数和信号处理上行为不同。参见 [CMD 与 ENTRYPOINT](https://docs.docker.com/reference/dockerfile/#entrypoint)。

## 5. 多阶段构建

多阶段构建把构建工具和最终运行镜像分开。只把需要的产物复制到最后一个阶段，以减小镜像体积、去掉不必要的依赖。

## 6. 微服务的取舍

微服务有助于独立扩缩容、独立部署、自由选择技术栈和缩小代码库。故障隔离取决于设计：一个失败的依赖仍可能引发级联故障。分布式系统还会带来网络、可观测性和运维方面的复杂性。
