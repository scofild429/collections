---
title: "III.D.04 Helm Repositories and Charts"
permalink: infra/helm/helm_repositories_and_charts_en
---

[[helm-repositories-and-charts_zh|III.D.04 中文版]] · [[infrastructure/containers/helm/index|III.D.00 Helm]] · [[helm-overview_en|III.D.01 Helm Overview]]

A chart is the package Helm installs; a repository is where charts and their versions are published. This note covers what a repository serves, what is inside a chart (using the real `jupyterhub` 4.4.3 chart), how to register a repository, and how to find and inspect a chart version before you use it. It covers steps ③ and ④ of the workflow poster. None of these commands touch the Kubernetes cluster.

![III.D.02 Helm workflow poster: steps ③ and ④, register the repository and inspect a version](helm-workflow-a3.svg)

## 1. Repositories

A traditional HTTP Helm repository is a web server that serves an `index.yaml`. The index lists every chart and every version, with each version's metadata, digest and download URL. One repository can host many charts, and each chart has its own version history. The `.tgz` packages may be served by the same server or from other URLs referenced in the index.

```text
repository/
├── index.yaml
├── application-a-1.0.0.tgz
├── application-a-1.1.0.tgz
├── application-a-2.0.0.tgz
├── application-b-3.0.0.tgz
└── application-b-3.1.0.tgz
```

A repository has no version that you select. You select a **chart version** inside it.

**OCI registries** are the other supported distribution method. Charts there are referenced as `oci://registry.example.com/charts/jupyterhub` and need no `helm repo add`. These notes focus on traditional repositories, which z2jh uses.

## 2. Chart layout

This is the real layout of `jupyterhub` chart 4.4.3 after `helm pull --untar`:

```text
jupyterhub/
├── Chart.yaml            # metadata: name, version, appVersion, kubeVersion, apiVersion
├── values.yaml           # default configuration (about 22 KB)
├── values.schema.json    # JSON schema; Helm rejects values that violate it
├── README.md
├── .helmignore           # files excluded when packaging
├── files/                # extra files read by templates (for example hub config scripts)
└── templates/
    ├── NOTES.txt         # text printed after install or upgrade
    ├── _helpers.tpl      # reusable template snippets (no output by themselves)
    ├── _helpers-names.tpl
    ├── _helpers-netpol.tpl
    ├── ingress.yaml
    ├── httproute.yaml
    ├── image-pull-secret.yaml
    ├── hub/              # hub Deployment, Service, PVC, RBAC, ConfigMap, Secret …
    ├── proxy/            # proxy Deployment, Services proxy-api / proxy-public …
    ├── image-puller/     # hook and continuous image-puller DaemonSets
    ├── scheduling/       # user-scheduler, user-placeholder, priority classes
    └── singleuser/       # NetworkPolicy and related objects for user servers
```

Other charts commonly contain more items:

| Item | Purpose |
|---|---|
| `Chart.yaml` | Metadata, chart version, application version, `kubeVersion` and (for `apiVersion: v2`) dependency declarations |
| `Chart.lock` | Exact resolved versions of dependencies (`helm dependency update`) |
| `values.yaml` | Default chart configuration |
| `values.schema.json` | Optional JSON schema that validates the merged values |
| `templates/` | Go templates that render Kubernetes manifests |
| `templates/NOTES.txt` | Post-install notes (`helm get notes`) |
| `charts/` | Sub-charts (dependencies), packaged (`.tgz`) or unpacked; z2jh has none |
| `crds/` | CustomResourceDefinitions. Installed once on first install; **never upgraded or deleted by Helm** |
| *Your* `config.yaml` | **Not part of the chart.** Your overrides, passed with `-f` |

Helm renders templates with the **merged values** (chart defaults plus your overrides), validates them against the schema, applies the result through the Kubernetes API, and records the release and its revision history ([[helm-values-and-rendering_en|III.D.05 Values and Rendering]]).

## 3. Register and refresh a repository

```bash
helm repo add jupyterhub https://hub.jupyter.org/helm-chart/
helm repo update            # refresh all repositories (or: helm repo update jupyterhub)
helm repo list
```

General syntax: `helm repo add REPOSITORY_ALIAS REPOSITORY_URL`

What these commands change:

- **`helm repo add`** writes the alias and URL into Helm's client configuration (`~/.config/helm/repositories.yaml` on Linux) and downloads `index.yaml` into the local cache (`~/.cache/helm/repository/`, for example `jupyterhub-index.yaml`).
- **Nothing is sent to the Kubernetes cluster.**
- **The alias is private** to this Helm client. Another administrator, or a CI runner, may use a different alias for the same URL.

`helm repo remove ALIAS` unregisters a repository; installed releases are not affected.

## 4. Alias and chart name

The chart reference `jupyterhub/jupyterhub` contains two different names:

```text
jupyterhub / jupyterhub
     |           |
     |           +-- Chart name, defined by the chart developer (Chart.yaml: name)
     +-------------- Local repository alias, chosen by you in `helm repo add`
```

The same repository registered under another alias works the same way; only the left half changes:

```bash
helm repo add my-repo https://hub.jupyter.org/helm-chart/
helm search repo my-repo/jupyterhub --versions
```

You can also skip the alias and point at the repository URL directly:
`helm upgrade --install … jupyterhub --repo https://hub.jupyter.org/helm-chart/ --version 4.4.3`.

## 5. Find chart versions

```bash
helm search repo jupyterhub/jupyterhub --versions
```

This searches the **local cached index**, so run `helm repo update` first or you will not see newly published versions. Development versions (`-beta`, `-alpha`) are hidden unless you add `--devel`. You can filter with a semver constraint: `--version '^4.4'`. `helm search repo KEYWORD` searches all cached indexes by keyword.

## 6. Inspect and download a chart version

```bash
helm show chart  jupyterhub/jupyterhub --version 4.4.3                       # Chart.yaml
helm show values jupyterhub/jupyterhub --version 4.4.3 > default-values.yaml # defaults
helm show readme jupyterhub/jupyterhub --version 4.4.3                       # README
```

Check the metadata and compatibility requirements before you deploy ([[helm-version-compatibility_en#5. Real chart metadata|III.D.03 real chart metadata]]). Use `default-values.yaml` as a **reference only**; your own file holds only your changes ([[helm-values-and-rendering_en#1. Write only your overrides|III.D.05 write only your overrides]]).

To download and inspect the actual package:

```bash
helm pull jupyterhub/jupyterhub --version 4.4.3 --untar          # creates ./jupyterhub/
helm pull jupyterhub/jupyterhub --version 4.4.3 --untar --untardir ./charts-review
```

See [Helm charts](https://helm.sh/docs/topics/charts/).
