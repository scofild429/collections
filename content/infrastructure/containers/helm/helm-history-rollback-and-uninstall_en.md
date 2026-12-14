---
title: "III.D.08 Helm History, Rollback and Uninstall"
permalink: infra/helm/helm_history_rollback_and_uninstall_en
---

[[helm-history-rollback-and-uninstall_zh|III.D.08 中文版]] · [[infrastructure/containers/helm/index|III.D.00 Helm]] · [[helm-overview_en|III.D.01 Helm Overview]]

Operating a release after it is installed: every change creates a numbered revision, older revisions can be inspected and rolled back to, and an uninstall removes what Helm manages but not everything the application created. This note covers steps ⑨ and ⑩ of the workflow poster.

![III.D.02 Helm workflow poster: step ⑨ upgrade, history and rollback; step ⑩ uninstall](helm-workflow-a3.svg)

## 1. Upgrade a release

Upgrade or reconfigure **only** the production release. Always pass the same name, namespace, pinned version and values files:

```bash
helm upgrade jhub-prod jupyterhub/jupyterhub \
  --namespace jupyter-prod \
  --version 4.4.3 \
  --values config-prod.yaml \
  --cleanup-on-fail
```

What the command does internally, and its flags, are in [[helm-install-and-upgrade_en#4. What helm upgrade --install does, step by step|III.D.07 Install and Upgrade]]. Pass **all** your `-f` files every time: giving `-f` silently drops values that earlier came from `--set` ([[helm-values-and-rendering_en#5. A classic mistake|III.D.05 a classic mistake]]).

## 2. Revision history

**Every** `helm upgrade` or `helm rollback` that reaches the cluster creates a new revision, even when nothing changed. Failed attempts are recorded too.

The following is a **hypothetical history** of a release that was first installed with chart 4.2.0 (independent of the multiple-releases example in [[helm-release-identity-and-storage_en#4. Several releases of one chart|III.D.06 Release Identity]], where `jhub-prod` started at 4.4.3):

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

Helm keeps only the last `--history-max` revisions (default 10); see [[helm-install-and-upgrade_en#3. Other arguments you should know|III.D.07 other arguments]].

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

How rollback behaves:

- **A rollback creates a new revision** (revision 5 above), which is a copy of revision 3's chart and values. Helm reads both from the stored release, so it needs no repository access ([[helm-release-identity-and-storage_en#3. Where Helm stores the release|III.D.06 where Helm stores the release]]).
- **Rollback takes the same safety flags as upgrade:** `--wait`, `--timeout`, `--cleanup-on-fail`, `--dry-run`, `--history-max`, `--force-replace`, `--no-hooks`.
- **Rollback only works for revisions that still exist.** Under the default `--history-max 10`, a release at revision 25 can be rolled back only as far as revision 16.
- **Helm rollback restores Kubernetes objects, not data.** It does not restore database contents (the hub's SQLite file in `hub-db-dir`, an external PostgreSQL), files in users' PVCs, CRDs, or external systems (DNS, OAuth apps). JupyterHub may migrate its database schema during an upgrade, so take backups before chart upgrades and read the z2jh upgrade notes.

## 5. Stuck pending operations

If a Helm process is interrupted (Ctrl-C, CI timeout), the newest revision may stay in `pending-install`, `pending-upgrade` or `pending-rollback`, and later commands refuse with "another operation (install/upgrade/rollback) is in progress". Check with `helm history`, then roll back to the last `deployed` revision. For a stuck first install, uninstall it.

## 6. Uninstall

```bash
helm uninstall jhub-prod -n jupyter-prod
helm uninstall jhub-prod -n jupyter-prod --keep-history   # keep the release Secrets (status: uninstalled)
```

What happens to each part of a z2jh release:

| Item | After `helm uninstall` |
|---|---|
| All objects in the release manifest: Deployments, Services, ConfigMaps, Secrets, RBAC, … | **Deleted** |
| **PVC `hub-db-dir`** (hub database: users, tokens, server state). It is part of the manifest and has no `helm.sh/resource-policy: keep`. | **Deleted.** Whether the underlying disk survives depends on the PV's `reclaimPolicy` (dynamically provisioned volumes usually use `Delete`; only `Retain` keeps the data). |
| Release Secrets `sh.helm.release.v1.jhub-prod.v*` | **Deleted**, unless you pass `--keep-history` |
| User server pods `jupyter-<user>` and user PVCs `claim-<user>`, created at runtime by the hub (KubeSpawner) | **Not** deleted, because they are not Helm-managed |
| The namespace (even if made with `--create-namespace`) | **Not** deleted |
| CRDs installed from a chart's `crds/` directory | **Not** deleted |

Review storage policies and take backups before you remove a production release. To remove everything, including user data, delete the namespace after uninstalling: `kubectl delete namespace jupyter-prod`. This step is irreversible.
