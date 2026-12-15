---
title: "III-D-08 Rollback, Uninstall"
permalink: infra/helm/helm_history_rollback_and_uninstall_en
---

[[helm-history-rollback-and-uninstall_zh|III-D-08 中文版]] · [[infrastructure/helm/index|III-D Helm]] · [[helm-overview_en|III-D-01 Helm Overview]]

This page is about looking after an installation (a **release**) once it's running. Every change creates a numbered **revision**, like a saved version of a document. You can look at older revisions and go back to one (**roll back**). And uninstalling removes what Helm put there, but not everything the application created along the way. This page covers steps ⑨ and ⑩ of the workflow poster.

![III-D-02 Helm workflow poster: step ⑨ upgrade, history and rollback; step ⑩ uninstall](helm-workflow-a3.svg)

## 1. Upgrade a release

Upgrade or change the settings of the production release, and **only** that one. Always give the same name, namespace, pinned version and values files:

```bash
helm upgrade jhub-prod jupyterhub/jupyterhub \
  --namespace jupyter-prod \
  --version 4.4.3 \
  --values config-prod.yaml \
  --cleanup-on-fail
```

What the command does inside, and its options, are in [[helm-install-and-upgrade_en#4. What helm upgrade --install does, step by step|III-D-07 Install and Upgrade]]. Give **all** your `-f` files every time: using `-f` quietly throws away any values you set earlier with `--set` ([[helm-values-and-rendering_en#5. A classic mistake|III-D-05 a classic mistake]]).

## 2. Revision history

**Every** `helm upgrade` or `helm rollback` that reaches the cluster creates a new revision, even if nothing changed. Failed attempts are recorded too.

Here's a **made-up history** of a release that was first installed with chart 4.2.0 (independent of the multiple-releases example in [[helm-release-identity-and-storage_en#4. Several releases of one chart|III-D-06 Release Identity]], where `jhub-prod` started at 4.4.3):

| Revision | Chart | Status | Operation (`helm history` DESCRIPTION) |
|---:|---|---|---|
| 1 | jupyterhub-4.2.0 | superseded | Install complete |
| 2 | jupyterhub-4.4.3 | superseded | Upgrade complete (chart upgrade) |
| 3 | jupyterhub-4.4.3 | superseded | Upgrade complete (configuration change) |
| 4 | jupyterhub-4.4.3 | failed | Upgrade "jhub-prod" failed: … (bad configuration) |
| 5 | jupyterhub-4.4.3 | **deployed** | Rollback to 3 |

```mermaid
flowchart LR
    R1["rev 1<br/>install 4.2.0<br/>superseded"] --> R2["rev 2<br/>upgrade chart 4.4.3<br/>superseded"] --> R3["rev 3<br/>change values<br/>superseded"] --> R4["rev 4<br/>change values<br/>failed"] --> R5["rev 5<br/>rollback to 3<br/>deployed"]
```

Helm only keeps the last `--history-max` revisions (10 by default); see [[helm-install-and-upgrade_en#3. Other arguments you should know|III-D-07 other arguments]].

## 3. Inspect values and manifests

```bash
helm history jhub-prod -n jupyter-prod
helm get values   jhub-prod -n jupyter-prod              # user-supplied values of the current revision
helm get values   jhub-prod -n jupyter-prod --all        # computed values (defaults + overrides)
helm get values   jhub-prod -n jupyter-prod --revision 3 # values of an older revision
helm get manifest jhub-prod -n jupyter-prod              # what Helm applied
helm get all      jhub-prod -n jupyter-prod              # values, manifest, hooks and notes together
```

## 4. Roll back

Roll back to revision 3:

```bash
helm rollback jhub-prod 3 -n jupyter-prod          # omit the number (or use 0) for "previous revision"
```

What to know about rolling back:

- **A rollback creates a new revision** (revision 5 above), which is a copy of revision 3's chart and settings. Helm reads both from what it stored in the cluster, so it doesn't need to reach the chart repository ([[helm-release-identity-and-storage_en#3. Where Helm stores the release|III-D-06 where Helm stores the release]]).
- **Rollback takes the same safety options as upgrade:** `--wait`, `--timeout`, `--cleanup-on-fail`, `--dry-run`, `--history-max`, `--force-replace`, `--no-hooks`.
- **You can only roll back to revisions that still exist.** With the default `--history-max 10`, a release at revision 25 can only go back as far as revision 16.
- **A Helm rollback brings back Kubernetes objects, not data.** It doesn't bring back what's in a database (the hub's SQLite file in `hub-db-dir`, or an external PostgreSQL), files in users' PVCs, CRDs, or things outside the cluster (DNS, OAuth apps). JupyterHub may change the layout of its database during an upgrade, so back up before upgrading the chart and read the z2jh upgrade notes.

## 5. Stuck pending operations

If Helm is interrupted halfway (you press Ctrl-C, or an automated job times out), the newest revision can get stuck in `pending-install`, `pending-upgrade` or `pending-rollback`. Later commands then refuse with "another operation (install/upgrade/rollback) is in progress". Check with `helm history`, then roll back to the last `deployed` revision. If it's the very first install that got stuck, uninstall it.

## 6. Uninstall

```bash
helm uninstall jhub-prod -n jupyter-prod
helm uninstall jhub-prod -n jupyter-prod --keep-history   # keep the release Secrets (status: uninstalled)
```

What happens to each part of a z2jh (Zero to JupyterHub) release:

| Item | After `helm uninstall` |
|---|---|
| All objects in the release manifest: Deployments, Services, ConfigMaps, Secrets, RBAC, … | **Deleted** |
| **PVC `hub-db-dir`** (hub database: users, tokens, server state). It is part of the manifest and has no `helm.sh/resource-policy: keep`. | **Deleted.** Whether the underlying disk survives depends on the PV's `reclaimPolicy` (dynamically provisioned volumes usually use `Delete`; only `Retain` keeps the data). |
| Release Secrets `sh.helm.release.v1.jhub-prod.v*` | **Deleted**, unless you pass `--keep-history` |
| User server pods `jupyter-<user>` and user PVCs `claim-<user>`, created later by the hub itself (KubeSpawner) | **Not** deleted, because Helm didn't create them |
| The namespace (even if made with `--create-namespace`) | **Not** deleted |
| CRDs installed from a chart's `crds/` directory | **Not** deleted |

Check what happens to the storage, and make backups, before you remove a production release. To remove everything, user data included, delete the namespace after uninstalling: `kubectl delete namespace jupyter-prod`. There's no undo for this.
