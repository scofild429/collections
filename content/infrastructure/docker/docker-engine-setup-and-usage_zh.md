---
title: "III-B-01 Docker Engine"
unlisted: true
permalink: notes/kubernetes_and_docker/docker_engine_setup_and_usage_zh
---

[[docker-engine-setup-and-usage_en|III-B-01 English]] · [[infrastructure/docker/index|III-B Docker]] · [[kubernetes-and-docker-overview_zh|III-C-01 Kubernetes 与 Docker 总览]]

**Docker** 把程序放在 **容器**（container）里运行：容器是一个封好的盒子，里面装着程序和它需要的一切，所以它在任何机器上都跑得一样。这一篇先比较在 Ubuntu 上安装 Docker 的两种办法，再讲怎样安装 Docker Engine、怎样不用 `sudo` 使用它、日常命令、怎样腾出磁盘空间，以及怎样让容器用上显卡（GPU）。构建你自己的镜像见 [[docker-images-and-dockerfiles_zh|III-B-02 Docker 镜像与 Dockerfile]]。

## 1. 安装并免 sudo 运行

### 1.1 APT 软件源还是 Snap

在 Ubuntu 上，Docker 可以从 Docker 自己的 APT 软件源安装，也可以装成 [Canonical 的 Docker Snap](https://snapcraft.io/docker)。**Snap** 是 Canonical 的一种自带依赖的软件包格式，它把每个应用关在自己的隔离区域里（限制，confinement）：

| 特性 | Docker 官方 APT 软件源 | Canonical 的 Docker Snap |
|---|---|---|
| 提供方 | Docker | Canonical |
| 软件包 | `docker-ce` | `docker` |
| 更新 | APT | Snap 自动刷新（默认开启） |
| 限制 | 普通的 Linux 服务集成 | 额外的 Snap 限制 |
| 版本控制 | 软件包版本和 APT 固定（pinning） | Snap 通道和刷新控制 |
| 服务管理 | systemd | Snap 服务 |
| 宿主机文件夹和外部存储 | 普通的 Docker/Linux 权限 | 可能需要 Snap 专门的配置 |
| NVIDIA 集成 | 标准的 NVIDIA Container Toolkit 做法（第 4 节） | 可能需要 Snap 专门的集成 |

典型的默认路径（会随配置和版本变化）：

| 组件 | APT | Snap |
|---|---|---|
| 命令行 | `/usr/bin/docker` | `/snap/bin/docker` |
| 守护进程配置 | `/etc/docker/daemon.json` | `/var/snap/docker/current/config/daemon.json` |
| Docker 数据目录 | `/var/lib/docker` | `/var/snap/docker/common/var-lib-docker` |
| 重启 | `sudo systemctl restart docker` | `sudo snap restart docker` |

还有第三种办法：`sudo apt install docker.io` 装的是 Ubuntu 自己打包的 Docker，而不是 Docker 的 `docker-ce` 软件包。

做 OpenLDAP 实验，以及涉及 Kubernetes、CephFS、网络和 NVIDIA GPU 的基础设施工作，用 Docker 官方的 APT 软件源。Snap 适合简单的本机使用，但它的打包方式和限制会多出一些要考虑的事。

### 1.2 从 Docker 的软件源安装

按照 [Docker 的 Ubuntu 安装指南](https://docs.docker.com/engine/install/ubuntu/) 配置软件源。它的配置行用 `$(dpkg --print-architecture)` 填入你机器的架构（[[cpu-architecture-names_zh#4. Debian 包名里的架构|VII-I-02 架构名称 第 4 节]]）。然后安装并检查：

```bash
sudo apt install docker-ce docker-ce-cli containerd.io \
  docker-buildx-plugin docker-compose-plugin
sudo docker run --rm hello-world
sudo docker version
docker compose version
docker buildx version
```

> [!warning] 一台机器只装一种 Docker
> 别不小心把几种 Docker 发行版并排装在一起。在已有的 Kubernetes 节点上，动手之前先检查和已装的 containerd、runc 软件包有没有冲突。

### 1.3 免 sudo 运行

为了不用每次都敲 `sudo` 就能运行 `docker`：

```bash
sudo usermod -aG docker "$USER"           # 软件包已经创建了 docker 组
newgrp docker                             # 在当前 shell 中生效，或注销后重新登录
```

> [!warning] `docker` 组等同于 root
> 这个组里的任何人，都能在容器里以 root（权力最大的管理员用户）身份打开整台机器的文件。所以只把你愿意交给完整管理员权限的人加进来。其他人请改用 [rootless 模式](https://docs.docker.com/engine/security/rootless/)。另见 [Docker 安装后步骤](https://docs.docker.com/engine/install/linux-postinstall/)。

## 2. 日常容器命令

```bash
docker pull IMAGE
docker run --rm -it IMAGE /bin/bash       # --rm：退出时删除容器
docker ps -a                              # 所有容器，包括已停止的
docker system df                          # 镜像、容器、卷占用的磁盘空间
```

## 3. 清理磁盘空间

镜像和旧容器会越积越多，吃掉磁盘空间。下面每条命令在删除任何东西之前都会先问你：

| 命令 | 删除的内容 |
|---|---|
| `docker container prune` | 所有已停止的容器 |
| `docker image prune` | 不再有名字的遗留镜像（悬空镜像） |
| `docker image prune -a` | 所有没被容器使用的镜像 |

## 4. 容器中的 GPU

要让容器用上 NVIDIA 显卡，机器本身需要装 NVIDIA 驱动（[[ubuntu-nvidia-drivers_zh|VII-C-02 NVIDIA 驱动]]）以及 [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html)：

```bash
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker
docker run --rm --gpus all ubuntu nvidia-smi   # 测试
```

## 5. 发布的端口与防火墙

注意：你用 `-p` 打开的端口，即使 UFW 防火墙说它们被挡住了，也能从网络上访问。怎么避免，见 [[linux-firewall-ufw-and-firewalld_zh#4. Docker 会绕过 UFW|IV-F-02 防火墙 §4]]。
