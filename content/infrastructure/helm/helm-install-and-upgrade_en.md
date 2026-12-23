---
title: "III-D-07 Install and Upgrade"
permalink: infra/helm/helm_install_and_upgrade_en
---

[[helm-install-and-upgrade_zh|III-D-07 中文版]] · [[infrastructure/helm/index|III-D Helm]] · [[helm-overview_en|III-D-01 Helm Overview]]

`helm upgrade --install` is the one command you need, both for the first installation and for every change after it.

This page explains each part of the command that z2jh (Zero to JupyterHub) recommends, the other options worth knowing and exactly what Helm does when you run it: what happens on a first install, what happens on an upgrade (steps ⓐ–ⓗ), and how success and failure look. It ends with how to check the result. It covers steps ⑦ and ⑧ of the workflow poster.

![III-D-02 Helm workflow poster: step ⑦ helm upgrade --install with steps ⓐ–ⓗ, and step ⑧ verify](helm-workflow-a3.svg)

## 1. The command

The general form:

```bash
helm upgrade --install RELEASE_NAME REPOSITORY_ALIAS/CHART_NAME \
  --namespace NAMESPACE \
  --version CHART_VERSION \
  --values VALUES_FILE
```

Example (the form the z2jh documentation recommends):

```bash
helm upgrade --install --cleanup-on-fail \
  jhub-prod jupyterhub/jupyterhub \
  --namespace jupyter-prod \
  --create-namespace \
  --version 4.4.3 \
  --values config-prod.yaml
```

The values file `config-prod.yaml` is shown in [[helm-values-and-rendering_en#1. Write only your overrides|III-D-05 Values and Rendering]].

## 2. Every argument in the example

| Argument | Example | Meaning and notes |
|---|---|---|
| `helm` | `helm` | The Helm program on your machine |
| `upgrade` | `upgrade` | Create a **new revision** of an existing release |
| `--install` / `-i` | — | If there's no release with this name in the namespace yet, **install** it instead. So the same command works the first time and every time after, and running it twice does no harm. |
| `--cleanup-on-fail` | — | If an **upgrade** fails, delete the things *that upgrade newly created*. It does **nothing on a first install**. |
| `RELEASE_NAME` (1st positional) | `jhub-prod` | The name you give this installation; use the same one in every later command ([[helm-release-identity-and-storage_en#1. What identifies a release\|III-D-06 release identity]]) |
| `ALIAS/CHART` (2nd positional) | `jupyterhub/jupyterhub` | Which chart: your short name for the repository, then the chart's name in it. Could also be a local folder (`./jupyterhub`), a `.tgz` file, a URL or an `oci://` address. |
| `--namespace` / `-n` | `jupyter-prod` | The release's namespace: where Helm keeps its records (as Secrets) and where the objects go (unless a template sets its own). Without it, Helm uses the namespace of your current kubectl context. |
| `--create-namespace` | — | Only on a first install: create the namespace if it doesn't exist. Helm doesn't look after it afterwards, and `helm uninstall` doesn't delete it. |
| `--version` | `4.4.3` | The **chart** version, or a version range (`^4.4.0`, `~4.4`). Not the Helm version, and not the app's version. Leave it out and you get the newest stable version, which can change from one day to the next, so always pin it. |
| `--values` / `-f` | `config-prod.yaml` | Your own settings; you can give several ([[helm-values-and-rendering_en#2. Values precedence\|III-D-05 values precedence]]) |

`--cleanup-on-fail` isn't a rollback: it doesn't undo changes to things that already existed. It has no effect on a first install because `helm install` has no such option.

## 3. Other arguments you should know

| Argument | Default | Meaning |
|---|---|---|
| `--timeout` | `5m0s` | Maximum time for **each** Kubernetes operation, such as a hook Job or `--wait`. For big images, raise it: `--timeout 10m`. |
| `--wait[=watcher\|legacy\|hookOnly]` | `hookOnly` | Helm 4: when the flag is omitted, Helm waits only for hooks. `--wait` alone (= `watcher`) also waits until Deployments, Pods, PVCs and Services are ready, up to `--timeout`. |
| `--wait-for-jobs` | off | With `--wait`: also wait for Jobs to complete |
| `--rollback-on-failure` | off | If the command fails, undo it. This is Helm 4's name for Helm 3's `--atomic`; the old name still works, with a warning. |
| `--history-max` | `10` | Number of revisions kept. Older revision Secrets are deleted and can no longer be rolled back to. `0` means unlimited. |
| `--server-side=true\|false\|auto` | install: `true`, upgrade: `auto` | Helm 4: apply objects with Kubernetes server-side apply. `auto` keeps the method used by the previous revision. |
| `--force-conflicts` | off | With server-side apply: take over fields that another field manager (for example someone's `kubectl edit`) owns |
| `--force-replace` | off | Helm 4 name of Helm 3's `--force` (the old name still works, with a warning): delete and recreate resources that cannot be updated. Disruptive. |
| `--take-ownership` | off | Adopt existing resources that Helm did not create. Normally Helm refuses with "invalid ownership metadata". |
| `--description` | — | Free text stored on the revision (shown in `helm history`) |
| `--kube-context`, `--kubeconfig` | current | **Global** flags: pin the target cluster explicitly. Strongly recommended in scripts. |
| `--devel` | off | Allow pre-release chart versions when `--version` is not given |
| `--repo URL` | — | Use a repository URL directly instead of an alias |

**Why `--timeout` matters for z2jh.** The chart runs a pre-install/pre-upgrade **image-puller hook** (`hook-image-puller` DaemonSet plus `hook-image-awaiter` Job) that waits until user images are pulled on all nodes. If images are big or networks slow, 5 minutes may not be enough.

**What `--rollback-on-failure` undoes.** On the **install path** it uninstalls the release. On the **upgrade path** it rolls back to the last successful revision. It implies `--wait=watcher`.

The values flags (`--set*`, `--reuse-values`, `--reset-then-reuse-values`, `--reset-values`) are in [[helm-values-and-rendering_en#3. Values flags on upgrade|III-D-05 Values and Rendering]], and `--dry-run` in [[helm-values-and-rendering_en#7. Validate on the server with a dry run|III-D-05 server-side validation]]. Hooks are described in [Chart hooks](https://helm.sh/docs/topics/charts_hooks/); all flags in the [`helm upgrade` reference](https://helm.sh/docs/helm/helm_upgrade/).

## 4. What `helm upgrade --install` does, step by step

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

Steps ⓐ–ⓓ happen on your own computer; ⓔ–ⓗ go through the cluster's API server. An error in ⓐ–ⓓ stops the command before anything is written to the cluster.

```text
1. Resolve the target
   kubeconfig/context + namespace; read release history (Secrets labelled owner=helm, name=jhub-prod)
2. Decide the path
   no release with this name → INSTALL path; release exists → UPGRADE path
   (if the latest revision is pending-*, Helm refuses: "another operation is in progress")
3. Load the chart
   jupyterhub-4.4.3.tgz from the local cache or the repository URL in index.yaml
4. Merge values
   chart defaults ⊕ (previous values?) ⊕ -f files ⊕ --set
5. Validate
   values.schema.json; Chart.yaml kubeVersion against the API server version
6. Render
   templates → manifests (+ NOTES.txt); the release name/namespace go into .Release.*
7. Record revision
   (install path + --create-namespace: create the namespace first, because the record lives in it)
   new Secret sh.helm.release.v1.jhub-prod.vN with status pending-install / pending-upgrade
8. Pre-hooks
   pre-install / pre-upgrade hooks (z2jh: hook-image-puller + hook-image-awaiter), each ≤ --timeout
9. Apply
   create/update/delete objects via the API server (server-side apply by default for new installs in Helm 4)
10. Wait
   only with --wait / --rollback-on-failure: until resources are ready, ≤ --timeout
11. Post-hooks
   post-install / post-upgrade hooks
12. Finalise
   success → revision N = deployed, N-1 = superseded, prune beyond --history-max, print NOTES
   failure → revision N = failed; then --cleanup-on-fail (upgrade path) deletes newly created objects,
   or --rollback-on-failure uninstalls (install path) / rolls back (upgrade path)
```

If it fails, whatever was already created stays, unless one of the two clean-up options removes it. So a failed first install leaves its objects and a `failed` revision behind.

`helm upgrade` *without* `--install` needs an existing release; otherwise it fails with `has no deployed releases` / `not found`. `helm install` on its own fails if the name already exists. `helm upgrade --install` handles both cases, which is why it's the standard command for deployments you want to repeat or automate.

## 5. Verify the installation

```bash
helm list -n jupyter-prod
helm status jhub-prod -n jupyter-prod            # status, revision, NOTES
helm get notes jhub-prod -n jupyter-prod
kubectl get pods,svc,pvc,ingress -n jupyter-prod
kubectl get events -n jupyter-prod --sort-by=.lastTimestamp
kubectl get all -n jupyter-prod
```

Despite its name, `kubectl get all` does **not** show everything. It lists pods, services and the controllers, but not PVCs, ConfigMaps, Secrets, Ingresses, NetworkPolicies, ServiceAccounts or permission (RBAC) objects. To see exactly what Helm manages, run `helm get manifest jhub-prod -n jupyter-prod` ([[helm-history-rollback-and-uninstall_en#3. Inspect values and manifests|III-D-08 inspect values and manifests]]).
