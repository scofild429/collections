# Kubernetes, Helm, Charts, Repositories and Releases: Reviewed and Explained

A reference guide that uses JupyterHub ([Zero to JupyterHub](https://z2jh.jupyter.org), "z2jh") as its example.
This is the reviewed, corrected and expanded edition of `helm-kubernetes-chart-release-guide.md`.

Workflow diagram (A3 landscape, printable): [`helm-workflow-a3.svg`](helm-workflow-a3.svg)

![Helm workflow (A3)](helm-workflow-a3.svg)

> **How this guide was checked (2026-11-27)**
>
> - **Commands and flags:** compared with the help text of the **Helm 4.3.2** CLI (`helm <command> --help`). The old Helm 3 flag names were also run to confirm that they still work.
> - **Compatibility rules:** compared with the official [Helm version-skew](https://helm.sh/docs/topics/version_skew/) and [Kubernetes version-skew](https://kubernetes.io/releases/version-skew-policy/) pages.
> - **Chart facts:** checked against the real chart `jupyterhub/jupyterhub` **4.4.3**. The chart was pulled from `https://hub.jupyter.org/helm-chart/`, unpacked and rendered with `helm template`. This confirmed its metadata, file layout, generated resources, hooks, `kubeVersion` enforcement and values-schema validation.
> - **No cluster was contacted.** Behaviour that needs a live API server, such as `--dry-run=server`, an actual install or a rollback, comes from the documentation and is not reproduced here.
> - **Version numbers are examples.** Always re-check compatibility for your own cluster.

---

## 0. Review findings: what was wrong, incomplete or missing

**Severity**

- **Wrong**: incorrect or internally inconsistent.
- **Incomplete**: true, but misleading without the missing part.
- **Missing**: an important argument or behaviour was not mentioned.

| # | Where (original) | Severity | Finding and correction |
|---:|---|---|---|
| 1 | §7 `--cleanup-on-fail` | Incomplete | It works only on the **upgrade path**. On the first run of `helm upgrade --install`, Helm performs an *install*, and install has no cleanup-on-fail (`helm install --help` has no such flag). A failed first install therefore leaves its resources and a `failed` revision behind. Use `--rollback-on-failure` (Helm 4; `--atomic` in Helm 3) if a failed install should be removed automatically. |
| 2 | §7 argument table | Missing | Helm 4 renamed two common flags: `--atomic` → `--rollback-on-failure` and `--force` → `--force-replace`. The old names still work, with a deprecation warning (verified on 4.3.2). Helm 4 also added `--server-side` (server-side apply is on by default for new installs), `--force-conflicts` and `--wait` strategies (`hookOnly` by default, `watcher`, `legacy`). |
| 3 | §7 `--create-namespace` | Incomplete | It applies only when `--install` actually installs. Helm does **not** own that namespace, so `helm uninstall` never deletes it. |
| 4 | §7 `--version` | Incomplete | The flag accepts an exact version *or a semver constraint* (`^4.4.0`, `~4.4`). If you omit it, Helm uses the latest stable version, which is not reproducible. Pin an exact version. |
| 5 | §7 `--values` / `-f` | Incomplete | You can repeat the flag; the right-most file wins, and `--set*` beats every file. On **upgrade**, if you pass any `-f` or `--set`, the user values of the previous revision are **discarded** unless you add `--reuse-values` or `--reset-then-reuse-values`. If you pass none, the previous values are reused. |
| 6 | §7 argument table | Missing | The table did not cover `-n` (short form), `--kube-context`, `--timeout` (default `5m0s`; it matters for z2jh's pre-install/pre-upgrade image-puller hook), `--wait`, `--dry-run`, `--set`, `--history-max` or `--reset-values`. Without `-n`, Helm uses the namespace of the current kube context (often `default`). |
| 7 | §9 revision table | **Wrong** | The table had revision 1 = chart 4.2.0, but §8 installs `jhub-prod` with 4.4.3 as revision 1. It is now labelled as a separate, hypothetical release history. |
| 8 | §9 "an upgrade … **can** create a new revision" | Incomplete | **Every** upgrade or rollback that reaches the cluster creates a new revision, even with no change. Failed ones do too (status `failed`). Helm keeps only **10** revisions by default (`--history-max`), so you cannot roll back to older ones. |
| 9 | §6 release-name rule | Imprecise | The exact rule is a maximum of 53 characters and the regex `^[a-z0-9]([-a-z0-9]*[a-z0-9])?(\.[a-z0-9]([-a-z0-9]*[a-z0-9])?)*$`. Tested examples were added. |
| 10 | §6/§8 release identity | Incomplete | Helm allows the same release name in two namespaces, but **this chart** puts the release name into cluster-scoped objects (`ClusterRole`/`ClusterRoleBinding` `jhub-prod-user-scheduler`). Keep z2jh release names unique **cluster-wide**. |
| 11 | §6 "release metadata is stored in Secrets" | Incomplete | The Secret stores the **whole release**: the chart (templates and defaults), your values, the rendered manifest, hooks and status. That is why rollback works offline. It also means anyone allowed to read Secrets in the namespace can read your values (for example OAuth client secrets). Storage is selectable with `HELM_DRIVER`. |
| 12 | §4 `appVersion` | Improved | The hypothetical table was replaced with real data. Chart 4.0.0 and 4.1.0 both ship JupyterHub 5.2.1, and the hub image is tagged with the **chart** version (`quay.io/jupyterhub/k8s-hub:4.4.3`), not with `appVersion` 5.5.3. |
| 13 | §4 `kubeVersion` | Incomplete | Helm **enforces** this constraint and refuses to install (the error text was verified). The `-0` suffix lets pre-release and vendor builds such as `1.30.2-gke.…` match. |
| 14 | §4 Helm ↔ Kubernetes | Made concrete | The official table rows are now included: Helm 4.1.x → Kubernetes 1.35–1.32 and Helm 4.3.x → 1.37–1.34. Helm gives no forward-compatibility guarantee. |
| 15 | §4 kubectl skew | Missing nuance | In HA clusters with mixed API-server versions, the supported kubectl range narrows. |
| 16 | §3 chart tree | Incomplete | The real z2jh 4.4.3 layout is now shown: it has no `charts/`, has `files/`, `README.md` and `.helmignore`, and keeps its templates in sub-folders. Other charts may also have `crds/`, `Chart.lock`, `NOTES.txt` and `_helpers.tpl`. |
| 17 | §5 `helm template` | Incomplete | It runs client-side only: `lookup` returns nothing and `.Capabilities` uses defaults. Helm 4's `helm template` has no `--validate` flag. `helm upgrade --install --dry-run=client` still reads release history from the cluster (verified), so for server-side validation use `--dry-run=server`. |
| 18 | §5 `helm search repo` | Missing | It searches the **locally cached** index, so run `helm repo update` first. Pre-releases are hidden unless you add `--devel`. |
| 19 | §9/§11 `helm get values` | Incomplete | Without `--all` it shows only user-supplied values; `--all` shows the computed values. `--revision N` selects an older revision. |
| 20 | §9 rollback | Missing | The revision argument is optional (omitted or `0` means the previous revision). The chart comes from the stored release, so no repository is needed. CRDs are not rolled back. |
| 21 | §9 uninstall | Made precise | For z2jh, the Helm-managed PVC **`hub-db-dir` (the hub database) is deleted**. Runtime user pods and PVCs (`claim-<user>`), the namespace and CRDs are not. Release Secrets are deleted unless you pass `--keep-history`. |
| 22 | §8 `helm list` output | Incomplete | The real columns are added (`UPDATED`, `STATUS`, `APP VERSION`). Helm 4 lists releases in every state by default; Helm 3 listed only deployed and failed ones. |
| 23 | §8 coexistence | Missing | `proxy-public` is a `LoadBalancer` Service by default, so every release requests its own external load balancer or IP. |
| 24 | §10 Ansible | Missing | An example `kubernetes.core.helm` task was added. The module calls the `helm` binary, so check that your collection version supports Helm 4. |
| 25 | §12 chain | Ambiguous | "Helm installation" could mean installing Helm itself. It now reads `helm upgrade --install`. |

---

## 1. Global overview

Helm is a package manager for Kubernetes. It does four things:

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

Helm and kubectl are **independent clients** of the Kubernetes API. They usually read the same kubeconfig (`$KUBECONFIG` or `~/.kube/config`), but Helm does not need the `kubectl` executable; it has its own Kubernetes client library. Helm can run on a laptop, an admin node or a CI/automation host, as long as that machine has network access and RBAC permissions for the target cluster.

Helm has **no server-side component** (Helm 2's "Tiller" is gone). All logic runs in the CLI, and all state lives in the cluster as release Secrets.

## 2. Terminology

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

**A Helm release is not a version of Helm, nor a version of a chart.** It is one *installation* managed by Helm, identified by *(cluster, namespace, release name)*.

## 3. Repository and chart structure

### 3.1 Repository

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

**OCI registries** are the other supported distribution method. Charts there are referenced as `oci://registry.example.com/charts/jupyterhub` and need no `helm repo add`. This guide focuses on traditional repositories, which z2jh uses.

### 3.2 Chart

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

Helm renders templates with the **merged values** (chart defaults plus your overrides), validates them against the schema, applies the result through the Kubernetes API, and records the release and its revision history.

## 4. Version relationships and compatibility

The versions of Kubernetes, kubectl, Helm, the chart and the application are **independent numbers**. They must be *compatible*, not identical.

| Relationship | Compatibility rule |
|---|---|
| kubectl ↔ Kubernetes | Per the official policy, kubectl is supported within **one minor version (older or newer)** of `kube-apiserver`. In HA clusters with mixed API-server versions, the supported range narrows. Prefer the same minor version. |
| Helm ↔ Kubernetes | Helm is compatible with the Kubernetes version it was compiled against **and the three before it** (`n-3`). Helm does not guarantee forward compatibility, so do not use it against a *newer* Kubernetes than it was compiled for. Official rows: **4.3.x → 1.37–1.34, 4.2.x → 1.36–1.33, 4.1.x → 1.35–1.32, 4.0.x → 1.34–1.31**. For comparison, Helm 3: 3.22.x → 1.37–1.34, 3.20.x → 1.35–1.32. Helm 3 is at the end of its support window, so check its status before choosing it for new work. |
| Helm ↔ chart | The Helm client must understand the chart format (`apiVersion: v2` works with Helm 3 and 4) and any template functions the chart uses. Charts have no formal "minimum Helm" field, so read the chart docs. |
| Chart ↔ Kubernetes | `kubeVersion` in `Chart.yaml` is **enforced** by Helm at install, upgrade and template time. The Kubernetes APIs used by the templates must also exist in your cluster. |
| Chart ↔ application | The chart's default values pin the container images. Several chart versions can ship the same application version. |
| Configuration ↔ chart | Supported keys, defaults and the schema change between chart versions. Read the changelog and upgrade notes, and re-validate your values. |

**Worked example.** Kubernetes `1.35.x` supports kubectl `1.34.x`, `1.35.x` and `1.36.x`, and Helm `4.1.x`, `4.2.x` and `4.3.x`. Helm 4.1 is compiled for 1.35, and 4.2/4.3 cover 1.35 in their `n-3` window. Helm `4.0.x` is compiled for 1.34, so 1.35 is *newer* than it supports.

**Real chart metadata** (`helm show chart jupyterhub/jupyterhub --version 4.4.3`, abridged):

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

**Chart version ≠ application version: real data from the repository** (`helm search repo jupyterhub/jupyterhub --versions`):

| Chart version | appVersion (JupyterHub) |
|---|---|
| 4.0.0 | 5.2.1 |
| 4.1.0 | 5.2.1 ← same application, new chart |
| 4.2.0 | 5.3.0 |
| 4.3.0 | 5.4.0 |
| 4.4.3 | 5.5.3 |
| 4.4.5 | 5.5.5 (latest in the index on 2026-11-27) |

The **release revision** is a third, unrelated counter. It counts the changes *you* make to *your* installation (§9).

## 5. Register a repository and inspect charts

### 5.1 Check local and cluster versions

```bash
kubectl config current-context     # which cluster/user/namespace am I about to change?
kubectl version                    # Client Version (kubectl) and Server Version (API server)
helm version                       # Helm CLI version (+ the Kubernetes client version it was built with)
```

- The Kubernetes **Server Version** is the API-server version. Use it for every compatibility check in §4.
- Make sure the current context points to the intended cluster. In scripts, pin it explicitly with `--kube-context NAME` (Helm) or `--context NAME` (kubectl) instead of relying on whatever context is current.

### 5.2 Register and refresh the repository

```bash
helm repo add jupyterhub https://hub.jupyter.org/helm-chart/
helm repo update            # refresh all repositories (or: helm repo update jupyterhub)
helm repo list
```

General syntax: `helm repo add REPOSITORY_ALIAS REPOSITORY_URL`

What these commands change:

- **`helm repo add`** writes the alias and URL into Helm's client configuration (`~/.config/helm/repositories.yaml` on Linux) and downloads `index.yaml` into the local cache (`~/.cache/helm/repository/`).
- **Nothing is sent to the Kubernetes cluster.**
- **The alias is private** to this Helm client. Another administrator, or a CI runner, may use a different alias for the same URL.

### 5.3 List available charts and versions

```bash
helm search repo jupyterhub/jupyterhub --versions
```

This searches the **local cached index**, so run `helm repo update` first or you will not see newly published versions. Development versions (`-beta`, `-alpha`) are hidden unless you add `--devel`. You can filter with a semver constraint: `--version '^4.4'`.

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

### 5.4 Inspect a selected chart version

```bash
helm show chart  jupyterhub/jupyterhub --version 4.4.3                       # Chart.yaml
helm show values jupyterhub/jupyterhub --version 4.4.3 > default-values.yaml # defaults
helm show readme jupyterhub/jupyterhub --version 4.4.3                       # README
```

Check the metadata and compatibility requirements before you deploy. Use `default-values.yaml` as a **reference only**.

Keep only *your changes* in a separate `config.yaml`. Do not copy the whole defaults file into your config: if you do, you freeze today's defaults, and future chart upgrades can no longer change them for you.

To download and inspect the actual package:

```bash
helm pull jupyterhub/jupyterhub --version 4.4.3 --untar          # creates ./jupyterhub/
helm pull jupyterhub/jupyterhub --version 4.4.3 --untar --untardir ./charts-review
```

### 5.5 Render and validate before installing

**Fully offline rendering** (no cluster contact):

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

**Server-side validation without changing anything:**

```bash
helm upgrade --install jhub-prod jupyterhub/jupyterhub \
  --namespace jupyter-prod --version 4.4.3 --values config-prod.yaml \
  --dry-run=server
```

The API server validates every object (admission, schemas), but nothing is persisted.

`--dry-run=client` on `helm upgrade --install` still has to read the release history from the cluster. Without a reachable cluster it fails with `kubernetes cluster unreachable` (verified). For fully offline work, use `helm template`.

Neither method guarantees success at runtime. Images can fail to pull, PVCs can fail to bind, quotas can be exceeded, and so on.

## 6. Helm release identity

You choose the release name when you install (`helm install NAME …`, `helm upgrade --install NAME …`, or `helm install --generate-name`). It does not come from the repository or from the chart's version. Templates see it as `.Release.Name`, and many charts embed it in resource names and labels (`app.kubernetes.io/instance: jhub-prod`).

For normal namespace-scoped use, a release is identified by **(cluster, namespace, release name)**. Reuse exactly those identifiers for every later `upgrade`, `status`, `history`, `rollback` and `uninstall`. If you forget `-n`, Helm looks in the current context's namespace and reports `release: not found`, or worse, installs a *second* copy in `default`.

### 6.1 Naming rules (verified with Helm 4.3.2)

- At most **53** characters.
- Must match `^[a-z0-9]([-a-z0-9]*[a-z0-9])?(\.[a-z0-9]([-a-z0-9]*[a-z0-9])?)*$`. In words: lowercase letters, digits, `-` and `.`; it must start and end with a letter or digit; every dot-separated segment must also start and end with a letter or digit.

| Name | Result |
|---|---|
| `jhub-prod`, `jhub.prod`, `jhub--prod`, `1jhub` | accepted |
| `Jhub` (uppercase), `jhub_prod` (underscore), `jhub-` (ends with `-`), `jhub.-prod` (segment starts with `-`) | rejected |
| 53 × `a` / 54 × `a` | accepted / rejected |

A chart can impose stricter limits because it builds resource names from the release name. z2jh uses `<release>-user-scheduler` for cluster-scoped RBAC objects (see §8). Practical convention: short, lowercase, hyphens only, for example `jupyterhub`, `jhub-prod` or `jhub-test`.

### 6.2 Where Helm stores the release

With the default **Secret** storage driver, each revision is stored as one Kubernetes Secret in the **release namespace**:

```text
sh.helm.release.v1.jhub-prod.v1     type: helm.sh/release.v1
│       │       │  │         └── release REVISION 1 (not chart version 1, not app version 1)
│       │       │  └──────────── release name
│       │       └─────────────── storage-format version of the record
└───────┴─────────────────────── fixed prefix
```

That Secret contains the **complete release**, compressed and base64-encoded:

- the chart (templates and default values);
- your user-supplied values;
- the fully rendered manifest;
- hooks, the status, the description and timestamps.

This has four consequences:

- **`helm rollback` and `helm get` work without the repository.** The old chart is inside the record.
- **Your values are only as secret as the Secret.** Anyone who can read Secrets in `jupyter-prod` can read every value you passed, including passwords and OAuth client secrets.
- **The record cannot exceed the Kubernetes object limit of about 1 MiB.** This matters only for very large charts.
- **The storage backend can be changed** with `HELM_DRIVER` (`secret` is the default; `configmap`, `sql` and `memory` are alternatives). All Helm users of a release must use the same driver.

```bash
kubectl get secrets -n jupyter-prod -l owner=helm     # one Secret per retained revision
helm list -A                                          # releases in all namespaces of the current cluster
helm status  jhub-prod -n jupyter-prod
helm history jhub-prod -n jupyter-prod
```

Always find the existing release (name **and** namespace) before upgrading.

## 7. Install JupyterHub and understand every argument

General syntax:

```bash
helm upgrade --install RELEASE_NAME REPOSITORY_ALIAS/CHART_NAME \
  --namespace NAMESPACE \
  --version CHART_VERSION \
  --values VALUES_FILE
```

Example (the form recommended by the z2jh documentation):

```bash
helm upgrade --install --cleanup-on-fail \
  jhub-prod jupyterhub/jupyterhub \
  --namespace jupyter-prod \
  --create-namespace \
  --version 4.4.3 \
  --values config-prod.yaml
```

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

### 7.1 Every argument in the example

| Argument | Example | Meaning and notes |
|---|---|---|
| `helm` | `helm` | The Helm CLI executable on your machine |
| `upgrade` | `upgrade` | Sub-command: create a **new revision** of an existing release |
| `--install` / `-i` | — | If no release with this name exists in the namespace, **install** it instead. This makes the same command work for the first deployment and every later one (idempotent automation). |
| `--cleanup-on-fail` | — | If an **upgrade** fails, delete the resources *newly created by that upgrade*. It does not undo changes to existing resources (that is not a rollback), and it does **nothing on the install path**, because `helm install` has no such option. |
| `RELEASE_NAME` (1st positional) | `jhub-prod` | Your identifier for this installation (§6) |
| `ALIAS/CHART` (2nd positional) | `jupyterhub/jupyterhub` | Chart reference: local repository alias plus the chart name from the repository. Could also be a local directory (`./jupyterhub`), a `.tgz`, a URL or an `oci://` reference. |
| `--namespace` / `-n` | `jupyter-prod` | Release namespace: where the release Secrets live and where namespaced resources go (unless a template sets its own namespace). Without it, Helm uses the kube context's namespace. |
| `--create-namespace` | — | On the install path only: create the namespace if it is missing. Helm does not manage the namespace afterwards, and `helm uninstall` does not delete it. |
| `--version` | `4.4.3` | **Chart** version, or a semver constraint (`^4.4.0`). Not the Helm version and not the application version. If omitted, the latest stable version is used, which is not reproducible, so always pin it. |
| `--values` / `-f` | `config-prod.yaml` | YAML file (or URL) with your overrides. You can repeat it; the right-most file wins on conflicting keys. |

### 7.2 Other arguments you should know

| Argument | Default | Meaning |
|---|---|---|
| `--set k=v`, `--set-string`, `--set-file`, `--set-json`, `--set-literal` | — | Override single values on the command line. They take precedence over **all** `-f` files, and the right-most one wins. Prefer files for anything you want to keep. |
| `--reuse-values` | off | Upgrade: start from the previous revision's values, then apply the new `-f`/`--set`. It also reuses the **old chart's defaults**, so it is risky across chart-version upgrades. |
| `--reset-then-reuse-values` | off | Upgrade: use the **new** chart's defaults, then the previous user values, then the new overrides. This is the safer form of "keep what I had". |
| `--reset-values` | off | Upgrade: discard the previous user values and use only the chart defaults plus what you pass now. |
| `--timeout` | `5m0s` | Maximum time for **each** Kubernetes operation, such as a hook Job or `--wait`. z2jh runs a pre-install/pre-upgrade **image-puller hook** (`hook-image-puller` DaemonSet plus `hook-image-awaiter` Job) that waits until user images are pulled on all nodes. If images are big or networks slow, raise this, for example `--timeout 10m`. |
| `--wait[=watcher\|legacy\|hookOnly]` | `hookOnly` | Helm 4: when the flag is omitted, Helm waits only for hooks. `--wait` alone (= `watcher`) also waits until Deployments, Pods, PVCs and Services are ready, up to `--timeout`. |
| `--wait-for-jobs` | off | With `--wait`: also wait for Jobs to complete |
| `--rollback-on-failure` | off | Helm 4 name of Helm 3's `--atomic` (the old name still works, with a warning). On failure: **install path** → uninstall the release; **upgrade path** → roll back to the last successful revision. It implies `--wait=watcher`. |
| `--dry-run=client\|server` | `none` | Simulate without persisting. `server` validates against the API server (§5.5). Output includes Secrets; add `--hide-secret` to hide them. |
| `--history-max` | `10` | Number of revisions kept. Older revision Secrets are deleted and can no longer be rolled back to. `0` means unlimited. |
| `--server-side=true\|false\|auto` | install: `true`, upgrade: `auto` | Helm 4: apply objects with Kubernetes server-side apply. `auto` keeps the method used by the previous revision. |
| `--force-conflicts` | off | With server-side apply: take over fields that another field manager (for example someone's `kubectl edit`) owns |
| `--force-replace` | off | Helm 4 name of Helm 3's `--force`: delete and recreate resources that cannot be updated. Disruptive. |
| `--take-ownership` | off | Adopt existing resources that Helm did not create. Normally Helm refuses with "invalid ownership metadata". |
| `--description` | — | Free text stored on the revision (shown in `helm history`) |
| `--kube-context`, `--kubeconfig` | current | **Global** flags: pin the target cluster explicitly. Strongly recommended in scripts. |
| `--devel` | off | Allow pre-release chart versions when `--version` is not given |
| `--repo URL` | — | Use a repository URL directly instead of an alias |

### 7.3 Values precedence (lowest → highest)

1. The chart's `values.yaml` (and sub-chart defaults).
2. On upgrade, the previous revision's values, **only** if no `-f`/`--set` is given at all, or if `--reuse-values` / `--reset-then-reuse-values` is given.
3. `-f file1.yaml -f file2.yaml …`, left to right; the right-most file wins.
4. `--set`, `--set-string`, `--set-json`, `--set-file`, `--set-literal`, left to right.

The result is validated against `values.schema.json`. A wrong key or type stops the command before anything reaches the cluster. For example, with `hub.db.type: nonsense`:
`value must be one of 'sqlite-pvc', 'sqlite-memory', 'mysql', 'postgres', 'other'`.

> **A classic mistake.** Revision 1 was installed with `-f config-prod.yaml --set singleuser.memory.limit=8G`. Revision 2 runs `helm upgrade … -f config-prod.yaml` without the `--set`. The 8G limit silently disappears, because supplying `-f` means "use exactly these values". Keep **all** configuration in version-controlled files and pass the same files every time.

### 7.4 What `helm upgrade --install` does, step by step

```text
1. Resolve the target       kubeconfig/context + namespace; read release history (Secrets labelled owner=helm, name=jhub-prod)
2. Decide the path          no release with this name → INSTALL path   |   release exists → UPGRADE path
                            (if the latest revision is pending-*, Helm refuses: "another operation is in progress")
3. Load the chart           jupyterhub-4.4.3.tgz from the local cache or the repository URL in index.yaml
4. Merge values             chart defaults ⊕ (previous values?) ⊕ -f files ⊕ --set   (§7.3)
5. Validate                 values.schema.json; Chart.yaml kubeVersion against the API server version
6. Render                   templates → manifests (+ NOTES.txt); the release name/namespace go into .Release.*
7. Record revision          (install path + --create-namespace: create the namespace first, because the record lives in it)
                            new Secret sh.helm.release.v1.jhub-prod.vN with status pending-install / pending-upgrade
8. Pre-hooks                pre-install / pre-upgrade hooks (z2jh: hook-image-puller + hook-image-awaiter), each ≤ --timeout
9. Apply                    create/update/delete objects via the API server (server-side apply by default for new installs in Helm 4)
10. Wait                    only with --wait / --rollback-on-failure: until resources are ready, ≤ --timeout
11. Post-hooks              post-install / post-upgrade hooks
12. Finalise                success → revision N = deployed, N-1 = superseded, prune beyond --history-max, print NOTES
                            failure → revision N = failed; then --cleanup-on-fail (upgrade path) deletes newly created objects,
                                      --rollback-on-failure uninstalls (install path) or rolls back (upgrade path)
```

`helm upgrade` *without* `--install` requires an existing release and fails with `has no deployed releases` / `not found` otherwise. `helm install` *without* `upgrade` fails if the name already exists. `helm upgrade --install` covers both cases, which is why it is the standard command for repeatable, automated deployments.

### 7.5 Verify the installation

```bash
helm list -n jupyter-prod
helm status jhub-prod -n jupyter-prod            # status, revision, NOTES
helm get notes jhub-prod -n jupyter-prod
kubectl get pods,svc,pvc,ingress -n jupyter-prod
kubectl get events -n jupyter-prod --sort-by=.lastTimestamp
kubectl get all -n jupyter-prod
```

`kubectl get all` does **not** show every resource type. It covers pods, services and the workload controllers, but not PVCs, ConfigMaps, Secrets, Ingresses, NetworkPolicies, ServiceAccounts or RBAC objects. To see exactly what Helm manages, run `helm get manifest jhub-prod -n jupyter-prod`.

## 8. Install the same chart multiple times

One Helm client can install the same chart version, or different chart versions, into the same cluster as **separate releases**:

```bash
# Production
helm upgrade --install jhub-prod jupyterhub/jupyterhub \
  --namespace jupyter-prod --create-namespace \
  --version 4.4.3 --values config-prod.yaml

# Testing: same chart version, different configuration
helm upgrade --install jhub-test jupyterhub/jupyterhub \
  --namespace jupyter-test --create-namespace \
  --version 4.4.3 --values config-test.yaml

# Development: different chart version
helm upgrade --install jhub-dev jupyterhub/jupyterhub \
  --namespace jupyter-dev --create-namespace \
  --version 4.2.0 --values config-dev.yaml
```

Illustrative output of `helm list -A` (the `UPDATED` column is shortened):

| NAME | NAMESPACE | REVISION | UPDATED | STATUS | CHART | APP VERSION |
|---|---|---:|---|---|---|---|
| jhub-dev | jupyter-dev | 1 | 2026-11-27 10:40 | deployed | jupyterhub-4.2.0 | 5.3.0 |
| jhub-prod | jupyter-prod | 1 | 2026-11-27 10:30 | deployed | jupyterhub-4.4.3 | 5.5.3 |
| jhub-test | jupyter-test | 1 | 2026-11-27 10:35 | deployed | jupyterhub-4.4.3 | 5.5.3 |

This setup uses one Helm client, one repository, one chart name, **two** chart versions and **three** releases. Helm itself is installed once, on the client. Each release has its own revision counter.

In Helm 4, `helm list` shows releases in **every** state by default (`deployed`, `failed`, `pending-*`, …). Filter them with `--deployed`, `--failed` or `--pending`. Helm 3 showed only deployed and failed releases by default.

### Why one namespace per z2jh release

When rendered, chart 4.4.3 creates **fixed, release-independent names** for its namespaced objects:

- Deployments `hub`, `proxy` and `user-scheduler`
- Services `hub`, `proxy-api` and `proxy-public`
- PVC `hub-db-dir`
- Secret and ConfigMap `hub`
- NetworkPolicies `hub`, `proxy` and `singleuser`
- DaemonSet `continuous-image-puller`, StatefulSet `user-placeholder`, …

Two z2jh releases in **one** namespace would therefore fight over the same objects. The second install fails with an ownership error. **Different release names alone are not enough; use separate namespaces.**

Other shared things to check:

- **Cluster-scoped objects.** The `ClusterRole` and `ClusterRoleBinding` are named `jhub-prod-user-scheduler`, which includes the release name. So two releases called `jhub` in two namespaces would collide. Keep release names unique across the cluster.
- **External access.** `proxy-public` is a `LoadBalancer` Service by default, so every release requests its own cloud load balancer or IP (on bare metal you need MetalLB, a NodePort or an Ingress). Hostnames and TLS certificates must differ.
- **Capacity.** Node capacity, GPU quotas, storage classes and the PriorityClasses used by user scheduling.

Each release can have different authentication, storage, resource limits, GPU access and so on, because each has its own values file.

## 9. Upgrade, revision history and rollback

Upgrade or reconfigure **only** the production release (always pass the same name, namespace, pinned version and values files):

```bash
helm upgrade jhub-prod jupyterhub/jupyterhub \
  --namespace jupyter-prod \
  --version 4.4.3 \
  --values config-prod.yaml \
  --cleanup-on-fail
```

**Every** `helm upgrade` or `helm rollback` that reaches the cluster creates a new revision, even when nothing changed. Failed attempts are recorded too.

The following is a **hypothetical history** of a release that was first installed with chart 4.2.0 (independent of the §8 example, where `jhub-prod` started at 4.4.3):

| Revision | Chart | Status | Operation (`helm history` DESCRIPTION) |
|---:|---|---|---|
| 1 | jupyterhub-4.2.0 | superseded | Install complete |
| 2 | jupyterhub-4.4.3 | superseded | Upgrade complete (chart upgrade) |
| 3 | jupyterhub-4.4.3 | superseded | Upgrade complete (configuration change) |
| 4 | jupyterhub-4.4.3 | failed | Upgrade "jhub-prod" failed: … (bad configuration) |
| 5 | jupyterhub-4.4.3 | **deployed** | Rollback to 3 |

Inspect the history and the values:

```bash
helm history jhub-prod -n jupyter-prod
helm get values   jhub-prod -n jupyter-prod              # user-supplied values of the current revision
helm get values   jhub-prod -n jupyter-prod --all        # computed values (defaults + overrides)
helm get values   jhub-prod -n jupyter-prod --revision 3 # values of an older revision
helm get manifest jhub-prod -n jupyter-prod              # what Helm applied
```

Roll back to revision 3:

```bash
helm rollback jhub-prod 3 -n jupyter-prod          # omit the number (or use 0) for "previous revision"
```

How rollback behaves:

- **A rollback creates a new revision** (revision 5 above), which is a copy of revision 3's chart and values. Helm reads both from the stored release, so it needs no repository access.
- **Rollback takes the same safety flags as upgrade:** `--wait`, `--timeout`, `--cleanup-on-fail`, `--dry-run`, `--history-max`, `--force-replace`, `--no-hooks`.
- **Rollback only works for revisions that still exist.** Under the default `--history-max 10`, a release at revision 25 can be rolled back only as far as revision 16.
- **Helm rollback restores Kubernetes objects, not data.** It does not restore database contents (the hub's SQLite file in `hub-db-dir`, an external PostgreSQL), files in users' PVCs, CRDs, or external systems (DNS, OAuth apps). JupyterHub may migrate its database schema during an upgrade, so take backups before chart upgrades and read the z2jh upgrade notes.

If a Helm process is interrupted (Ctrl-C, CI timeout), the newest revision may stay in `pending-install`, `pending-upgrade` or `pending-rollback`, and later commands refuse with "another operation (install/upgrade/rollback) is in progress". Check with `helm history`, then roll back to the last `deployed` revision. For a stuck first install, uninstall it.

### Uninstall a release

```bash
helm uninstall jhub-prod -n jupyter-prod
helm uninstall jhub-prod -n jupyter-prod --keep-history   # keep the release Secrets (status: uninstalled)
```

What happens to each part of a z2jh release:

| Item | After `helm uninstall` |
|---|---|
| All objects in the release manifest: Deployments, Services, ConfigMaps, Secrets, RBAC, … | **Deleted** |
| **PVC `hub-db-dir`** (hub database: users, tokens, server state). It is part of the manifest and has no `helm.sh/resource-policy: keep`. | **Deleted.** Whether the underlying disk survives depends on the PV's `reclaimPolicy` (dynamically provisioned volumes usually use `Delete`). |
| Release Secrets `sh.helm.release.v1.jhub-prod.v*` | **Deleted**, unless you pass `--keep-history` |
| User server pods `jupyter-<user>` and user PVCs `claim-<user>`, created at runtime by the hub (KubeSpawner) | **Not** deleted, because they are not Helm-managed |
| The namespace (even if made with `--create-namespace`) | **Not** deleted |
| CRDs installed from a chart's `crds/` directory | **Not** deleted |

Review storage policies and take backups before you remove a production release. To remove everything, including user data, delete the namespace after uninstalling: `kubectl delete namespace jupyter-prod`. This step is irreversible.

## 10. Version management with Ansible

For automated infrastructure, pin every version and every identifier explicitly. The names below are **example, user-defined Ansible variables**, not built-in Helm or JupyterHub options:

```yaml
kubernetes_version: "1.35.0"   # the cluster you target (check it, do not assume it)
kubectl_version: "1.35.0"      # within ±1 minor of the API server
helm_version: "4.1.0"          # 4.1.x supports Kubernetes 1.35–1.32

jupyterhub_chart_repo_name: "jupyterhub"
jupyterhub_chart_repo: "https://hub.jupyter.org/helm-chart/"
jupyterhub_chart_version: "4.4.3"
jupyterhub_release_name: "jhub-prod"
jupyterhub_namespace: "jupyter-prod"
jupyterhub_values_file: "files/config-prod.yaml"
```

`jupyterhub_release_name` stores the Helm release identifier so the automation reuses it every time. It is not a chart setting. A matching task with the `kubernetes.core` collection:

```yaml
- name: Register the JupyterHub chart repository
  kubernetes.core.helm_repository:
    name: "{{ jupyterhub_chart_repo_name }}"
    repo_url: "{{ jupyterhub_chart_repo }}"

- name: Install or upgrade JupyterHub
  kubernetes.core.helm:
    name: "{{ jupyterhub_release_name }}"                 # release name
    chart_ref: "{{ jupyterhub_chart_repo_name }}/jupyterhub"
    chart_version: "{{ jupyterhub_chart_version }}"       # --version
    release_namespace: "{{ jupyterhub_namespace }}"       # --namespace
    create_namespace: true                                # --create-namespace
    values_files:
      - "{{ jupyterhub_values_file }}"                    # --values
    wait: true
```

`kubernetes.core.helm` runs the `helm` binary on the target host, so the host needs the Helm version you pinned. Check that your `kubernetes.core` collection version is tested with the Helm major version you use (Helm 4 renamed `--atomic`/`--force`; the old names still work with a warning). Pin the cluster with the module's `kubeconfig`/`context` options, or with the `K8S_AUTH_*` environment variables.

Recommended order:

1. Determine the actual Kubernetes version and the target context (`kubectl version`, `kubectl config current-context`).
2. Select a compatible kubectl version (±1 minor).
3. Select a compatible Helm version (official skew table, `n-3`).
4. Select a compatible JupyterHub chart version (`kubeVersion`), and read its changelog and upgrade notes.
5. Prepare **only your overrides** for that chart version and validate them (`helm template` or `--dry-run=server`).
6. Choose the release name and namespace once, store them as variables, and always reuse them.
7. Back up the hub database and user data before chart upgrades.
8. Test the upgrade on a non-production release (`jhub-test`) with the same chart version and similar values before applying it to production.
9. Upgrade production, verify it (`helm status`, `kubectl get pods`), and keep the previous revision number ready for `helm rollback`.

## 11. Command reference

| Command | Purpose |
|---|---|
| `helm version` | Show the Helm CLI version (and the Kubernetes client version it was built with) |
| `kubectl version` | Show kubectl (Client) and Kubernetes API-server (Server) versions |
| `kubectl config current-context` | Show which cluster/user/namespace commands will target |
| `helm repo add ALIAS URL` | Register a traditional chart repository and download its index |
| `helm repo list` | List registered repositories |
| `helm repo update [ALIAS]` | Refresh the cached repository indexes |
| `helm repo remove ALIAS` | Unregister a repository (does not affect installed releases) |
| `helm search repo KEYWORD` | Search charts in the cached indexes |
| `helm search repo ALIAS/CHART --versions` | List all available chart versions (add `--devel` for pre-releases) |
| `helm show chart CHART --version V` | Show `Chart.yaml` metadata |
| `helm show values CHART --version V` | Show the default values |
| `helm show readme CHART --version V` | Show the chart README |
| `helm pull CHART --version V --untar` | Download (and unpack) a chart package |
| `helm template RELEASE CHART -n NS --version V -f FILE` | Render manifests locally (no cluster contact) |
| `helm install RELEASE CHART -n NS` | Create a release (fails if it exists) |
| `helm upgrade RELEASE CHART -n NS` | New revision of an existing release |
| `helm upgrade --install RELEASE CHART -n NS` | Upgrade, or install if missing (idempotent) |
| `helm upgrade --install … --dry-run=server` | Validate with the API server without changing anything |
| `helm list -A` | List releases across all namespaces of the current cluster |
| `helm status RELEASE -n NS` | Show release status and notes |
| `helm get values RELEASE -n NS [--all] [--revision N]` | Show user-supplied (or `--all`: computed) values |
| `helm get manifest RELEASE -n NS` | Show the manifests Helm applied |
| `helm get notes RELEASE -n NS` | Show the rendered NOTES.txt |
| `helm get all RELEASE -n NS` | Show values, manifest, hooks and notes together |
| `helm history RELEASE -n NS` | Show release revisions and their statuses |
| `helm rollback RELEASE [REVISION] -n NS` | Roll back (creates a new revision) |
| `helm uninstall RELEASE -n NS [--keep-history]` | Uninstall a release |
| `kubectl get secrets -n NS -l owner=helm` | See the release records Helm stores |

## 12. Summary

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
Release record    = Secret sh.helm.release.v1.<name>.v<revision> in the release namespace
Kubernetes        = platform where the rendered resources run
kubectl           = independent tool for directly managing Kubernetes resources
```

**Repository → chart → chart version + your values → `helm upgrade --install` → Helm release (revision N) → Kubernetes resources.**

The example version numbers are illustrations. They were all confirmed to exist in the JupyterHub repository on 2026-11-27, and the Helm/Kubernetes pairs match the official skew tables. They are still not a recommendation for your particular cluster. Use the inspection commands above to confirm availability and compatibility before installing.

## Official references

- [Helm documentation](https://helm.sh/docs/)
- [Using Helm](https://helm.sh/docs/intro/using_helm/)
- [Helm charts](https://helm.sh/docs/topics/charts/)
- [Helm version skew](https://helm.sh/docs/topics/version_skew/)
- [`helm upgrade` reference](https://helm.sh/docs/helm/helm_upgrade/)
- [Chart hooks](https://helm.sh/docs/topics/charts_hooks/)
- [Kubernetes version skew policy](https://kubernetes.io/releases/version-skew-policy/)
- [Zero to JupyterHub: Tools](https://z2jh.jupyter.org/en/latest/resources/tools.html)
- [Zero to JupyterHub: Setup](https://z2jh.jupyter.org/en/latest/jupyterhub/installation.html)
- [JupyterHub Helm chart repository](https://hub.jupyter.org/helm-chart/)
- [`kubernetes.core.helm` Ansible module](https://docs.ansible.com/ansible/latest/collections/kubernetes/core/helm_module.html)
