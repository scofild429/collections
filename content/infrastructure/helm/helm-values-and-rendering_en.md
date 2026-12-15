---
title: "III-D-05 Helm Values"
permalink: infra/helm/helm_values_and_rendering_en
---

[[helm-values-and-rendering_zh|III-D-05 中文版]] · [[infrastructure/helm/index|III-D Helm]] · [[helm-overview_en|III-D-01 Helm Overview]]

A chart is a set of fill-in-the-blanks templates. **Values** are what Helm fills the blanks with: the chart's own defaults plus the settings you change (your **overrides**). This page covers how to write your values file, which one wins when the same setting is given twice, the options that control values on upgrade, the automatic checks on values, and how to preview or check the result before anything is installed. It covers steps ⑤ and ⑥ of the workflow poster.

![III-D-02 Helm workflow poster: step ⑤ write only your overrides, step ⑥ render and dry-run](helm-workflow-a3.svg)

## 1. Write only your overrides

Put only *your changes* in a separate file. Don't copy the whole defaults file (`helm show values …`) into it. If you do, you lock in today's defaults, and future chart versions can no longer improve them for you.

Example `config-prod.yaml` (an example, checked against the 4.4.3 schema):

```yaml
# config-prod.yaml: only the values you want to change
proxy:
  service:
    type: LoadBalancer        # default; use ClusterIP + Ingress if you have one
singleuser:
  memory:
    limit: 4G
    guarantee: 1G
  storage:
    capacity: 10Gi
```

Keep **all** your settings in files under version control (Git), and pass the same files every time (section 5 shows why).

## 2. Values precedence

When the same setting comes from several places, the later one in this list wins:

1. The chart's `values.yaml` (and the defaults of any sub-charts).
2. On upgrade, the previous revision's values, but **only** if you give no `-f`/`--set` at all, or you give `--reuse-values` / `--reset-then-reuse-values`.
3. `-f file1.yaml -f file2.yaml …`, read left to right; the last file wins.
4. `--set`, `--set-string`, `--set-json`, `--set-file`, `--set-literal`, read left to right.

```mermaid
flowchart BT
    D["chart defaults: values.yaml"] --> P["previous revision's values<br/>only if no -f/--set, or with --reuse-values"]
    P --> F["-f base.yaml -f prod.yaml<br/>right-most file wins"]
    F --> S["--set / --set-json / --set-file<br/>right-most wins: top wins overall"]
```

| Flag | Meaning |
|---|---|
| `--values` / `-f FILE` | A YAML file (or URL) with your settings. You can give several; when they disagree, the last one wins. |
| `--set k=v`, `--set-string`, `--set-file`, `--set-json`, `--set-literal` | Change single settings on the command line. They beat **all** `-f` files, and the last one wins. Use files for anything you want to keep. |

## 3. Values flags on upgrade

On **upgrade**, if you give any `-f` or `--set`, the settings you used last time are **thrown away**, unless you add one of these options. If you give none at all, last time's settings are used again.

| Flag | Default | Meaning |
|---|---|---|
| `--reuse-values` | off | Start from last time's values, then apply the new `-f`/`--set`. It also keeps the **old chart's defaults**, which is risky when you move to a new chart version. |
| `--reset-then-reuse-values` | off | Use the **new** chart's defaults, then your settings from last time, then the new ones. The safer way to say "keep what I had". |
| `--reset-values` | off | Forget your settings from last time; use only the chart defaults plus what you give now. |

## 4. Schema validation

A **schema** is a list of rules for what the values may look like. The combined values are checked against the chart's `values.schema.json`. A misspelled setting or the wrong kind of value stops the command before anything reaches the cluster. For example, with `hub.db.type: nonsense`:
`value must be one of 'sqlite-pvc', 'sqlite-memory', 'mysql', 'postgres', 'other'`.

The allowed settings, the defaults and the schema change between chart versions, so check your values again whenever you change the chart version.

## 5. A classic mistake

> Revision 1 was installed with `-f config-prod.yaml --set singleuser.memory.limit=8G`. Revision 2 runs `helm upgrade … -f config-prod.yaml` without the `--set`. The 8G limit quietly disappears, because giving `-f` means "use exactly these values". Keep **all** your settings in version-controlled files and pass the same files every time.

## 6. Render offline with helm template

**Rendering** means filling in the templates to produce the final Kubernetes files. You can do it fully offline, without contacting the cluster:

```bash
helm template jhub-prod jupyterhub/jupyterhub \
  --namespace jupyter-prod \
  --version 4.4.3 \
  --values config-prod.yaml \
  > rendered-prod.yaml
```

`helm template` really combines the values, checks them against the schema and checks `kubeVersion`, then prints every file. But it only runs **on your computer**, so:

- template `lookup` calls (which read from the cluster) return nothing;
- `.Capabilities` (what the cluster supports) uses built-in guesses; set them with `--kube-version` and `--api-versions`;
- the cluster's API server never checks the objects.

Helm 4's `helm template` has no `--validate` flag.

## 7. Validate on the server with a dry run

To have the cluster check everything without changing anything:

```bash
helm upgrade --install jhub-prod jupyterhub/jupyterhub \
  --namespace jupyter-prod --version 4.4.3 --values config-prod.yaml \
  --dry-run=server
```

The API server checks every object against all its rules, but nothing is saved.

| Flag | Default | Meaning |
|---|---|---|
| `--dry-run=client\|server` | `none` | Pretend, without saving anything. `server` has the API server check it. The output shows Secrets; add `--hide-secret` to hide them. |

`--dry-run=client` on `helm upgrade --install` still has to read the release history from the cluster. Without a cluster to talk to, it fails with `kubernetes cluster unreachable` (I tested this). For fully offline work, use `helm template`.

Neither check guarantees it will work for real. Images can fail to download, PVCs can fail to find storage, quotas can be exceeded, and so on.
