---
title: "III-B-02 Docker Images"
permalink: notes/kubernetes_and_docker/docker_images_and_dockerfiles_en
---

[[docker-images-and-dockerfiles_zh|III-B-02 中文版]] · [[infrastructure/docker/index|III-B Docker]] · [[kubernetes-and-docker-overview_en|III-C-01 Kubernetes and Docker Overview]]

An **image** is the frozen template a container starts from, like a recipe card plus all the ingredients. A **Dockerfile** is the text file of instructions that builds an image.

This page explains how Docker works out an image's full name, how to build, name and upload (push) an image, what the main Dockerfile instructions do and why building in several stages helps. Installing Docker and the everyday container commands are in [[docker-engine-setup-and-usage_en|III-B-01 Docker Engine Setup and Use]]; how Kubernetes pulls an image is in [[k8s-pod-lifecycle-and-probes_en#4. Image pull policies|III-C-06 Pod Lifecycle §4]].

## 1. Image names

| You write | Docker uses |
|---|---|
| `nginx` | `docker.io/library/nginx:latest` |
| `my-user/my-app` | Docker Hub, namespace `my-user` (no `library/`) |

## 2. Build, tag and push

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
  CTX["Build context<br/>+ Dockerfile"] -->|"docker build -t my-app:dev"| L["Local image my-app:dev"]
  L -->|"docker tag"| T["Second name my-user/my-app:v1<br/>(same image)"]
  T -->|"docker push"| HUB["Registry"]
```

- `-t` gives the image a name and, optionally, a **tag** (the part after the colon, usually a version).
- `docker tag` adds a second name for the same image; the first name stays.
- `docker push` takes just the name to upload to, not a "from" and a "to".
- Files for `COPY` and `ADD` normally come from the **build context**, the folder you pass to `docker build`. `COPY --from` can also take files from another build stage, another image or a named context; `ADD` can also download from the internet. See the [Dockerfile reference](https://docs.docker.com/reference/dockerfile/).

## 3. Dockerfile instructions

| Instruction | Purpose |
|---|---|
| `EXPOSE 5000` | Notes which port the app uses; it doesn't open that port on the machine |
| `CMD echo "Hello World"` | Shell form: runs through a shell, so things like `$VARIABLES` work |
| `CMD ["echo", "Hello World"]` | Exec form: runs the program directly, without a shell |
| `ENTRYPOINT ["executable"]` | Sets the program that always runs; extra words on `docker run` normally replace the `CMD` arguments |

`docker run -p 80:5000 my-app:dev` connects port 80 on the machine to port 5000 in the container, with or without `EXPOSE`. The app inside has to listen on an address the container network can reach, usually `0.0.0.0` (all addresses). (Published ports bypass UFW; see [[linux-firewall-ufw-and-firewalld_en#4. Docker bypasses UFW|IV-F-02 Firewall §4]].)

## 4. CMD and ENTRYPOINT

| `docker run IMAGE ARGS…` with | What runs |
|---|---|
| Only `CMD` | `ARGS` replace `CMD` |
| Exec-form `ENTRYPOINT` (+ optional `CMD`) | The entrypoint, with `ARGS` (or else `CMD`) after it |
| `--entrypoint …` | Replaces the entrypoint itself |

It's spelled **ENTRYPOINT**, not ENTRYPORT. A shell-form entrypoint handles extra arguments and stop signals differently. See [CMD and ENTRYPOINT](https://docs.docker.com/reference/dockerfile/#entrypoint).

## 5. Multi-stage builds

Building a program often needs heavy tools (compilers and so on) that running it doesn't. A **multi-stage build** uses one stage to build and a clean final stage to run. Copy only the finished files you need into the final stage. The image ends up smaller and carries less unneeded software.

## 6. Microservices trade-offs

**Microservices** split one big application into many small services, often one per container. Each part can then be scaled, updated and written in its own way, and each codebase stays small. But splitting doesn't automatically keep failures contained: if one service fails, the services that depend on it can fail too, in a chain. And many small services mean more network traffic to manage, more places to watch for problems and more to run day to day.
