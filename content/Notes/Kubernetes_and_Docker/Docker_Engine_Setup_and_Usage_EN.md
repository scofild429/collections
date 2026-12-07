---
title: "Docker Engine Setup and Use"
---

# Docker Engine Setup and Use

中文版：[[Docker_Engine_Setup_and_Usage_ZH]] · Overview: [[Kubernetes_and_Docker_Overview_EN|Kubernetes and Docker Overview]]

Installing Docker Engine on Ubuntu, running it without `sudo`, the everyday container commands, cleaning up disk space, and GPUs in containers. Building your own images is in [[Docker_Images_and_Dockerfiles_EN|Docker Images and Dockerfiles]].

## 1. Install and run without sudo

Install Docker Engine from [Docker's Ubuntu guide](https://docs.docker.com/engine/install/ubuntu/). Then, to run `docker` without `sudo`:

```bash
sudo usermod -aG docker "$USER"           # the package already created the docker group
newgrp docker                             # apply in this shell, or log out and in
```

> [!warning] The `docker` group is root-equivalent
> Anyone in it can mount the host filesystem into a container as root. For untrusted users, use [rootless mode](https://docs.docker.com/engine/security/rootless/) instead. See also [Docker post-installation steps](https://docs.docker.com/engine/install/linux-postinstall/).

## 2. Everyday container commands

```bash
docker pull IMAGE
docker run --rm -it IMAGE /bin/bash       # --rm deletes the container on exit
docker ps -a                              # all containers, including stopped
docker system df                          # disk usage by images, containers, volumes
```

## 3. Clean up disk space

Each command asks for confirmation:

| Command | Removes |
|---|---|
| `docker container prune` | All stopped containers |
| `docker image prune` | Dangling (untagged) images |
| `docker image prune -a` | Every image not used by a container |

## 4. GPUs in containers

GPUs in containers need the host NVIDIA driver ([[Ubuntu_NVIDIA_Drivers_EN|NVIDIA Drivers]]) plus the [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html):

```bash
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker
docker run --rm --gpus all ubuntu nvidia-smi   # test
```

## 5. Published ports and the firewall

Ports published with `-p` are reachable from the network even if UFW denies them. How to avoid that is in [[Linux_Firewall_UFW_and_firewalld_EN#4. Docker bypasses UFW|Firewall §4]].
