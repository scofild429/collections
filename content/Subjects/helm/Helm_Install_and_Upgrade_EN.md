---
title: "Helm Install and Upgrade"
---

# Helm Install and Upgrade

中文版：[[Helm_Install_and_Upgrade_ZH]] · Overview: [[Helm_Overview_EN|Helm Overview]]

`helm upgrade --install` is the one command for the first deployment and every later one. This note explains every argument of the command recommended by z2jh, the other flags worth knowing, exactly what Helm does inside the command (the install path, the upgrade path, steps ⓐ–ⓗ, success and failure), and how to verify the result. It covers steps ⑦ and ⑧ of the workflow poster.

![Helm workflow poster: step ⑦ helm upgrade --install with steps ⓐ–ⓗ, and step ⑧ verify](helm-workflow-a3.svg)

## 1. The command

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

The values file `config-prod.yaml` is shown in [[Helm_Values_and_Rendering_EN#1. Write only your overrides|Values and Rendering]].

## 2. Every argument in the example

| Argument | Example | Meaning and notes |
|---|---|---|
| `helm` | `helm` | The Helm CLI executable on your machine |
| `upgrade` | `upgrade` | Sub-command: create a **new revision** of an existing release |
| `--install` / `-i` | — | If no release with this name exists in the namespace, **install** it instead. This makes the same command work for the first deployment and every later one (idempotent automation). |
| `--cleanup-on-fail` | — | If an **upgrade** fails, delete the resources *newly created by that upgrade*. It does not undo changes to existing resources (that is not a rollback), and it does **nothing on the install path**, because `helm install` has no such option. |
| `RELEASE_NAME` (1st positional) | `jhub-prod` | Your identifier for this installation; reuse it in every later command ([[Helm_Release_Identity_and_Storage_EN#1. What identifies a release\|release identity]]) |
| `ALIAS/CHART` (2nd positional) | `jupyterhub/jupyterhub` | Chart reference: local repository alias plus the chart name from the repository. Could also be a local directory (`./jupyterhub`), a `.tgz`, a URL or an `oci://` reference. |
| `--namespace` / `-n` | `jupyter-prod` | Release namespace: where the release Secrets live and where namespaced resources go (unless a template sets its own namespace). Without it, Helm uses the kube context's namespace. |
| `--create-namespace` | — | On the install path only: create the namespace if it is missing. Helm does not manage the namespace afterwards, and `helm uninstall` does not delete it. |
| `--version` | `4.4.3` | **Chart** version, or a semver constraint (`^4.4.0`). Not the Helm version and not the application version. If omitted, the latest stable version is used, which is not reproducible, so always pin it. |
| `--values` / `-f` | `config-prod.yaml` | Your overrides; repeatable ([[Helm_Values_and_Rendering_EN#2. Values precedence\|values precedence]]) |

## 3. Other arguments you should know

| Argument | Default | Meaning |
|---|---|---|
| `--timeout` | `5m0s` | Maximum time for **each** Kubernetes operation, such as a hook Job or `--wait`. z2jh runs a pre-install/pre-upgrade **image-puller hook** (`hook-image-puller` DaemonSet plus `hook-image-awaiter` Job) that waits until user images are pulled on all nodes. If images are big or networks slow, raise this, for example `--timeout 10m`. |
| `--wait[=watcher\|legacy\|hookOnly]` | `hookOnly` | Helm 4: when the flag is omitted, Helm waits only for hooks. `--wait` alone (= `watcher`) also waits until Deployments, Pods, PVCs and Services are ready, up to `--timeout`. |
| `--wait-for-jobs` | off | With `--wait`: also wait for Jobs to complete |
| `--rollback-on-failure` | off | Helm 4 name of Helm 3's `--atomic` (the old name still works, with a warning). On failure: **install path** → uninstall the release; **upgrade path** → roll back to the last successful revision. It implies `--wait=watcher`. |
| `--history-max` | `10` | Number of revisions kept. Older revision Secrets are deleted and can no longer be rolled back to. `0` means unlimited. |
| `--server-side=true\|false\|auto` | install: `true`, upgrade: `auto` | Helm 4: apply objects with Kubernetes server-side apply. `auto` keeps the method used by the previous revision. |
| `--force-conflicts` | off | With server-side apply: take over fields that another field manager (for example someone's `kubectl edit`) owns |
| `--force-replace` | off | Helm 4 name of Helm 3's `--force`: delete and recreate resources that cannot be updated. Disruptive. |
| `--take-ownership` | off | Adopt existing resources that Helm did not create. Normally Helm refuses with "invalid ownership metadata". |
| `--description` | — | Free text stored on the revision (shown in `helm history`) |
| `--kube-context`, `--kubeconfig` | current | **Global** flags: pin the target cluster explicitly. Strongly recommended in scripts. |
| `--devel` | off | Allow pre-release chart versions when `--version` is not given |
| `--repo URL` | — | Use a repository URL directly instead of an alias |

The values flags (`--set*`, `--reuse-values`, `--reset-then-reuse-values`, `--reset-values`) are in [[Helm_Values_and_Rendering_EN#3. Values flags on upgrade|Values and Rendering]], and `--dry-run` in [[Helm_Values_and_Rendering_EN#7. Validate on the server with a dry run|server-side validation]]. Hooks are described in [Chart hooks](https://helm.sh/docs/topics/charts_hooks/); all flags in the [`helm upgrade` reference](https://helm.sh/docs/helm/helm_upgrade/).

## 4. What helm upgrade --install does, step by step

```mermaid
flowchart TD
    Q{"Release jhub-prod already exists in jupyter-prod?"}
    Q -- "no" --> I["INSTALL path (first run)<br/>--create-namespace creates the namespace<br/>--cleanup-on-fail has no effect<br/>result becomes revision 1"]
    Q -- "yes" --> U["UPGRADE path (revision N+1)<br/>-f/--set given → only those + defaults<br/>none given → previous values reused<br/>latest revision pending-* → refused"]
    I --> A
    U --> A
    A["ⓐ Load the chart"] --> B["ⓑ Merge values"] --> C["ⓒ Validate"] --> D["ⓓ Render templates"]
    D --> E["ⓔ Record revision N (pending-*)"] --> F["ⓕ Run pre-hooks"] --> G["ⓖ Apply the objects"] --> H["ⓗ Wait, then post-hooks"]
    H --> OK["Success: N deployed, N-1 superseded, prune, print NOTES"]
    H --> FAIL["Failure: N failed; cleanup-on-fail or rollback-on-failure"]
```

Steps ⓐ–ⓓ run locally on your workstation; ⓔ–ⓗ go through the kube-apiserver. An error in ⓐ–ⓓ stops the command before anything is written to the cluster.

```text
1. Resolve the target       kubeconfig/context + namespace; read release history (Secrets labelled owner=helm, name=jhub-prod)
2. Decide the path          no release with this name → INSTALL path   |   release exists → UPGRADE path
                            (if the latest revision is pending-*, Helm refuses: "another operation is in progress")
3. Load the chart           jupyterhub-4.4.3.tgz from the local cache or the repository URL in index.yaml
4. Merge values             chart defaults ⊕ (previous values?) ⊕ -f files ⊕ --set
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

On failure, the objects already applied stay unless one of the two cleanup flags removes them. A failed first install therefore leaves its resources and a `failed` revision behind.

`helm upgrade` *without* `--install` requires an existing release and fails with `has no deployed releases` / `not found` otherwise. `helm install` *without* `upgrade` fails if the name already exists. `helm upgrade --install` covers both cases, which is why it is the standard command for repeatable, automated deployments.

## 5. Verify the installation

```bash
helm list -n jupyter-prod
helm status jhub-prod -n jupyter-prod            # status, revision, NOTES
helm get notes jhub-prod -n jupyter-prod
kubectl get pods,svc,pvc,ingress -n jupyter-prod
kubectl get events -n jupyter-prod --sort-by=.lastTimestamp
kubectl get all -n jupyter-prod
```

`kubectl get all` does **not** show every resource type. It covers pods, services and the workload controllers, but not PVCs, ConfigMaps, Secrets, Ingresses, NetworkPolicies, ServiceAccounts or RBAC objects. To see exactly what Helm manages, run `helm get manifest jhub-prod -n jupyter-prod` ([[Helm_History_Rollback_and_Uninstall_EN#3. Inspect values and manifests|inspect values and manifests]]).
