---
title: "III-B-03 Multi-Arch Images"
---

[[docker-multi-platform-images_zh|III-B-03 中文版]] · [[infrastructure/docker/index|III-B Docker]] · [[kubernetes-and-docker-overview_en|III-C-01 Kubernetes and Docker Overview]]

One image name, such as `ubuntu:24.04`, can serve both Intel/AMD and ARM machines, and Docker picks the right variant for the machine it runs on. This page explains how Docker writes a **platform**, how one tag points to several platform-specific images, how to inspect or force a platform, and how to build one image for several platforms. Why the platforms differ is in [[cpu-architecture-overview_en|VII-I-01 CPU Architecture]]; building an image in the first place is in [[docker-images-and-dockerfiles_en|III-B-02 Docker Images]].

## 1. Platforms

An OCI/Docker **platform** is usually written `OS/architecture[/variant]`, for example `linux/amd64`, `linux/arm64`, `linux/arm/v7` or `windows/amd64`. The part in brackets is optional. The other tools' names for the same architectures are in [[cpu-architecture-names_en#2. The names in each tool|VII-I-02 Architecture Names §2]].

## 2. One tag, several images

A multi-platform tag points to an **image index**: a list that references one **manifest** per platform, and each manifest describes the image for that platform. Think of a book sold in several translations under one title: you ask for the title and get the edition in your language. Docker normally picks the variant that matches the Docker daemon's platform.

```mermaid
flowchart TD
    A["ubuntu:24.04 image index"] --> B["linux/amd64 manifest"]
    A --> C["linux/arm64 manifest"]
    A --> D["Other platform manifests"]
    B --> E["Intel or AMD Linux host"]
    C --> F["ARM64 Linux host"]
```

Kubernetes relies on the same mechanism. A single-platform image needs a scheduling rule instead ([[k8s-scheduling-and-node-placement_en#4.1 Keep a Pod on the right CPU architecture|III-C-08 Pod Scheduling §4.1]]).

## 3. Inspect and choose a platform

```bash
docker pull ubuntu:24.04
docker buildx imagetools inspect ubuntu:24.04        # list the platforms in the index
docker image inspect ubuntu:24.04 --format '{{.Os}}/{{.Architecture}}'   # the one you pulled

docker run --rm --platform linux/amd64 ubuntu:24.04 uname -m
```

On native x86-64 Linux, the last command should print `x86_64`. If an image has no variant for your platform, Docker reports `no matching manifest for linux/amd64` ([[binary-compatibility-and-abi_en#5. Common errors|VII-I-04 Common errors §5]]).

## 4. Run an image for another architecture

Running an ARM64 container on an Intel host needs suitable emulation support. `--platform` alone doesn't install an emulator:

```bash
docker run --rm --platform linux/arm64 ubuntu:24.04 uname -m
```

How emulation differs from virtualization and from ordinary containers is in [[binary-compatibility-and-abi_en#4. Native, virtualized, emulated or in a container|VII-I-04 ABI and Binaries §4]].

## 5. Build for several platforms

Building a multi-platform image needs a suitable builder, a Dockerfile and a registry you can push to:

```bash
docker buildx build --platform linux/amd64,linux/arm64 \
  -t registry.example.com/myapp:1.0 --push .
```

The builder can produce each platform in one of three ways: on native build nodes of that architecture, by cross-compiling ([[cross-compilation-and-cpu-targets_en|VII-I-05 Building for a CPU]]) or by emulation with QEMU.

## 6. References

- [Docker multi-platform builds](https://docs.docker.com/build/building/multi-platform/)
