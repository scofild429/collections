---
title: "III-D-01 Helm Overview"
aliases:
  - helm_overview_en
permalink: infra/helm/helm_overview_en
---

[[helm-overview_zh|III-D-01 中文版]] · [[infrastructure/helm/index|III-D Helm]]

Installing a real application on Kubernetes can mean writing dozens of YAML files. **Helm** does for Kubernetes what an app store does for your phone: it fetches a ready-made package, fills in your settings and installs it, and it remembers what it installed so you can update or remove it later. These notes explain charts, repositories, values and releases, using JupyterHub ([Zero to JupyterHub](https://z2jh.jupyter.org), "z2jh") as the example throughout: chart `jupyterhub/jupyterhub` 4.4.3, installed as `jhub-prod` in the namespace `jupyter-prod`. This overview gives the big picture, the vocabulary, a map of the workflow poster, a list of commands and how the material was checked. Each step has its own note. The Kubernetes objects that a chart renders (Pods, Deployments, Services, volumes) are explained in the [[kubernetes-and-docker-overview_en|III-C-01 Kubernetes and Docker notes]].

![III-D-02 Helm workflow (A3): from chart repository to a running Kubernetes release](helm-workflow-a3.svg)

## 1. What Helm does

Helm does four things:

1. Downloads application packages (**charts**) from a repository.
2. Combines the chart's default settings (**values**) with yours.
3. Fills in the chart's templates to produce Kubernetes files, and sends them to the cluster's API server.
4. Saves a **release record** in the cluster, so the installation can later be upgraded, checked, rolled back and removed.

One installed copy of a chart is called a **Helm release**.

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

Helm and kubectl are **two separate programs** that talk to Kubernetes. They usually read the same kubeconfig file (`$KUBECONFIG` or `~/.kube/config`; contexts are explained in [[k8s-contexts-namespaces-and-pods_en#1. Contexts and namespaces|III-C-02 Contexts and Namespaces]]), but Helm doesn't need the `kubectl` program; it has its own built-in way to talk to Kubernetes. Helm can run on a laptop, an admin machine or an automation server, as long as it can reach the cluster over the network and has permission (RBAC) to make changes.

Helm has **nothing running inside the cluster** (Helm 2's "Tiller" is gone). All the work happens in the `helm` program, and everything it needs to remember is stored in the cluster as release Secrets.

## 2. The workflow poster

Read the poster left to right, top to bottom. Steps 1–6 are preparation on your own computer (nothing is installed in the cluster yet), step 7 installs, and steps 8–10 are about looking after it. The colours: blue = your computer (Helm), orange = chart repository (on the internet), green = Kubernetes cluster, purple = Helm's release record, dashed = not managed by Helm, red = what happens on failure.

| Poster step | What it shows | Explained in |
|---|---|---|
| ① Target the right cluster | `kubectl config current-context`, `kubectl version`, `helm version` | [[helm-version-compatibility_en#1. Check what you are talking to\|III-D-03 Version Compatibility]] |
| ② Check compatibility | kubectl, Helm, chart and Kubernetes rules | [[helm-version-compatibility_en#3. Compatibility rules\|III-D-03 Version Compatibility]] |
| ③ Register the repository | `helm repo add`, alias vs URL | [[helm-repositories-and-charts_en#3. Register and refresh a repository\|III-D-04 Repositories and Charts]] |
| ④ Find and inspect a version | `helm search repo`, `helm show`, `helm pull` | [[helm-repositories-and-charts_en#5. Find chart versions\|III-D-04 Repositories and Charts]] |
| ⑤ Write only your overrides | `config-prod.yaml`, values precedence | [[helm-values-and-rendering_en#2. Values precedence\|III-D-05 Values and Rendering]] |
| ⑥ Render and dry-run | `helm template`, `--dry-run=server` | [[helm-values-and-rendering_en#6. Render offline with helm template\|III-D-05 Values and Rendering]] |
| ⑦ and ⓐ–ⓗ `helm upgrade --install` | install vs upgrade path, what Helm does | [[helm-install-and-upgrade_en\|III-D-07 Install and Upgrade]] |
| Kubernetes cluster | Helm-managed objects, release Secrets, cluster-scoped objects | [[helm-release-identity-and-storage_en\|III-D-06 Release Identity and Storage]] |
| ⑧ Verify | `helm list`, `helm status`, `kubectl get` | [[helm-install-and-upgrade_en#5. Verify the installation\|III-D-07 Install and Upgrade]] |
| ⑨ Upgrade, history and rollback | revisions 1–5 | [[helm-history-rollback-and-uninstall_en\|III-D-08 History, Rollback and Uninstall]] |
| ⑩ Uninstall | what is deleted, what is kept | [[helm-history-rollback-and-uninstall_en#6. Uninstall\|III-D-08 History, Rollback and Uninstall]] |
| # Which number is which | Kubernetes, kubectl, Helm, chart, app, image, chart API, revision | [[helm-version-compatibility_en#2. Which number is which\|III-D-03 Version Compatibility]] |

## 3. Terminology

| Concept | Example | Meaning |
|---|---|---|
| Kubernetes | `1.35.0` | The system that runs and looks after containers across many machines. Its version is the API server's version. |
| kubectl | `1.35.x` | The command-line tool for managing Kubernetes objects directly |
| Helm | `4.1.0` | The command-line tool that installs and manages packages (releases) |
| kubeconfig context | `prod-cluster` | Which cluster, user and default namespace a tool talks to |
| Repository URL | `https://hub.jupyter.org/helm-chart/` | The web address that offers `index.yaml` and the chart packages |
| Repository alias | `jupyterhub` | Your own short name for it, chosen with `helm repo add` |
| Chart name | `jupyterhub` | The package name the chart's author chose (`name:` in `Chart.yaml`) |
| Chart reference | `jupyterhub/jupyterhub` | `ALIAS/CHART`: how commands point to a chart in a repository you've added |
| Chart version | `4.4.3` | The version of the package (`version:` in `Chart.yaml`), picked with `--version` |
| Application version | `5.5.3` | The version of the app the chart says it contains (`appVersion:`; for information only) |
| Chart API version | `v2` | The chart format (`apiVersion:` in `Chart.yaml`); not a Kubernetes version or a Helm version |
| Values | `values.yaml`, `config-prod.yaml` | The settings that fill in the templates: chart defaults plus yours |
| Release name | `jhub-prod` | The name of one installed copy of a chart (`.Release.Name`) |
| Namespace | `jupyter-prod` | The Kubernetes namespace that holds the release record and the installed objects |
| Release revision | `1`, `2`, `3` | The number of each change to that release (install, upgrade or rollback) |
| Revision status | `deployed`, `superseded`, `failed`, `pending-upgrade` | The state of a revision; normally exactly one is `deployed` |
| Values file | `config-prod.yaml` | Your own settings for this installation (only what you change) |

**A Helm release is not a version of Helm, and not a version of a chart.** It's one *installation* that Helm looks after, identified by *(cluster, namespace, release name)* ([[helm-release-identity-and-storage_en#1. What identifies a release|III-D-06 release identity]]).

## 4. Reading order

1. [[helm-version-compatibility_en|III-D-03 Version Compatibility]]: point at the right cluster and pick versions that work together (steps 1–2).
2. [[helm-repositories-and-charts_en|III-D-04 Repositories and Charts]]: where charts come from and what's inside one (steps 3–4).
3. [[helm-values-and-rendering_en|III-D-05 Values and Rendering]]: your settings, and checking them before anything is installed (steps 5–6).
4. [[helm-release-identity-and-storage_en|III-D-06 Release Identity and Storage]]: what a release is, how it's named and where Helm keeps its record.
5. [[helm-install-and-upgrade_en|III-D-07 Install and Upgrade]]: `helm upgrade --install`, every part of the command and every step it takes (steps 7–8).
6. [[helm-history-rollback-and-uninstall_en|III-D-08 History, Rollback and Uninstall]]: looking after a release afterwards (steps 9–10).
7. [[helm-automation-with-ansible_en|III-D-09 Automation with Ansible]]: fixing all of the above in an Ansible playbook.

A smaller worked example (Milvus on a local kind cluster) is in [[k8s-milvus-on-kind-with-helm_en|I-E-03 Milvus on kind with Helm]]. Ansible itself, the tool behind the last note, is explained in the [[ansible-overview_en|III-A-01 Ansible notes]].

## 5. Command reference

| Command | Purpose | Explained in |
|---|---|---|
| `helm version` | Show the Helm CLI version (and the Kubernetes client version it was built with) | [[helm-version-compatibility_en\|III-D-03 Versions]] |
| `kubectl version` | Show kubectl (Client) and Kubernetes API-server (Server) versions | [[helm-version-compatibility_en\|III-D-03 Versions]] |
| `kubectl config current-context` | Show which cluster/user/namespace commands will target | [[helm-version-compatibility_en\|III-D-03 Versions]] |
| `helm repo add ALIAS URL` | Register a traditional chart repository and download its index | [[helm-repositories-and-charts_en\|III-D-04 Charts]] |
| `helm repo list` | List registered repositories | [[helm-repositories-and-charts_en\|III-D-04 Charts]] |
| `helm repo update [ALIAS]` | Refresh the cached repository indexes | [[helm-repositories-and-charts_en\|III-D-04 Charts]] |
| `helm repo remove ALIAS` | Unregister a repository (does not affect installed releases) | [[helm-repositories-and-charts_en\|III-D-04 Charts]] |
| `helm search repo KEYWORD` | Search charts in the cached indexes | [[helm-repositories-and-charts_en\|III-D-04 Charts]] |
| `helm search repo ALIAS/CHART --versions` | List all available chart versions (add `--devel` for pre-releases) | [[helm-repositories-and-charts_en\|III-D-04 Charts]] |
| `helm show chart CHART --version V` | Show `Chart.yaml` metadata | [[helm-repositories-and-charts_en\|III-D-04 Charts]] |
| `helm show values CHART --version V` | Show the default values | [[helm-repositories-and-charts_en\|III-D-04 Charts]] |
| `helm show readme CHART --version V` | Show the chart README | [[helm-repositories-and-charts_en\|III-D-04 Charts]] |
| `helm pull CHART --version V --untar` | Download (and unpack) a chart package | [[helm-repositories-and-charts_en\|III-D-04 Charts]] |
| `helm template RELEASE CHART -n NS --version V -f FILE` | Render manifests locally (no cluster contact) | [[helm-values-and-rendering_en\|III-D-05 Values]] |
| `helm install RELEASE CHART -n NS` | Create a release (fails if it exists) | [[helm-install-and-upgrade_en\|III-D-07 Install]] |
| `helm upgrade RELEASE CHART -n NS` | New revision of an existing release | [[helm-install-and-upgrade_en\|III-D-07 Install]] |
| `helm upgrade --install RELEASE CHART -n NS` | Upgrade, or install if missing (idempotent) | [[helm-install-and-upgrade_en\|III-D-07 Install]] |
| `helm upgrade --install … --dry-run=server` | Validate with the API server without changing anything | [[helm-values-and-rendering_en\|III-D-05 Values]] |
| `helm list -A` | List releases across all namespaces of the current cluster | [[helm-release-identity-and-storage_en\|III-D-06 Releases]] |
| `helm status RELEASE -n NS` | Show release status and notes | [[helm-install-and-upgrade_en\|III-D-07 Install]] |
| `helm get values RELEASE -n NS [--all] [--revision N]` | Show user-supplied (or `--all`: computed) values | [[helm-history-rollback-and-uninstall_en\|III-D-08 History]] |
| `helm get manifest RELEASE -n NS` | Show the manifests Helm applied | [[helm-history-rollback-and-uninstall_en\|III-D-08 History]] |
| `helm get notes RELEASE -n NS` | Show the rendered NOTES.txt | [[helm-install-and-upgrade_en\|III-D-07 Install]] |
| `helm get all RELEASE -n NS` | Show values, manifest, hooks and notes together | [[helm-history-rollback-and-uninstall_en\|III-D-08 History]] |
| `helm history RELEASE -n NS` | Show release revisions and their statuses | [[helm-history-rollback-and-uninstall_en\|III-D-08 History]] |
| `helm rollback RELEASE [REVISION] -n NS` | Roll back (creates a new revision) | [[helm-history-rollback-and-uninstall_en\|III-D-08 History]] |
| `helm uninstall RELEASE -n NS [--keep-history]` | Uninstall a release | [[helm-history-rollback-and-uninstall_en\|III-D-08 History]] |
| `kubectl get secrets -n NS -l owner=helm` | See the release records Helm stores | [[helm-release-identity-and-storage_en\|III-D-06 Releases]] |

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

The version numbers are examples. On 2026-11-27 I checked that they all exist in the JupyterHub repository, and the Helm and Kubernetes pairs match the official tables. That still doesn't make them the right choice for your cluster. Use the commands above to check what's available and what fits before installing.

## 7. How this material was checked

Checked on 2026-11-27:

- **Commands and options:** compared with the help text of **Helm 4.3.2** (`helm COMMAND --help`). I also ran the old Helm 3 option names to confirm they still work.
- **Which versions fit together:** compared with the official [Helm version-skew](https://helm.sh/docs/topics/version_skew/) and [Kubernetes version-skew](https://kubernetes.io/releases/version-skew-policy/) pages.
- **Facts about the chart:** checked against the real chart `jupyterhub/jupyterhub` **4.4.3**. I downloaded it from `https://hub.jupyter.org/helm-chart/`, unpacked it and filled in its templates with `helm template`. That confirmed its details, file layout, the objects it creates, its hooks, the `kubeVersion` check and the values-schema check.
- **No cluster was used.** Anything that needs a live API server, such as `--dry-run=server`, a real install or a rollback, comes from the documentation; I didn't run it.
- **Version numbers are examples.** Always check again what fits your own cluster.

## 8. References

- [Helm documentation](https://helm.sh/docs/)
- [Using Helm](https://helm.sh/docs/intro/using_helm/)
- [Zero to JupyterHub: Tools](https://z2jh.jupyter.org/en/latest/resources/tools.html)
- [Zero to JupyterHub: Setup](https://z2jh.jupyter.org/en/latest/jupyterhub/installation.html)
- [JupyterHub Helm chart repository](https://hub.jupyter.org/helm-chart/)
