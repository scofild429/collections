---
title: "III.C.07 Kubernetes Init Containers and Sidecars"
permalink: notes/kubernetes_and_docker/k8s_init_and_sidecar_containers_en
---

[[k8s-init-and-sidecar-containers_zh|III.C.07 中文版]] · [[infrastructure/containers/kubernetes/index|III.C.00 Kubernetes]] · [[kubernetes-and-docker-overview_en|III.C.01 Kubernetes and Docker Overview]]

Patterns for putting more than one container in a Pod: init containers that run first, and helpers (sidecars, ambassadors, adapters) that run alongside the application. How the Pod as a whole starts, stops and restarts is in [[k8s-pod-lifecycle-and-probes_en|III.C.06 Pod Lifecycle, Restarts and Probes]].

## 1. Startup order

```mermaid
flowchart LR
  I1["Init container 1"] -->|"exits 0"| I2["Init container 2"]
  I2 -->|"exits 0"| APP["Application containers<br/>+ traditional sidecars<br/>start together"]
  NS["Native sidecar<br/>(init container with restartPolicy: Always)"] -.->|"started before, keeps running"| APP
```

## 2. Init containers

Regular init containers run sequentially and must finish successfully before application containers start.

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

This demonstrates waiting for an HTTPS endpoint, not checking the cluster's Kubernetes API. Replace it with the actual dependency check.

## 3. Sidecars, ambassadors and adapters

| Pattern | Role |
|---|---|
| Sidecar | Runs alongside the main application |
| Ambassador | Handles communication on the application's behalf |
| Adapter | Transforms data or output into another format |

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

- Containers share the Pod network, so `localhost` reaches the main container.
- This loop logs reachability; it does not replace readiness or liveness probes ([[k8s-pod-lifecycle-and-probes_en#5. Health probes|III.C.06 Lifecycle §5]]).
- Traditional sidecars use `containers`; **native sidecars** use `initContainers` with container-level `restartPolicy: Always` and have specialized startup/shutdown ordering. See [sidecar containers](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/).
