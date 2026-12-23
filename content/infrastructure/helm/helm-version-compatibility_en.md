---
title: "III-D-03 Helm Versions"
permalink: infra/helm/helm_version_compatibility_en
---

[[helm-version-compatibility_zh|III-D-03 中文版]] · [[infrastructure/helm/index|III-D Helm]] · [[helm-overview_en|III-D-01 Helm Overview]]

Before installing anything, check two things: that you're talking to the right cluster, and that the versions of Kubernetes, kubectl, Helm, the chart and the app work together. They're separate numbers. They don't have to be the same, but they do have to *fit*, like a plug and a socket. This note covers steps ① and ② and the "Which number is which" box of the workflow poster.

![III-D-02 Helm workflow poster: steps ① and ② and the box "Which number is which"](helm-workflow-a3.svg)

## 1. Check what you are talking to

```bash
kubectl config current-context     # which cluster/user/namespace am I about to change?
kubectl version                    # Client Version (kubectl) and Server Version (API server)
helm version                       # Helm CLI version (+ the Kubernetes client version it was built with)
```

- The Kubernetes **Server Version** is the version of the cluster's API server. Use it for every check below.
- Make sure your current context points to the cluster you mean. In scripts, name it every time with `--kube-context NAME` or `--kubeconfig` (Helm) or `--context NAME` (kubectl), instead of trusting whatever context happens to be current.
- Helm and kubectl are two separate programs that talk to the API server. They read the same kubeconfig file, but Helm doesn't need kubectl installed.
- Without `-n`, Helm uses the namespace of your current context (often `default`).

## 2. Which number is which

The poster's "#" box, with the example values used throughout these notes:

| Number | Example | Where you see it |
|---|---|---|
| Kubernetes | `1.35.x` | `kubectl version` → Server |
| kubectl | `1.35.x` | ±1 minor of the server |
| Helm CLI | `4.1.0` | `helm version` |
| Chart | `4.4.3` | `--version`, `Chart.yaml` |
| App | `5.5.3` | `appVersion` (informational) |
| Hub image | `k8s-hub:4.4.3` | the effective values decide what really runs |
| Chart API | `v2` | chart format |
| Revision | `1, 2, 3 …` | `helm history`, Secret `…vN` |

The meaning of each term is in the [[helm-overview_en#3. Terminology|III-D-01 terminology table]].

## 3. Compatibility rules

| Relationship | Compatibility rule |
|---|---|
| kubectl ↔ Kubernetes | Officially, kubectl may be **one minor version older or newer** than `kube-apiserver`. In clusters with several API servers on different versions, the range gets narrower. Best to use the same minor version. |
| Helm ↔ Kubernetes | Helm works with the Kubernetes version it was built for **and the three before it** (`n-3`). It makes no promises about newer ones. |
| Helm ↔ chart | Helm has to understand the chart's format (`apiVersion: v2` works with Helm 3 and 4) and any template functions the chart uses. Charts have no official "needs at least Helm X" field, so read the chart's documentation. |
| Chart ↔ Kubernetes | Helm **refuses** to continue if the cluster doesn't satisfy `kubeVersion` in `Chart.yaml`, on install, upgrade and template. The kinds of Kubernetes object the templates use must also exist in your cluster. |
| Chart ↔ application | The chart's default values fix which container images run. Several chart versions can contain the same app version. |
| Configuration ↔ chart | The allowed settings, defaults and schema change between chart versions. Read the list of changes and the upgrade notes, and check your values again ([[helm-values-and-rendering_en#4. Schema validation\|III-D-05 schema validation]]). |

Don't use Helm with a Kubernetes *newer* than the one it was built for. The official table lists these ranges:

| Helm | Kubernetes |
|---|---|
| **4.3.x** | 1.37–1.34 |
| **4.2.x** | 1.36–1.33 |
| **4.1.x** | 1.35–1.32 |
| **4.0.x** | 1.34–1.31 |
| 3.22.x | 1.37–1.34 |
| 3.20.x | 1.35–1.32 |

Helm 3 is at the end of its support, so check where it stands before choosing it for anything new.

This is how versions that work together line up, with JupyterHub as the example:

```mermaid
flowchart LR
    K["Kubernetes API server 1.35.x"] --- KC["kubectl 1.34–1.36"]
    K --- H["Helm 4.1.x / 4.2.x / 4.3.x"]
    K --- C["chart 4.4.3: kubeVersion >=1.28.0-0"]
    H --- C
    C --- A["JupyterHub 5.5.3 (appVersion)"]
```

## 4. Worked example

Kubernetes `1.35.x` works with kubectl `1.34.x`, `1.35.x` and `1.36.x`, and with Helm `4.1.x`, `4.2.x` and `4.3.x`. Helm 4.1 was built for 1.35, and 4.2 and 4.3 still include 1.35 in their `n-3` range. Helm `4.0.x` was built for 1.34, so 1.35 is *newer* than it supports.

## 5. Real chart metadata

`helm show chart jupyterhub/jupyterhub --version 4.4.3`, abridged:

```yaml
apiVersion: v2
name: jupyterhub
version: 4.4.3
appVersion: 5.5.3
kubeVersion: '>=1.28.0-0'
annotations:
  artifacthub.io/images: |
    - image: quay.io/jupyterhub/k8s-hub:4.4.3          # tagged with the CHART version
    - image: quay.io/jupyterhub/configurable-http-proxy:5.2.0
    - image: registry.k8s.io/kube-scheduler:v1.30.14   # used by the user-scheduler
    - image: traefik:v3.6.12
```

What the four fields mean:

- **`version`** is the package version that `--version` picks.
- **`appVersion`** is just for information. It does **not** choose an image. What actually runs is decided by the templates and the image settings in the final values. Here, the hub image tag is `4.4.3` (the chart version), and that image contains JupyterHub 5.5.3. The chart even brings its own `kube-scheduler` image (v1.30.14) for the user-scheduler. The chart's authors chose that version, not your cluster.
- **`kubeVersion`** is a requirement that Helm **checks and enforces**. For example, `helm template … --kube-version 1.27.9` fails with:
  `Error: chart requires kubeVersion: >=1.28.0-0 which is incompatible with Kubernetes v1.27.9`.
  The `-0` at the end lets versions with extra labels, such as `v1.30.2-gke.1587003` from cloud providers, count as matching; the usual version rules (semver) would otherwise leave them out. The requirement only sets a minimum, so it does **not** promise that future Kubernetes versions will work.
- **`apiVersion: v2`** is the chart format, which Helm 3 and 4 can both read.

## 6. Chart version is not application version

Real data from the repository (`helm search repo jupyterhub/jupyterhub --versions`) shows the two numbers move separately:

| Chart version | appVersion (JupyterHub) |
|---|---|
| 4.0.0 | 5.2.1 |
| 4.1.0 | 5.2.1 ← same application, new chart |
| 4.2.0 | 5.3.0 |
| 4.3.0 | 5.4.0 |
| 4.4.3 | 5.5.3 |
| 4.4.5 | 5.5.5 (latest in the index on 2026-11-27) |

The **release revision** is a third counter, unrelated to both. It counts the changes *you* make to *your* installation ([[helm-history-rollback-and-uninstall_en#2. Revision history|III-D-08 revision history]]).

References: [Helm version skew](https://helm.sh/docs/topics/version_skew/), [Kubernetes version skew policy](https://kubernetes.io/releases/version-skew-policy/).
