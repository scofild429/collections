---
title: "Docker Images and Dockerfiles"
---

# Docker Images and Dockerfiles

中文版：[[Docker_Images_and_Dockerfiles_ZH]] · Overview: [[Kubernetes_and_Docker_Overview_EN|Kubernetes and Docker Overview]]

How image names resolve, how to build, tag and push an image, what the main Dockerfile instructions do, and why multi-stage builds help. Installing Docker and day-to-day container commands are in [[Docker_Engine_Setup_and_Usage_EN|Docker Engine Setup and Use]]; how Kubernetes pulls an image is in [[K8s_Pod_Lifecycle_and_Probes_EN#4. Image pull policies|Pod Lifecycle §4]].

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

- `-t` assigns an image name and optional tag.
- Tagging creates another reference to the image; it does not rename or delete the original reference.
- `docker push` takes the destination image reference, not a source and destination pair.
- Local sources for `COPY` and `ADD` normally come from the build context. `COPY --from` can read another build stage, image, or named context; `ADD` also supports remote sources. See the [Dockerfile reference](https://docs.docker.com/reference/dockerfile/).

## 3. Dockerfile instructions

| Instruction | Purpose |
|---|---|
| `EXPOSE 5000` | Documents the container port; does not publish it on the host |
| `CMD echo "Hello World"` | Shell form; uses a shell and supports shell expansion |
| `CMD ["echo", "Hello World"]` | Exec form; runs the executable directly |
| `ENTRYPOINT ["executable"]` | Defines the executable; runtime arguments normally replace `CMD` arguments |

`docker run -p 80:5000 my-app:dev` publishes host port 80 to container port 5000 even without `EXPOSE`. The application must listen on an address reachable through the container network, usually `0.0.0.0`. (Published ports bypass UFW; see [[Linux_Firewall_UFW_and_firewalld_EN#4. Docker bypasses UFW|Firewall §4]].)

## 4. CMD and ENTRYPOINT

| `docker run IMAGE ARGS…` with | What runs |
|---|---|
| Only `CMD` | `ARGS` replace `CMD` |
| Exec-form `ENTRYPOINT` (+ optional `CMD`) | The entrypoint, with `ARGS` (or else `CMD`) as its arguments |
| `--entrypoint …` | Overrides the entrypoint itself |

The spelling is **ENTRYPOINT**, not ENTRYPORT. Shell-form entrypoints have different argument and signal behavior. See [CMD and ENTRYPOINT](https://docs.docker.com/reference/dockerfile/#entrypoint).

## 5. Multi-stage builds

Multi-stage builds separate build tools from the final runtime image. Copy only the required artifacts into the final stage to reduce image size and unnecessary dependencies.

## 6. Microservices trade-offs

Microservices can support independent scaling, deployment, technology choices, and smaller codebases. Fault isolation depends on design: a failed dependency can still cause cascading failures. Distributed systems also introduce networking, observability, and operational complexity.
