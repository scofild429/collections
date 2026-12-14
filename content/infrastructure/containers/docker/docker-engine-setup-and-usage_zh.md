---
title: "III.B.02 Docker Engine 安装与使用"
unlisted: true
permalink: notes/kubernetes_and_docker/docker_engine_setup_and_usage_zh
---

[[docker-engine-setup-and-usage_en|III.B.02 English]] · [[infrastructure/containers/docker/index|III.B.00 Docker]] · [[kubernetes-and-docker-overview_zh|III.C.01 Kubernetes 与 Docker 总览]]

本篇介绍在 Ubuntu 上安装 Docker Engine、不用 `sudo` 运行它、日常容器命令、清理磁盘空间，以及在容器中使用 GPU。构建自己的镜像见 [[docker-images-and-dockerfiles_zh|III.B.01 Docker 镜像与 Dockerfile]]。

## 1. 安装并免 sudo 运行

按照 [Docker 的 Ubuntu 安装指南](https://docs.docker.com/engine/install/ubuntu/) 安装 Docker Engine。然后，要不用 `sudo` 运行 `docker`：

```bash
sudo usermod -aG docker "$USER"           # 软件包已经创建了 docker 组
newgrp docker                             # 在当前 shell 中生效，或注销后重新登录
```

> [!warning] `docker` 组等同于 root
> 组内任何人都能以 root 身份把主机文件系统挂载进容器。对不受信任的用户，请改用 [rootless 模式](https://docs.docker.com/engine/security/rootless/)。另见 [Docker 安装后步骤](https://docs.docker.com/engine/install/linux-postinstall/)。

## 2. 日常容器命令

```bash
docker pull IMAGE
docker run --rm -it IMAGE /bin/bash       # --rm：退出时删除容器
docker ps -a                              # 所有容器，包括已停止的
docker system df                          # 镜像、容器、卷占用的磁盘空间
```

## 3. 清理磁盘空间

每条命令都会先要求确认：

| 命令 | 删除的内容 |
|---|---|
| `docker container prune` | 所有已停止的容器 |
| `docker image prune` | 悬空（无标签）镜像 |
| `docker image prune -a` | 所有未被容器使用的镜像 |

## 4. 容器中的 GPU

在容器中使用 GPU 需要主机上的 NVIDIA 驱动（[[ubuntu-nvidia-drivers_zh|VII.C.02 NVIDIA 驱动]]）以及 [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html)：

```bash
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker
docker run --rm --gpus all ubuntu nvidia-smi   # 测试
```

## 5. 发布的端口与防火墙

用 `-p` 发布的端口即使被 UFW 拒绝，也能从网络访问。避免的方法见 [[linux-firewall-ufw-and-firewalld_zh#4. Docker 会绕过 UFW|IV.G.02 防火墙 §4]]。
