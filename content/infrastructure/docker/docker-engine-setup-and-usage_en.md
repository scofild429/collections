---
title: "III-B-02 Docker Engine"
permalink: notes/kubernetes_and_docker/docker_engine_setup_and_usage_en
---

[[docker-engine-setup-and-usage_zh|III-B-02 中文版]] · [[infrastructure/docker/index|III-B Docker]] · [[kubernetes-and-docker-overview_en|III-C-01 Kubernetes and Docker Overview]]

**Docker** runs programs in **containers**: sealed boxes that carry the program together with everything it needs, so it runs the same on any machine. This page compares the two ways to install Docker on Ubuntu, then shows how to install Docker Engine, use it without `sudo`, run the everyday commands, free up disk space and give containers access to a graphics card (GPU). Building your own images is in [[docker-images-and-dockerfiles_en|III-B-01 Docker Images and Dockerfiles]].

## 1. Install and run without sudo

### 1.1 APT repository or Snap

On Ubuntu you can get Docker from Docker's own APT repository or as [Canonical's Docker Snap](https://snapcraft.io/docker). A **Snap** is Canonical's self-contained package format that keeps each app in its own fenced-off area (confinement):

| Feature | Official Docker APT repository | Canonical Docker Snap |
|---|---|---|
| Provider | Docker | Canonical |
| Package | `docker-ce` | `docker` |
| Updates | APT | Snap refreshes (automatic by default) |
| Confinement | Normal Linux service integration | Extra Snap confinement |
| Version control | Package versions and APT pinning | Snap channels and refresh controls |
| Service management | systemd | Snap services |
| Host folders and external storage | Ordinary Docker/Linux permissions | May need Snap-specific configuration |
| NVIDIA integration | The standard NVIDIA Container Toolkit setup (§4) | May need Snap-specific integration |

Typical default paths, which can vary with configuration and version:

| Component | APT | Snap |
|---|---|---|
| CLI | `/usr/bin/docker` | `/snap/bin/docker` |
| Daemon configuration | `/etc/docker/daemon.json` | `/var/snap/docker/current/config/daemon.json` |
| Docker data root | `/var/lib/docker` | `/var/snap/docker/common/var-lib-docker` |
| Restart | `sudo systemctl restart docker` | `sudo snap restart docker` |

A third option, `sudo apt install docker.io`, installs Ubuntu's own packaged Docker rather than Docker's `docker-ce` packages.

Use the official Docker APT repository for OpenLDAP experiments and for infrastructure work with Kubernetes, CephFS, networking and NVIDIA GPUs. Snap is handy for simple local use, but its packaging and confinement add things to think about.

### 1.2 Install from Docker's repository

Set up the repository by following [Docker's Ubuntu guide](https://docs.docker.com/engine/install/ubuntu/). Its setup line uses `$(dpkg --print-architecture)` to fill in your machine's architecture ([[cpu-architecture-names_en#4. Architecture in Debian package names|VII-I-02 Architecture Names §4]]). Then install and check:

```bash
sudo apt install docker-ce docker-ce-cli containerd.io \
  docker-buildx-plugin docker-compose-plugin
sudo docker run --rm hello-world
sudo docker version
docker compose version
docker buildx version
```

> [!warning] One Docker per machine
> Don't install several Docker distributions side by side by accident. On existing Kubernetes nodes, check for conflicts with the installed containerd and runc packages before you change anything.

### 1.3 Run without sudo

So you can run `docker` without typing `sudo` every time:

```bash
sudo usermod -aG docker "$USER"           # the package already created the docker group
newgrp docker                             # apply in this shell, or log out and in
```

> [!warning] The `docker` group is root-equivalent
> Anyone in this group can open the whole machine's files inside a container as root (the all-powerful admin user). So only add people you'd trust with full admin rights. For anyone else, use [rootless mode](https://docs.docker.com/engine/security/rootless/) instead. See also [Docker post-installation steps](https://docs.docker.com/engine/install/linux-postinstall/).

## 2. Everyday container commands

```bash
docker pull IMAGE
docker run --rm -it IMAGE /bin/bash       # --rm deletes the container on exit
docker ps -a                              # all containers, including stopped
docker system df                          # disk usage by images, containers, volumes
```

## 3. Clean up disk space

Images and old containers pile up and eat disk space. Each of these commands asks before deleting anything:

| Command | Removes |
|---|---|
| `docker container prune` | All stopped containers |
| `docker image prune` | Leftover images that no longer have a name (dangling) |
| `docker image prune -a` | Every image not used by a container |

## 4. GPUs in containers

For a container to use an NVIDIA graphics card, the machine itself needs the NVIDIA driver ([[ubuntu-nvidia-drivers_en|VII-C-02 NVIDIA Drivers]]) plus the [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html):

```bash
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker
docker run --rm --gpus all ubuntu nvidia-smi   # test
```

## 5. Published ports and the firewall

Watch out: ports you open with `-p` can be reached from the network even if your UFW firewall says they're blocked. How to avoid that is in [[linux-firewall-ufw-and-firewalld_en#4. Docker bypasses UFW|IV-H-02 Firewall §4]].
