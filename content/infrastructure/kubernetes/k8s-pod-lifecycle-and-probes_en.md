---
title: "III-C-06 Pod Lifecycle"
permalink: notes/kubernetes_and_docker/k8s_pod_lifecycle_and_probes_en
---

[[k8s-pod-lifecycle-and-probes_zh|III-C-06 中文版]] · [[infrastructure/kubernetes/index|III-C Kubernetes]] · [[kubernetes-and-docker-overview_en|III-C-01 Kubernetes and Docker Overview]]

This page answers the questions you ask when a Pod misbehaves. What state is it in, and how do you find out why? How does it shut down? When are its containers restarted, and when is the image downloaded again? And how do **health probes** (regular checks on a container) decide whether it gets traffic or gets restarted? The everyday Pod commands are in [[k8s-contexts-namespaces-and-pods_en#2. Pod commands|III-C-02 Contexts and Pods §2]]; multi-container ordering is in [[k8s-init-and-sidecar-containers_en|III-C-07 Init Containers and Sidecars]].

## 1. Pod phases and debugging

| Thing you see | What it is |
|---|---|
| `Pending`, `Running`, `Succeeded`, `Failed`, `Unknown` | The Pod's **phase**, its overall state. `Running` doesn't mean it's ready for traffic. |
| `CrashLoopBackOff`, `ImagePullBackOff` | The **reason** a container is waiting: it keeps crashing, or its image can't be downloaded, so Kubernetes waits longer and longer between tries |
| `OOMKilled` | The **reason a container was stopped**: it went over its memory limit (see [[k8s-resources-and-autoscaling_en#1. Requests and limits\|III-C-09 Resources §1]]), not a Pod phase |

When something's wrong, start with `kubectl describe pod`, the container logs and `kubectl logs --previous` (the logs of the run that crashed). The [Pod lifecycle reference](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) explains how a Pod's phase differs from each container's state.

## 2. Termination and grace period

When a Pod is deleted, the **kubelet** (the Kubernetes agent on each machine) first asks its programs politely to stop. After the **grace period**, 30 seconds by default, it kills whatever is still running. Any shutdown hooks you set up have to finish within that same time.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: nginx-graceful
spec:
  terminationGracePeriodSeconds: 30
  containers:
    - name: nginx
      image: nginx:alpine
```

```bash
kubectl delete pod nginx-graceful
# Force deletion removes the API object without waiting for shutdown confirmation.
kubectl delete pod mypod --force --grace-period=0
```

Force-deleting removes the Pod from the list, but doesn't promise the program has actually stopped on its machine.

## 3. Restart policies

| Pod restart policy | Container behavior |
|---|---|
| `Always` | Restart whenever it stops; the default, and required for ordinary Deployment Pods |
| `OnFailure` | Restart only if it stopped with an error (a nonzero exit code) |
| `Never` | Never restart a container that stopped |

- Jobs allow `OnFailure` or `Never`. With `Never`, the Job may still start a new Pod in its place.
- A Pod on its own can use any of the three.
- Native sidecars and newer per-container restart settings are exceptions to the rule that one policy covers the whole Pod.

See [Pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/).

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: batch-job-example
spec:
  backoffLimit: 3
  template:
    spec:
      restartPolicy: OnFailure
      containers:
        - name: processor
          image: busybox:stable
          command: [sh, -c, "echo Processing complete"]
```

## 4. Image pull policies

| Policy | Behavior |
|---|---|
| `Always` | Check with the registry at every start which image the name points to; parts already downloaded can still be reused |
| `IfNotPresent` | Download only if the image isn't already on the machine |
| `Never` | Only use what's already on the machine; fail if it isn't there |

If you don't set it, a `:latest` tag or no tag means `Always`, and any other tag or a digest means `IfNotPresent`. That default is fixed when the object is created; it doesn't change by itself if you later change the image name. See [container images](https://kubernetes.io/docs/concepts/containers/images/). How image names and tags are formed is in [[docker-images-and-dockerfiles_en#1. Image names|III-B-02 Docker Images §1]].

## 5. Health probes

The kubelet runs probes on each container separately. There are three kinds:

| Probe | Failure response |
|---|---|
| Readiness ("can you take visitors?") | Marks the container not ready; the Pod normally stops getting traffic from its Service |
| Liveness ("are you still alive?") | Stops the container and restarts it, following the restart policy |
| Startup ("have you finished starting?") | Holds off the other two probes until the app has started; if it keeps failing, the container is stopped |

```mermaid
flowchart LR
  ST["Startup probe"] -->|"succeeds"| BOTH["Readiness and liveness probes begin"]
  ST -->|"fails failureThreshold times"| KILL["Container killed,<br/>restart per policy"]
  BOTH --> R{"Readiness fails?"}
  R -->|yes| UN["Removed from Service endpoints<br/>(no restart)"]
  BOTH --> L{"Liveness fails?"}
  L -->|yes| KILL
```

A probe can make a web request (HTTP), open a connection (TCP), run a command inside the container (exec) or make a gRPC call. A failing readiness probe never restarts a container by itself. See [probe configuration](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

Part of a container definition for NGINX:

```yaml
ports:
  - name: http
    containerPort: 80
startupProbe:
  httpGet:
    path: /
    port: http
  periodSeconds: 5
  failureThreshold: 30
readinessProbe:
  httpGet:
    path: /
    port: http
  periodSeconds: 5
livenessProbe:
  httpGet:
    path: /
    port: http
  periodSeconds: 10
```
