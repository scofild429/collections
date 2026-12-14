---
title: "III.D.03 Helm Version Compatibility"
permalink: infra/helm/helm_version_compatibility_en
---

[[helm-version-compatibility_zh|III.D.03 中文版]] · [[infrastructure/containers/helm/index|III.D.00 Helm]] · [[helm-overview_en|III.D.01 Helm Overview]]

Before installing anything, make sure you are talking to the right cluster and that the versions of Kubernetes, kubectl, Helm, the chart and the application fit together. They are independent numbers that must be *compatible*, not identical. This note covers steps ① and ② and the "Which number is which" box of the workflow poster.

![III.D.02 Helm workflow poster: steps ① and ② and the box "Which number is which"](helm-workflow-a3.svg)

## 1. Check what you are talking to

```bash
kubectl config current-context     # which cluster/user/namespace am I about to change?
kubectl version                    # Client Version (kubectl) and Server Version (API server)
helm version                       # Helm CLI version (+ the Kubernetes client version it was built with)
```

- The Kubernetes **Server Version** is the API-server version. Use it for every compatibility check below.
- Make sure the current context points to the intended cluster. In scripts, pin it explicitly with `--kube-context NAME` or `--kubeconfig` (Helm) or `--context NAME` (kubectl) instead of relying on whatever context is current.
- Helm and kubectl are independent clients of the API server; they read the same kubeconfig, but Helm does not need the kubectl binary.
- Without `-n`, Helm uses the namespace of the current context (often `default`).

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

The meaning of each term is in the [[helm-overview_en#3. Terminology|III.D.01 terminology table]].

## 3. Compatibility rules

| Relationship | Compatibility rule |
|---|---|
| kubectl ↔ Kubernetes | Per the official policy, kubectl is supported within **one minor version (older or newer)** of `kube-apiserver`. In HA clusters with mixed API-server versions, the supported range narrows. Prefer the same minor version. |
| Helm ↔ Kubernetes | Helm is compatible with the Kubernetes version it was compiled against **and the three before it** (`n-3`). Helm does not guarantee forward compatibility, so do not use it against a *newer* Kubernetes than it was compiled for. Official rows: **4.3.x → 1.37–1.34, 4.2.x → 1.36–1.33, 4.1.x → 1.35–1.32, 4.0.x → 1.34–1.31**. For comparison, Helm 3: 3.22.x → 1.37–1.34, 3.20.x → 1.35–1.32. Helm 3 is at the end of its support window, so check its status before choosing it for new work. |
| Helm ↔ chart | The Helm client must understand the chart format (`apiVersion: v2` works with Helm 3 and 4) and any template functions the chart uses. Charts have no formal "minimum Helm" field, so read the chart docs. |
| Chart ↔ Kubernetes | `kubeVersion` in `Chart.yaml` is **enforced** by Helm at install, upgrade and template time. The Kubernetes APIs used by the templates must also exist in your cluster. |
| Chart ↔ application | The chart's default values pin the container images. Several chart versions can ship the same application version. |
| Configuration ↔ chart | Supported keys, defaults and the schema change between chart versions. Read the changelog and upgrade notes, and re-validate your values ([[helm-values-and-rendering_en#4. Schema validation\|III.D.05 schema validation]]). |

```mermaid
flowchart LR
    K["Kubernetes API server 1.35.x"] --- KC["kubectl 1.34–1.36"]
    K --- H["Helm 4.1.x / 4.2.x / 4.3.x"]
    K --- C["chart 4.4.3: kubeVersion >=1.28.0-0"]
    H --- C
    C --- A["JupyterHub 5.5.3 (appVersion)"]
```

## 4. Worked example

Kubernetes `1.35.x` supports kubectl `1.34.x`, `1.35.x` and `1.36.x`, and Helm `4.1.x`, `4.2.x` and `4.3.x`. Helm 4.1 is compiled for 1.35, and 4.2/4.3 cover 1.35 in their `n-3` window. Helm `4.0.x` is compiled for 1.34, so 1.35 is *newer* than it supports.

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

- **`version`** is the package version that `--version` selects.
- **`appVersion`** is informational metadata. It does **not** choose an image. What actually runs is decided by the templates and the image settings in the effective values. Here, the hub image tag is `4.4.3` (the chart version), and that image contains JupyterHub 5.5.3. The chart even ships its own `kube-scheduler` image (v1.30.14) for the user-scheduler. That version is chosen by the chart authors, not by your cluster.
- **`kubeVersion`** is a constraint that Helm **checks and enforces**. For example, `helm template … --kube-version 1.27.9` fails with:
  `Error: chart requires kubeVersion: >=1.28.0-0 which is incompatible with Kubernetes v1.27.9`.
  The `-0` suffix allows pre-release and vendor build strings such as `v1.30.2-gke.1587003` to satisfy the constraint; semver would otherwise exclude them. This constraint has only a lower bound, so it does **not** promise that future Kubernetes versions will work.
- **`apiVersion: v2`** is the chart format, readable by Helm 3 and 4.

## 6. Chart version is not application version

Real data from the repository (`helm search repo jupyterhub/jupyterhub --versions`):

| Chart version | appVersion (JupyterHub) |
|---|---|
| 4.0.0 | 5.2.1 |
| 4.1.0 | 5.2.1 ← same application, new chart |
| 4.2.0 | 5.3.0 |
| 4.3.0 | 5.4.0 |
| 4.4.3 | 5.5.3 |
| 4.4.5 | 5.5.5 (latest in the index on 2026-11-27) |

The **release revision** is a third, unrelated counter. It counts the changes *you* make to *your* installation ([[helm-history-rollback-and-uninstall_en#2. Revision history|III.D.08 revision history]]).

References: [Helm version skew](https://helm.sh/docs/topics/version_skew/), [Kubernetes version skew policy](https://kubernetes.io/releases/version-skew-policy/).
