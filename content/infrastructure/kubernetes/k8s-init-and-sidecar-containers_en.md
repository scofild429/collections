---
title: "III-C-07 Init and Sidecars"
permalink: notes/kubernetes_and_docker/k8s_init_and_sidecar_containers_en
---

[[k8s-init-and-sidecar-containers_zh|III-C-07 中文版]] · [[infrastructure/kubernetes/index|III-C Kubernetes]] · [[kubernetes-and-docker-overview_en|III-C-01 Kubernetes and Docker Overview]]

A Pod can hold more than one container. This page covers the common ways to use that: **init containers**, which run and finish before your app starts (for example, to wait until a database is up), and helper containers that run next to your app (**sidecars**, **ambassadors** and **adapters**). How the Pod as a whole starts, stops and restarts is in [[k8s-pod-lifecycle-and-probes_en|III-C-06 Pod Lifecycle, Restarts and Probes]].

## 1. Startup order

```mermaid
flowchart LR
  I1["Init container 1"] -->|"exits 0"| I2["Init container 2"]
  I2 -->|"exits 0"| APP["Application containers<br/>+ traditional sidecars<br/>start together"]
  NS["Native sidecar<br/>(init container with restartPolicy: Always)"] -.->|"started before, keeps running"| APP
```

## 2. Init containers

Ordinary init containers run one after another, and each must finish successfully before the app containers start.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: init-demo
spec:
  initContainers:
    - name: check-api
      image: curlimages/curl:latest
      command:
        - sh
        - -c
        - |
          until curl -fsS --max-time 5 https://kubernetes.io/ >/dev/null; do
            echo 'Waiting for endpoint...'
            sleep 5
          done
  containers:
    - name: main-app
      image: nginx:alpine
```

This example just waits until a web address answers over HTTPS; it doesn't check the cluster's own Kubernetes API. Replace it with a check for whatever your app actually depends on.

## 3. Sidecars, ambassadors and adapters

| Pattern | Role |
|---|---|
| Sidecar | Runs next to the main app and helps it (for example, ships its logs) |
| Ambassador | Talks to the outside world on the app's behalf, like a go-between |
| Adapter | Converts the app's data or output into another format |

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sidecar-health-demo
spec:
  containers:
    - name: main-app
      image: nginx:alpine
      ports:
        - containerPort: 80
    - name: health-logger
      image: curlimages/curl:latest
      command:
        - sh
        - -c
        - |
          while true; do
            if curl -fsS --max-time 3 http://localhost:80/ >/dev/null; then
              echo 'Main app is reachable'
            else
              echo 'Main app is unreachable'
            fi
            sleep 5
          done
```

- Containers in a Pod share one network, so `localhost` reaches the main container.
- This loop only logs whether the app answers. It doesn't replace readiness or liveness probes ([[k8s-pod-lifecycle-and-probes_en#5. Health probes|III-C-06 Lifecycle §5]]).
- Traditional sidecars are listed under `containers`. Newer **native sidecars** are listed under `initContainers` with `restartPolicy: Always` on the container. They start before the app and stop after it. See [sidecar containers](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/).
