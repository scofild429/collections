---
title: "III-B-01 Docker 镜像"
unlisted: true
permalink: notes/kubernetes_and_docker/docker_images_and_dockerfiles_zh
---

[[docker-images-and-dockerfiles_en|III-B-01 English]] · [[infrastructure/docker/index|III-B Docker]] · [[kubernetes-and-docker-overview_zh|III-C-01 Kubernetes 与 Docker 总览]]

**镜像**（image）是容器启动时用的冻结模板，就像一张菜谱卡片加上所有的食材。**Dockerfile** 是一个文本文件，里面写着构建镜像的指令。这一篇讲 Docker 怎样得出一个镜像的完整名字，怎样构建、命名和上传（推送）镜像，主要的 Dockerfile 指令做什么，以及为什么分几个阶段构建有好处。Docker 的安装和日常容器命令见 [[docker-engine-setup-and-usage_zh|III-B-02 Docker Engine 安装与使用]]；Kubernetes 如何拉取镜像见 [[k8s-pod-lifecycle-and-probes_zh#4. 镜像拉取策略|III-C-06 Pod 生命周期 §4]]。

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

- `-t` 给镜像起名字，还可以加一个 **标签**（tag，冒号后面的部分，通常是版本号）。
- `docker tag` 给同一个镜像再加一个名字；原来的名字还在。
- `docker push` 只需要一个参数，就是要上传的镜像名；它不需要“从哪里”和“到哪里”两个参数。
- `COPY` 和 `ADD` 用的文件通常来自 **构建上下文**（build context），也就是你交给 `docker build` 的那个文件夹。`COPY --from` 还可以从另一个构建阶段、另一个镜像或一个具名上下文里取文件；`ADD` 还可以从网上下载。参见 [Dockerfile 参考](https://docs.docker.com/reference/dockerfile/)。

## 3. Dockerfile 指令

| 指令 | 作用 |
|---|---|
| `EXPOSE 5000` | 记下应用用哪个端口；它不会在机器上打开这个端口 |
| `CMD echo "Hello World"` | Shell 形式：经过 shell 运行，所以 `$VARIABLES` 这类写法能用 |
| `CMD ["echo", "Hello World"]` | Exec 形式：不经过 shell，直接运行程序 |
| `ENTRYPOINT ["executable"]` | 设定总是会运行的程序；`docker run` 后面多写的词通常替换 `CMD` 的参数 |

`docker run -p 80:5000 my-app:dev` 把机器上的 80 端口接到容器里的 5000 端口，有没有 `EXPOSE` 都一样。里面的应用必须监听容器网络能访问到的地址，通常是 `0.0.0.0`（所有地址）。（发布的端口会绕过 UFW，见 [[linux-firewall-ufw-and-firewalld_zh#4. Docker 会绕过 UFW|IV-H-02 防火墙 §4]]。）

## 4. CMD 与 ENTRYPOINT

| `docker run IMAGE ARGS…` 时，镜像中有 | 实际运行的是 |
|---|---|
| 只有 `CMD` | `ARGS` 替换 `CMD` |
| Exec 形式的 `ENTRYPOINT`（可另有 `CMD`） | 入口程序，后面跟着 `ARGS`（没有就用 `CMD`） |
| `--entrypoint …` | 换掉入口程序本身 |

拼写是 **ENTRYPOINT**，不是 ENTRYPORT。Shell 形式的入口程序处理多出来的参数和停止信号的方式不一样。参见 [CMD 与 ENTRYPOINT](https://docs.docker.com/reference/dockerfile/#entrypoint)。

## 5. 多阶段构建

构建一个程序常常需要很重的工具（编译器之类），而运行它并不需要。**多阶段构建**（multi-stage build）用一个阶段来构建，再用一个干净的最终阶段来运行。只把你需要的成品文件复制到最终阶段。这样镜像更小，带的多余软件也更少。

## 6. 微服务的取舍

**微服务**（microservices）把一个大应用拆成许多小服务，常常一个容器一个服务。这样每一部分都能按自己的方式扩容、更新和编写，每份代码也保持小巧。但拆开并不会自动把故障隔离开：一个服务坏了，依赖它的服务也可能接连坏掉。而且小服务多了，要管的网络流量更多，要盯着出问题的地方更多，日常要运维的东西也更多。
