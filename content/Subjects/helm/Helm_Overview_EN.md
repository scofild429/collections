---
title: "Helm Overview"
---

# Helm Overview

中文版：[[Helm_Overview_ZH]]

Helm is the package manager for Kubernetes. These notes explain charts, repositories, values and releases, using JupyterHub ([Zero to JupyterHub](https://z2jh.jupyter.org), "z2jh") as the running example: chart `jupyterhub/jupyterhub` 4.4.3, release `jhub-prod` in namespace `jupyter-prod`. This overview gives the big picture, the vocabulary, a map of the workflow poster, the command reference and the review log; each step has its own note.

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

A smaller worked example (Milvus on a local kind cluster) is in [[K8s_Milvus_on_kind_with_Helm_EN|Milvus on kind with Helm]].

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
Release record    = Secret sh.helm.release.v1.<name>.v<revision> in the release namespace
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

- **Commands and flags:** compared with the help text of the **Helm 4.3.2** CLI (`helm <command> --help`). The old Helm 3 flag names were also run to confirm that they still work.
- **Compatibility rules:** compared with the official [Helm version-skew](https://helm.sh/docs/topics/version_skew/) and [Kubernetes version-skew](https://kubernetes.io/releases/version-skew-policy/) pages.
- **Chart facts:** checked against the real chart `jupyterhub/jupyterhub` **4.4.3**. The chart was pulled from `https://hub.jupyter.org/helm-chart/`, unpacked and rendered with `helm template`. This confirmed its metadata, file layout, generated resources, hooks, `kubeVersion` enforcement and values-schema validation.
- **No cluster was contacted.** Behaviour that needs a live API server, such as `--dry-run=server`, an actual install or a rollback, comes from the documentation and is not reproduced here.
- **Version numbers are examples.** Always re-check compatibility for your own cluster.

## 8. Review findings

This material is the reviewed, corrected and expanded edition of an earlier guide (`helm-kubernetes-chart-release-guide.md`). The table records what that review found; the first column now links to the note section that holds the corrected text.

Severity: **Wrong** = incorrect or internally inconsistent; **Incomplete** = true, but misleading without the missing part; **Missing** = an important argument or behaviour was not mentioned.

| # | Where now (original section) | Severity | Finding and correction |
|---:|---|---|---|
| 1 | [[Helm_Install_and_Upgrade_EN#2. Every argument in the example\|Install §2]] (§7 `--cleanup-on-fail`) | Incomplete | It works only on the **upgrade path**. On the first run of `helm upgrade --install`, Helm performs an *install*, and install has no cleanup-on-fail (`helm install --help` has no such flag). A failed first install therefore leaves its resources and a `failed` revision behind. Use `--rollback-on-failure` (Helm 4; `--atomic` in Helm 3) if a failed install should be removed automatically. |
| 2 | [[Helm_Install_and_Upgrade_EN#3. Other arguments you should know\|Install §3]] (§7 argument table) | Missing | Helm 4 renamed two common flags: `--atomic` → `--rollback-on-failure` and `--force` → `--force-replace`. The old names still work, with a deprecation warning (verified on 4.3.2). Helm 4 also added `--server-side` (server-side apply is on by default for new installs), `--force-conflicts` and `--wait` strategies (`hookOnly` by default, `watcher`, `legacy`). |
| 3 | [[Helm_Install_and_Upgrade_EN#2. Every argument in the example\|Install §2]] (§7 `--create-namespace`) | Incomplete | It applies only when `--install` actually installs. Helm does **not** own that namespace, so `helm uninstall` never deletes it. |
| 4 | [[Helm_Install_and_Upgrade_EN#2. Every argument in the example\|Install §2]] (§7 `--version`) | Incomplete | The flag accepts an exact version *or a semver constraint* (`^4.4.0`, `~4.4`). If you omit it, Helm uses the latest stable version, which is not reproducible. Pin an exact version. |
| 5 | [[Helm_Values_and_Rendering_EN#3. Values flags on upgrade\|Values §3]] (§7 `--values` / `-f`) | Incomplete | You can repeat the flag; the right-most file wins, and `--set*` beats every file. On **upgrade**, if you pass any `-f` or `--set`, the user values of the previous revision are **discarded** unless you add `--reuse-values` or `--reset-then-reuse-values`. If you pass none, the previous values are reused. |
| 6 | [[Helm_Install_and_Upgrade_EN#3. Other arguments you should know\|Install §3]] (§7 argument table) | Missing | The table did not cover `-n` (short form), `--kube-context`, `--timeout` (default `5m0s`; it matters for z2jh's pre-install/pre-upgrade image-puller hook), `--wait`, `--dry-run`, `--set`, `--history-max` or `--reset-values`. Without `-n`, Helm uses the namespace of the current kube context (often `default`). |
| 7 | [[Helm_History_Rollback_and_Uninstall_EN#2. Revision history\|History §2]] (§9 revision table) | **Wrong** | The table had revision 1 = chart 4.2.0, but the multiple-installs example installs `jhub-prod` with 4.4.3 as revision 1. It is now labelled as a separate, hypothetical release history. |
| 8 | [[Helm_History_Rollback_and_Uninstall_EN#2. Revision history\|History §2]] (§9 "an upgrade … **can** create a new revision") | Incomplete | **Every** upgrade or rollback that reaches the cluster creates a new revision, even with no change. Failed ones do too (status `failed`). Helm keeps only **10** revisions by default (`--history-max`), so you cannot roll back to older ones. |
| 9 | [[Helm_Release_Identity_and_Storage_EN#2. Naming rules\|Releases §2]] (§6 release-name rule) | Imprecise | The exact rule is a maximum of 53 characters and the regex `^[a-z0-9]([-a-z0-9]*[a-z0-9])?(\.[a-z0-9]([-a-z0-9]*[a-z0-9])?)*$`. Tested examples were added. |
| 10 | [[Helm_Release_Identity_and_Storage_EN#5. Why one namespace per z2jh release\|Releases §5]] (§6/§8 release identity) | Incomplete | Helm allows the same release name in two namespaces, but **this chart** puts the release name into cluster-scoped objects (`ClusterRole`/`ClusterRoleBinding` `jhub-prod-user-scheduler`). Keep z2jh release names unique **cluster-wide**. |
| 11 | [[Helm_Release_Identity_and_Storage_EN#3. Where Helm stores the release\|Releases §3]] (§6 "release metadata is stored in Secrets") | Incomplete | The Secret stores the **whole release**: the chart (templates and defaults), your values, the rendered manifest, hooks and status. That is why rollback works offline. It also means anyone allowed to read Secrets in the namespace can read your values (for example OAuth client secrets). Storage is selectable with `HELM_DRIVER`. |
| 12 | [[Helm_Version_Compatibility_EN#6. Chart version is not application version\|Versions §6]] (§4 `appVersion`) | Improved | The hypothetical table was replaced with real data. Chart 4.0.0 and 4.1.0 both ship JupyterHub 5.2.1, and the hub image is tagged with the **chart** version (`quay.io/jupyterhub/k8s-hub:4.4.3`), not with `appVersion` 5.5.3. |
| 13 | [[Helm_Version_Compatibility_EN#5. Real chart metadata\|Versions §5]] (§4 `kubeVersion`) | Incomplete | Helm **enforces** this constraint and refuses to install (the error text was verified). The `-0` suffix lets pre-release and vendor builds such as `1.30.2-gke.…` match. |
| 14 | [[Helm_Version_Compatibility_EN#3. Compatibility rules\|Versions §3]] (§4 Helm ↔ Kubernetes) | Made concrete | The official table rows are now included: Helm 4.1.x → Kubernetes 1.35–1.32 and Helm 4.3.x → 1.37–1.34. Helm gives no forward-compatibility guarantee. |
| 15 | [[Helm_Version_Compatibility_EN#3. Compatibility rules\|Versions §3]] (§4 kubectl skew) | Missing nuance | In HA clusters with mixed API-server versions, the supported kubectl range narrows. |
| 16 | [[Helm_Repositories_and_Charts_EN#2. Chart layout\|Charts §2]] (§3 chart tree) | Incomplete | The real z2jh 4.4.3 layout is now shown: it has no `charts/`, has `files/`, `README.md` and `.helmignore`, and keeps its templates in sub-folders. Other charts may also have `crds/`, `Chart.lock`, `NOTES.txt` and `_helpers.tpl`. |
| 17 | [[Helm_Values_and_Rendering_EN#6. Render offline with helm template\|Values §6–7]] (§5 `helm template`) | Incomplete | It runs client-side only: `lookup` returns nothing and `.Capabilities` uses defaults. Helm 4's `helm template` has no `--validate` flag. `helm upgrade --install --dry-run=client` still reads release history from the cluster (verified), so for server-side validation use `--dry-run=server`. |
| 18 | [[Helm_Repositories_and_Charts_EN#5. Find chart versions\|Charts §5]] (§5 `helm search repo`) | Missing | It searches the **locally cached** index, so run `helm repo update` first. Pre-releases are hidden unless you add `--devel`. |
| 19 | [[Helm_History_Rollback_and_Uninstall_EN#3. Inspect values and manifests\|History §3]] (§9/§11 `helm get values`) | Incomplete | Without `--all` it shows only user-supplied values; `--all` shows the computed values. `--revision N` selects an older revision. |
| 20 | [[Helm_History_Rollback_and_Uninstall_EN#4. Roll back\|History §4]] (§9 rollback) | Missing | The revision argument is optional (omitted or `0` means the previous revision). The chart comes from the stored release, so no repository is needed. CRDs are not rolled back. |
| 21 | [[Helm_History_Rollback_and_Uninstall_EN#6. Uninstall\|History §6]] (§9 uninstall) | Made precise | For z2jh, the Helm-managed PVC **`hub-db-dir` (the hub database) is deleted**. Runtime user pods and PVCs (`claim-<user>`), the namespace and CRDs are not. Release Secrets are deleted unless you pass `--keep-history`. |
| 22 | [[Helm_Release_Identity_and_Storage_EN#4. Several releases of one chart\|Releases §4]] (§8 `helm list` output) | Incomplete | The real columns are added (`UPDATED`, `STATUS`, `APP VERSION`). Helm 4 lists releases in every state by default; Helm 3 listed only deployed and failed ones. |
| 23 | [[Helm_Release_Identity_and_Storage_EN#5. Why one namespace per z2jh release\|Releases §5]] (§8 coexistence) | Missing | `proxy-public` is a `LoadBalancer` Service by default, so every release requests its own external load balancer or IP. |
| 24 | [[Helm_Automation_with_Ansible_EN#2. The kubernetes.core tasks\|Automation §2]] (§10 Ansible) | Missing | An example `kubernetes.core.helm` task was added. The module calls the `helm` binary, so check that your collection version supports Helm 4. |
| 25 | Section 6 above (§12 chain) | Ambiguous | "Helm installation" could mean installing Helm itself. It now reads `helm upgrade --install`. |

## 9. References

- [Helm documentation](https://helm.sh/docs/)
- [Using Helm](https://helm.sh/docs/intro/using_helm/)
- [Zero to JupyterHub: Tools](https://z2jh.jupyter.org/en/latest/resources/tools.html)
- [Zero to JupyterHub: Setup](https://z2jh.jupyter.org/en/latest/jupyterhub/installation.html)
- [JupyterHub Helm chart repository](https://hub.jupyter.org/helm-chart/)
