---
title: "Helm Overview"
---

# Helm Overview

中文版：[[Helm_Overview_ZH]]

Helm is the package manager for Kubernetes. These notes explain charts, repositories, values and releases, using JupyterHub ([Zero to JupyterHub](https://z2jh.jupyter.org), "z2jh") as the running example: chart `jupyterhub/jupyterhub` 4.4.3, release `jhub-prod` in namespace `jupyter-prod`. This overview gives the big picture, the vocabulary, a map of the workflow poster, the command reference and how the material was checked; each step has its own note. The Kubernetes objects that a chart renders (Pods, Deployments, Services, volumes) are explained in the [[Kubernetes_and_Docker_Overview_EN|Kubernetes and Docker notes]].

![Helm workflow (A3): from chart repository to a running Kubernetes release](helm-workflow-a3.svg)

## 1. What Helm does

Helm does four things:

1. Fetches application packages (**charts**) from a repository.
2. Merges the chart's default values with your configuration.
3. Renders the templates into Kubernetes manifests and sends them to the Kubernetes API server.
4. Stores a **release record** in the cluster so the installation can be upgraded, inspected, rolled back and uninstalled later.

An installed instance of a chart is called a **Helm release**.

```text
Remote chart repository (https://hub.jupyter.org/helm-chart/)
  ├── index.yaml                      ← list of charts and versions
  └── chart jupyterhub
      ├── 4.2.0  (JupyterHub 5.3.0)
      └── 4.4.3  (JupyterHub 5.5.3)
                  │  helm repo add / update  (downloads index.yaml into a local cache)
                  ▼
Your workstation: Helm CLI + kubeconfig + config-prod.yaml
   selected chart version  +  your values
                  │  merge → validate → render templates
                  ▼
        Rendered Kubernetes manifests
                  │  HTTPS (kubeconfig credentials)
                  ▼
        Kubernetes API server  ◄──── kubectl (independent client)
                  │
        Kubernetes cluster
        ├── namespace jupyter-prod:  release jhub-prod  (+ release Secrets sh.helm.release.v1.jhub-prod.vN)
        └── namespace jupyter-test:  release jhub-test
```

Helm and kubectl are **independent clients** of the Kubernetes API. They usually read the same kubeconfig (`$KUBECONFIG` or `~/.kube/config`; contexts are explained in [[K8s_Contexts_Namespaces_and_Pods_EN#1. Contexts and namespaces|Contexts and Namespaces]]), but Helm does not need the `kubectl` executable; it has its own Kubernetes client library. Helm can run on a laptop, an admin node or a CI/automation host, as long as that machine has network access and RBAC permissions for the target cluster.

Helm has **no server-side component** (Helm 2's "Tiller" is gone). All logic runs in the CLI, and all state lives in the cluster as release Secrets.

## 2. The workflow poster

The poster reads left → right, top → bottom. Steps 1–6 prepare on your workstation (nothing is installed in the cluster yet), step 7 deploys, steps 8–10 operate. Its colours: blue = your workstation (Helm CLI), orange = chart repository (remote), green = Kubernetes cluster, purple = Helm release record, dashed = not managed by Helm, red = failure path.

| Poster step | What it shows | Explained in |
|---|---|---|
| ① Target the right cluster | `kubectl config current-context`, `kubectl version`, `helm version` | [[Helm_Version_Compatibility_EN#1. Check what you are talking to\|Version Compatibility]] |
| ② Check compatibility | kubectl, Helm, chart and Kubernetes rules | [[Helm_Version_Compatibility_EN#3. Compatibility rules\|Version Compatibility]] |
| ③ Register the repository | `helm repo add`, alias vs URL | [[Helm_Repositories_and_Charts_EN#3. Register and refresh a repository\|Repositories and Charts]] |
| ④ Find and inspect a version | `helm search repo`, `helm show`, `helm pull` | [[Helm_Repositories_and_Charts_EN#5. Find chart versions\|Repositories and Charts]] |
| ⑤ Write only your overrides | `config-prod.yaml`, values precedence | [[Helm_Values_and_Rendering_EN#2. Values precedence\|Values and Rendering]] |
| ⑥ Render and dry-run | `helm template`, `--dry-run=server` | [[Helm_Values_and_Rendering_EN#6. Render offline with helm template\|Values and Rendering]] |
| ⑦ and ⓐ–ⓗ `helm upgrade --install` | install vs upgrade path, what Helm does | [[Helm_Install_and_Upgrade_EN\|Install and Upgrade]] |
| Kubernetes cluster | Helm-managed objects, release Secrets, cluster-scoped objects | [[Helm_Release_Identity_and_Storage_EN\|Release Identity and Storage]] |
| ⑧ Verify | `helm list`, `helm status`, `kubectl get` | [[Helm_Install_and_Upgrade_EN#5. Verify the installation\|Install and Upgrade]] |
| ⑨ Upgrade, history and rollback | revisions 1–5 | [[Helm_History_Rollback_and_Uninstall_EN\|History, Rollback and Uninstall]] |
| ⑩ Uninstall | what is deleted, what is kept | [[Helm_History_Rollback_and_Uninstall_EN#6. Uninstall\|History, Rollback and Uninstall]] |
| # Which number is which | Kubernetes, kubectl, Helm, chart, app, image, chart API, revision | [[Helm_Version_Compatibility_EN#2. Which number is which\|Version Compatibility]] |

## 3. Terminology

| Concept | Example | Meaning |
|---|---|---|
| Kubernetes | `1.35.0` | Platform that runs and manages containerised workloads. Its version is the API server version. |
| kubectl | `1.35.x` | CLI for directly managing Kubernetes resources |
| Helm | `4.1.0` | Package manager and release-management CLI |
| kubeconfig context | `prod-cluster` | Which cluster, user and default namespace a client talks to |
| Repository URL | `https://hub.jupyter.org/helm-chart/` | Remote location that serves `index.yaml` and chart packages |
| Repository alias | `jupyterhub` | Local name you choose with `helm repo add` |
| Chart name | `jupyterhub` | Package name defined by the chart author (`name:` in `Chart.yaml`) |
| Chart reference | `jupyterhub/jupyterhub` | `ALIAS/CHART`, how commands point to a chart in a registered repository |
| Chart version | `4.4.3` | Version of the deployment package (`version:` in `Chart.yaml`), selected with `--version` |
| Application version | `5.5.3` | Version of the application the chart claims to ship (`appVersion:`; informational) |
| Chart API version | `v2` | Chart format (`apiVersion:` in `Chart.yaml`); not a Kubernetes API version or the Helm CLI version |
| Values | `values.yaml`, `config-prod.yaml` | Configuration fed into templates: chart defaults plus your overrides |
| Release name | `jhub-prod` | Identifier of one installed chart instance (`.Release.Name`) |
| Namespace | `jupyter-prod` | Kubernetes namespace that holds the release record and the namespaced resources |
| Release revision | `1`, `2`, `3` | Sequence number of one change to that release (install, upgrade or rollback) |
| Revision status | `deployed`, `superseded`, `failed`, `pending-upgrade` | State of a revision; exactly one revision is normally `deployed` |
| Values file | `config-prod.yaml` | Your deployment-specific configuration (overrides only) |

**A Helm release is not a version of Helm, nor a version of a chart.** It is one *installation* managed by Helm, identified by *(cluster, namespace, release name)* ([[Helm_Release_Identity_and_Storage_EN#1. What identifies a release|release identity]]).

## 4. Reading order

1. [[Helm_Version_Compatibility_EN|Version Compatibility]]: target the right cluster and pick versions that work together (steps 1–2).
2. [[Helm_Repositories_and_Charts_EN|Repositories and Charts]]: where charts come from and what is inside one (steps 3–4).
3. [[Helm_Values_and_Rendering_EN|Values and Rendering]]: your configuration, and checking it before anything is installed (steps 5–6).
4. [[Helm_Release_Identity_and_Storage_EN|Release Identity and Storage]]: what a release is, how it is named and where Helm keeps it.
5. [[Helm_Install_and_Upgrade_EN|Install and Upgrade]]: `helm upgrade --install`, every argument and every internal step (steps 7–8).
6. [[Helm_History_Rollback_and_Uninstall_EN|History, Rollback and Uninstall]]: operating a release afterwards (steps 9–10).
7. [[Helm_Automation_with_Ansible_EN|Automation with Ansible]]: pinning all of the above in a playbook.

A smaller worked example (Milvus on a local kind cluster) is in [[K8s_Milvus_on_kind_with_Helm_EN|Milvus on kind with Helm]]. Ansible itself, the tool behind the last note, is explained in the [[Ansible_Overview_EN|Ansible notes]].

## 5. Command reference

| Command | Purpose | Explained in |
|---|---|---|
| `helm version` | Show the Helm CLI version (and the Kubernetes client version it was built with) | [[Helm_Version_Compatibility_EN\|Versions]] |
| `kubectl version` | Show kubectl (Client) and Kubernetes API-server (Server) versions | [[Helm_Version_Compatibility_EN\|Versions]] |
| `kubectl config current-context` | Show which cluster/user/namespace commands will target | [[Helm_Version_Compatibility_EN\|Versions]] |
| `helm repo add ALIAS URL` | Register a traditional chart repository and download its index | [[Helm_Repositories_and_Charts_EN\|Charts]] |
| `helm repo list` | List registered repositories | [[Helm_Repositories_and_Charts_EN\|Charts]] |
| `helm repo update [ALIAS]` | Refresh the cached repository indexes | [[Helm_Repositories_and_Charts_EN\|Charts]] |
| `helm repo remove ALIAS` | Unregister a repository (does not affect installed releases) | [[Helm_Repositories_and_Charts_EN\|Charts]] |
| `helm search repo KEYWORD` | Search charts in the cached indexes | [[Helm_Repositories_and_Charts_EN\|Charts]] |
| `helm search repo ALIAS/CHART --versions` | List all available chart versions (add `--devel` for pre-releases) | [[Helm_Repositories_and_Charts_EN\|Charts]] |
| `helm show chart CHART --version V` | Show `Chart.yaml` metadata | [[Helm_Repositories_and_Charts_EN\|Charts]] |
| `helm show values CHART --version V` | Show the default values | [[Helm_Repositories_and_Charts_EN\|Charts]] |
| `helm show readme CHART --version V` | Show the chart README | [[Helm_Repositories_and_Charts_EN\|Charts]] |
| `helm pull CHART --version V --untar` | Download (and unpack) a chart package | [[Helm_Repositories_and_Charts_EN\|Charts]] |
| `helm template RELEASE CHART -n NS --version V -f FILE` | Render manifests locally (no cluster contact) | [[Helm_Values_and_Rendering_EN\|Values]] |
| `helm install RELEASE CHART -n NS` | Create a release (fails if it exists) | [[Helm_Install_and_Upgrade_EN\|Install]] |
| `helm upgrade RELEASE CHART -n NS` | New revision of an existing release | [[Helm_Install_and_Upgrade_EN\|Install]] |
| `helm upgrade --install RELEASE CHART -n NS` | Upgrade, or install if missing (idempotent) | [[Helm_Install_and_Upgrade_EN\|Install]] |
| `helm upgrade --install … --dry-run=server` | Validate with the API server without changing anything | [[Helm_Values_and_Rendering_EN\|Values]] |
| `helm list -A` | List releases across all namespaces of the current cluster | [[Helm_Release_Identity_and_Storage_EN\|Releases]] |
| `helm status RELEASE -n NS` | Show release status and notes | [[Helm_Install_and_Upgrade_EN\|Install]] |
| `helm get values RELEASE -n NS [--all] [--revision N]` | Show user-supplied (or `--all`: computed) values | [[Helm_History_Rollback_and_Uninstall_EN\|History]] |
| `helm get manifest RELEASE -n NS` | Show the manifests Helm applied | [[Helm_History_Rollback_and_Uninstall_EN\|History]] |
| `helm get notes RELEASE -n NS` | Show the rendered NOTES.txt | [[Helm_Install_and_Upgrade_EN\|Install]] |
| `helm get all RELEASE -n NS` | Show values, manifest, hooks and notes together | [[Helm_History_Rollback_and_Uninstall_EN\|History]] |
| `helm history RELEASE -n NS` | Show release revisions and their statuses | [[Helm_History_Rollback_and_Uninstall_EN\|History]] |
| `helm rollback RELEASE [REVISION] -n NS` | Roll back (creates a new revision) | [[Helm_History_Rollback_and_Uninstall_EN\|History]] |
| `helm uninstall RELEASE -n NS [--keep-history]` | Uninstall a release | [[Helm_History_Rollback_and_Uninstall_EN\|History]] |
| `kubectl get secrets -n NS -l owner=helm` | See the release records Helm stores | [[Helm_Release_Identity_and_Storage_EN\|Releases]] |

## 6. Summary

```text
Repository        = collection of available chart packages (index.yaml + .tgz)
Repository alias  = your local nickname for a repository URL
Chart             = application deployment blueprint (templates + default values)
Chart version     = edition of the blueprint            (--version 4.4.3)
App version       = what the blueprint says it ships    (appVersion 5.5.3, informational)
Values            = chart defaults + your overrides     (-f config-prod.yaml)
Helm              = client tool that renders, applies and records the blueprint
Release           = one installed instance of the blueprint in one namespace
Release name      = persistent identifier of that installation  (jhub-prod)
Release revision  = history of changes to that installation      (1, 2, 3 …)
Release record    = Secret sh.helm.release.v1.RELEASE.vREVISION in the release namespace
Kubernetes        = platform where the rendered resources run
kubectl           = independent tool for directly managing Kubernetes resources
```

**Repository → chart → chart version + your values → `helm upgrade --install` → Helm release (revision N) → Kubernetes resources.**

```mermaid
flowchart LR
    R["Repository"] --> C["Chart"] --> V["Chart version + your values"] --> U["helm upgrade --install"] --> REL["Helm release (revision N)"] --> K["Kubernetes resources"]
```

The example version numbers are illustrations. They were all confirmed to exist in the JupyterHub repository on 2026-11-27, and the Helm/Kubernetes pairs match the official skew tables. They are still not a recommendation for your particular cluster. Use the inspection commands to confirm availability and compatibility before installing.

## 7. How this material was checked

Checked on 2026-11-27:

- **Commands and flags:** compared with the help text of the **Helm 4.3.2** CLI (`helm COMMAND --help`). The old Helm 3 flag names were also run to confirm that they still work.
- **Compatibility rules:** compared with the official [Helm version-skew](https://helm.sh/docs/topics/version_skew/) and [Kubernetes version-skew](https://kubernetes.io/releases/version-skew-policy/) pages.
- **Chart facts:** checked against the real chart `jupyterhub/jupyterhub` **4.4.3**. The chart was pulled from `https://hub.jupyter.org/helm-chart/`, unpacked and rendered with `helm template`. This confirmed its metadata, file layout, generated resources, hooks, `kubeVersion` enforcement and values-schema validation.
- **No cluster was contacted.** Behaviour that needs a live API server, such as `--dry-run=server`, an actual install or a rollback, comes from the documentation and is not reproduced here.
- **Version numbers are examples.** Always re-check compatibility for your own cluster.

## 8. References

- [Helm documentation](https://helm.sh/docs/)
- [Using Helm](https://helm.sh/docs/intro/using_helm/)
- [Zero to JupyterHub: Tools](https://z2jh.jupyter.org/en/latest/resources/tools.html)
- [Zero to JupyterHub: Setup](https://z2jh.jupyter.org/en/latest/jupyterhub/installation.html)
- [JupyterHub Helm chart repository](https://hub.jupyter.org/helm-chart/)
