---
title: "III.D.05 Helm Values and Rendering"
permalink: infra/helm/helm_values_and_rendering_en
---

[[helm-values-and-rendering_zh|III.D.05 中文版]] · [[infrastructure/containers/helm/index|III.D.00 Helm]] · [[helm-overview_en|III.D.01 Helm Overview]]

Values are the configuration Helm feeds into a chart's templates: the chart's defaults plus your overrides. This note covers how to write your values file, which source wins when the same key is set twice, the flags that control values on upgrade, schema validation, and how to render or validate the result before anything is installed. It covers steps ⑤ and ⑥ of the workflow poster.

![III.D.02 Helm workflow poster: step ⑤ write only your overrides, step ⑥ render and dry-run](helm-workflow-a3.svg)

## 1. Write only your overrides

Keep only *your changes* in a separate file. Do not copy the whole defaults file (`helm show values …`) into your config: if you do, you freeze today's defaults, and future chart upgrades can no longer change them for you.

Example `config-prod.yaml` (illustrative; validated against the 4.4.3 schema):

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

Keep **all** configuration in version-controlled files and pass the same files every time (section 5 shows why).

## 2. Values precedence

From lowest to highest:

1. The chart's `values.yaml` (and sub-chart defaults).
2. On upgrade, the previous revision's values, **only** if no `-f`/`--set` is given at all, or if `--reuse-values` / `--reset-then-reuse-values` is given.
3. `-f file1.yaml -f file2.yaml …`, left to right; the right-most file wins.
4. `--set`, `--set-string`, `--set-json`, `--set-file`, `--set-literal`, left to right.

```mermaid
flowchart BT
    D["chart defaults: values.yaml"] --> P["previous revision's values<br/>only if no -f/--set, or with --reuse-values"]
    P --> F["-f base.yaml -f prod.yaml<br/>right-most file wins"]
    F --> S["--set / --set-json / --set-file<br/>right-most wins: top wins overall"]
```

| Flag | Meaning |
|---|---|
| `--values` / `-f FILE` | YAML file (or URL) with your overrides. You can repeat it; the right-most file wins on conflicting keys. |
| `--set k=v`, `--set-string`, `--set-file`, `--set-json`, `--set-literal` | Override single values on the command line. They take precedence over **all** `-f` files, and the right-most one wins. Prefer files for anything you want to keep. |

## 3. Values flags on upgrade

On **upgrade**, if you pass any `-f` or `--set`, the user values of the previous revision are **discarded** unless you add one of these. If you pass none, the previous values are reused.

| Flag | Default | Meaning |
|---|---|---|
| `--reuse-values` | off | Start from the previous revision's values, then apply the new `-f`/`--set`. It also reuses the **old chart's defaults**, so it is risky across chart-version upgrades. |
| `--reset-then-reuse-values` | off | Use the **new** chart's defaults, then the previous user values, then the new overrides. This is the safer form of "keep what I had". |
| `--reset-values` | off | Discard the previous user values and use only the chart defaults plus what you pass now. |

## 4. Schema validation

The merged result is validated against `values.schema.json`. A wrong key or type stops the command before anything reaches the cluster. For example, with `hub.db.type: nonsense`:
`value must be one of 'sqlite-pvc', 'sqlite-memory', 'mysql', 'postgres', 'other'`.

Supported keys, defaults and the schema change between chart versions, so re-validate your values whenever you change the chart version.

## 5. A classic mistake

> Revision 1 was installed with `-f config-prod.yaml --set singleuser.memory.limit=8G`. Revision 2 runs `helm upgrade … -f config-prod.yaml` without the `--set`. The 8G limit silently disappears, because supplying `-f` means "use exactly these values". Keep **all** configuration in version-controlled files and pass the same files every time.

## 6. Render offline with helm template

Fully offline rendering (no cluster contact):

```bash
helm template jhub-prod jupyterhub/jupyterhub \
  --namespace jupyter-prod \
  --version 4.4.3 \
  --values config-prod.yaml \
  > rendered-prod.yaml
```

`helm template` performs the real merge, schema validation and `kubeVersion` check, and prints every manifest. It runs **client-side only**, though:

- template `lookup` calls return nothing;
- `.Capabilities` uses built-in defaults (override them with `--kube-version` and `--api-versions`);
- the API server never sees the objects.

Helm 4's `helm template` has no `--validate` flag.

## 7. Validate on the server with a dry run

Server-side validation without changing anything:

```bash
helm upgrade --install jhub-prod jupyterhub/jupyterhub \
  --namespace jupyter-prod --version 4.4.3 --values config-prod.yaml \
  --dry-run=server
```

The API server validates every object (admission, schemas), but nothing is persisted.

| Flag | Default | Meaning |
|---|---|---|
| `--dry-run=client\|server` | `none` | Simulate without persisting. `server` validates against the API server. Output includes Secrets; add `--hide-secret` to hide them. |

`--dry-run=client` on `helm upgrade --install` still has to read the release history from the cluster. Without a reachable cluster it fails with `kubernetes cluster unreachable` (verified). For fully offline work, use `helm template`.

Neither method guarantees success at runtime. Images can fail to pull, PVCs can fail to bind, quotas can be exceeded, and so on.
