---
title: "III-D-04 Charts and Repos"
permalink: infra/helm/helm_repositories_and_charts_en
---

[[helm-repositories-and-charts_zh|III-D-04 中文版]] · [[infrastructure/helm/index|III-D Helm]] · [[helm-overview_en|III-D-01 Helm Overview]]

A **chart** is the package Helm installs, like an app in an app store. A **repository** is the store: a place where charts and all their versions are published.

This page covers what a repository offers, what's inside a chart (using the real `jupyterhub` 4.4.3 chart), how to add a repository to Helm, and how to find and look at a chart version before you use it. It covers steps ③ and ④ of the workflow poster. None of these commands touch the Kubernetes cluster.

![III-D-02 Helm workflow poster: steps ③ and ④, register the repository and inspect a version](helm-workflow-a3.svg)

## 1. Repositories

A classic Helm repository is just a web server that offers an `index.yaml` file. The index lists every chart and every version, with each version's details, a fingerprint (**digest**) and a download address. One repository can hold many charts, and each chart has its own version history. The `.tgz` packages can be on the same server or anywhere else the index points to.

```text
repository/
├── index.yaml
├── application-a-1.0.0.tgz
├── application-a-1.1.0.tgz
├── application-a-2.0.0.tgz
├── application-b-3.0.0.tgz
└── application-b-3.1.0.tgz
```

You don't pick a version of the repository. You pick a **chart version** inside it.

The other way to publish charts is an **OCI registry** (the same kind of store that holds container images). Charts there are named like `oci://registry.example.com/charts/jupyterhub` and need no `helm repo add`. These notes focus on classic repositories, which z2jh uses.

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

Other charts often contain more:

| Item | Purpose |
|---|---|
| `Chart.yaml` | Basic facts: chart version, app version, `kubeVersion` and (for `apiVersion: v2`) which other charts it needs |
| `Chart.lock` | The exact versions of those other charts (`helm dependency update`) |
| `values.yaml` | The chart's default settings |
| `values.schema.json` | Optional rules that the combined settings are checked against |
| `templates/` | Templates (in Go's template language) that produce the Kubernetes files |
| `templates/NOTES.txt` | Notes shown after installing (`helm get notes`) |
| `charts/` | Other charts this one includes, packed (`.tgz`) or unpacked; z2jh has none |
| `crds/` | CustomResourceDefinitions (new kinds of Kubernetes object). Installed once on first install; **Helm never upgrades or deletes them** |
| *Your* `config.yaml` | **Not part of the chart.** Your own settings, passed with `-f` |

Helm fills in the templates with the **combined values** (chart defaults plus your settings), checks them against the schema, sends the result to Kubernetes and records the release and its history of revisions ([[helm-values-and-rendering_en|III-D-05 Values and Rendering]]).

## 3. Register and refresh a repository

```bash
helm repo add jupyterhub https://hub.jupyter.org/helm-chart/
helm repo update            # refresh all repositories (or: helm repo update jupyterhub)
helm repo list
```

General syntax: `helm repo add REPOSITORY_ALIAS REPOSITORY_URL`

What these commands change:

- **`helm repo add`** saves your short name (**alias**) and the URL in Helm's settings on your computer (`~/.config/helm/repositories.yaml` on Linux), and downloads `index.yaml` into a local cache (`~/.cache/helm/repository/`, for example `jupyterhub-index.yaml`).
- **Nothing is sent to the Kubernetes cluster.**
- **The alias is only yours.** Another admin, or an automated build machine, may use a different alias for the same URL.

`helm repo remove ALIAS` forgets a repository; anything already installed isn't affected.

## 4. Alias and chart name

The chart reference `jupyterhub/jupyterhub` contains two different names:

```text
jupyterhub / jupyterhub
     |           |
     |           +-- Chart name, defined by the chart developer (Chart.yaml: name)
     +-------------- Local repository alias, chosen by you in `helm repo add`
```

The same repository added under another alias works just the same; only the left half changes:

```bash
helm repo add my-repo https://hub.jupyter.org/helm-chart/
helm search repo my-repo/jupyterhub --versions
```

You can also skip the alias and give the repository URL directly:
`helm upgrade --install … jupyterhub --repo https://hub.jupyter.org/helm-chart/ --version 4.4.3`.

## 5. Find chart versions

```bash
helm search repo jupyterhub/jupyterhub --versions
```

This searches the **copy of the index on your computer**, so run `helm repo update` first or you won't see newly published versions. Test versions (`-beta`, `-alpha`) are hidden unless you add `--devel`. You can narrow it down with a version range: `--version '^4.4'`. `helm search repo KEYWORD` searches all your saved indexes for a word.

## 6. Inspect and download a chart version

```bash
helm show chart  jupyterhub/jupyterhub --version 4.4.3                       # Chart.yaml
helm show values jupyterhub/jupyterhub --version 4.4.3 > default-values.yaml # defaults
helm show readme jupyterhub/jupyterhub --version 4.4.3                       # README
```

Check the chart's details and what versions it needs before you install ([[helm-version-compatibility_en#5. Real chart metadata|III-D-03 real chart metadata]]). Use `default-values.yaml` only **to look things up**; your own file holds just your changes ([[helm-values-and-rendering_en#1. Write only your overrides|III-D-05 write only your overrides]]).

To download the actual package and look inside:

```bash
helm pull jupyterhub/jupyterhub --version 4.4.3 --untar          # creates ./jupyterhub/
helm pull jupyterhub/jupyterhub --version 4.4.3 --untar --untardir ./charts-review
```

See [Helm charts](https://helm.sh/docs/topics/charts/).
