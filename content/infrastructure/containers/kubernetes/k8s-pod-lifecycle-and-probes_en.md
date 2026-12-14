---
title: "III.C.06 Kubernetes Pod Lifecycle, Restarts and Probes"
permalink: notes/kubernetes_and_docker/k8s_pod_lifecycle_and_probes_en
---

[[k8s-pod-lifecycle-and-probes_zh|III.C.06 中文版]] · [[infrastructure/containers/kubernetes/index|III.C.00 Kubernetes]] · [[kubernetes-and-docker-overview_en|III.C.01 Kubernetes and Docker Overview]]

What state a Pod is in and how to debug it, how it shuts down, when its containers are restarted or their images pulled again, and how health probes decide readiness and restarts. The everyday Pod commands are in [[k8s-contexts-namespaces-and-pods_en#2. Pod commands|III.C.02 Contexts and Pods §2]]; multi-container ordering is in [[k8s-init-and-sidecar-containers_en|III.C.07 Init Containers and Sidecars]].

## 1. Pod phases and debugging

| Thing you see | What it is |
|---|---|
| `Pending`, `Running`, `Succeeded`, `Failed`, `Unknown` | Pod **phases**. `Running` does not imply readiness. |
| `CrashLoopBackOff`, `ImagePullBackOff` | Displayed waiting/backoff **reasons** of a container |
| `OOMKilled` | A container **termination reason** (memory limit, see [[k8s-resources-and-autoscaling_en#1. Requests and limits\|III.C.09 Resources §1]]), not a Pod phase |

Start with `kubectl describe pod`, container logs, and `kubectl logs --previous`. The [Pod lifecycle reference](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) describes the distinction between Pod phase and container state.

## 2. Termination and grace period

The default termination grace period is 30 seconds. The kubelet normally requests graceful shutdown, then forcibly stops remaining processes after the grace period. Lifecycle hooks consume time within that period.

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

Force deletion does not guarantee the process has stopped on its node.

## 3. Restart policies

| Pod restart policy | Container behavior |
|---|---|
| `Always` | Restart after any exit; default and required for ordinary Deployment Pods |
| `OnFailure` | Restart after a nonzero exit |
| `Never` | Do not restart the terminated container |

- Jobs allow `OnFailure` or `Never`. With `Never`, the Job controller may still create replacement Pods.
- A standalone Pod can use any of the three.
- Native sidecars and newer per-container restart features are exceptions to a purely Pod-wide model.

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
| `Always` | Resolve the image reference at each start; cached content can still be reused |
| `IfNotPresent` | Pull only if the image is absent locally |
| `Never` | Use local content only; fail if unavailable |

When omitted, `:latest` or no tag defaults to `Always`; another tag or a digest defaults to `IfNotPresent`. The default is set at object creation and does not automatically change when the image reference changes. See [container images](https://kubernetes.io/docs/concepts/containers/images/). How image names and tags are formed is in [[docker-images-and-dockerfiles_en#1. Image names|III.B.01 Docker Images §1]].

## 5. Health probes

The kubelet performs probes for individual containers.

| Probe | Failure response |
|---|---|
| Readiness | Marks the container unready; the Pod normally stops receiving Service traffic |
| Liveness | Triggers container termination and restart according to its restart policy |
| Startup | Gates readiness/liveness until startup succeeds; repeated failure triggers termination |

```mermaid
flowchart LR
  ST["Startup probe"] -->|"succeeds"| BOTH["Readiness and liveness probes begin"]
  ST -->|"fails failureThreshold times"| KILL["Container killed,<br/>restart per policy"]
  BOTH --> R{"Readiness fails?"}
  R -->|yes| UN["Removed from Service endpoints<br/>(no restart)"]
  BOTH --> L{"Liveness fails?"}
  L -->|yes| KILL
```

Probe handlers include HTTP, TCP, exec commands, and gRPC. Readiness failure does not itself restart a container. See [probe configuration](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

Container fragment for NGINX:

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
