---
title: "III-D-06 Release Identity"
permalink: infra/helm/helm_release_identity_and_storage_en
---

[[helm-release-identity-and-storage_zh|III-D-06 中文版]] · [[infrastructure/helm/index|III-D Helm]] · [[helm-overview_en|III-D-01 Helm Overview]]

A **release** is one installation of a chart. You can install the same chart several times, and Helm tells the copies apart by name and namespace. This page covers what identifies a release, the rules for naming one, the Secret where Helm keeps a full record of it, and how to run several releases of the same chart side by side. It follows the "Kubernetes cluster: what exists afterwards" panel of the workflow poster.

![III-D-02 Helm workflow poster: the Kubernetes cluster panel, with Helm-managed objects, release Secrets and cluster-scoped objects](helm-workflow-a3.svg)

## 1. What identifies a release

You choose the release name when you install (`helm install NAME …`, `helm upgrade --install NAME …`, or `helm install --generate-name`). It doesn't come from the repository or the chart version. Templates see it as `.Release.Name`, and many charts build it into object names and labels (`app.kubernetes.io/instance: jhub-prod`).

Normally, a release is identified by three things: **(cluster, namespace, release name)**. Use exactly those three for every later `upgrade`, `status`, `history`, `rollback` and `uninstall`. If you forget `-n`, Helm looks in your current context's namespace and says `release: not found`, or worse, installs a *second* copy in `default`.

## 2. Naming rules

Verified with Helm 4.3.2:

- At most **53** characters.
- Must match `^[a-z0-9]([-a-z0-9]*[a-z0-9])?(\.[a-z0-9]([-a-z0-9]*[a-z0-9])?)*$`. In words: only lowercase letters, digits, `-` and `.`; it must start and end with a letter or digit; and each part between dots must also start and end with a letter or digit.

| Name | Result |
|---|---|
| `jhub-prod`, `jhub.prod`, `jhub--prod`, `1jhub` | accepted |
| `Jhub` (uppercase), `jhub_prod` (underscore), `jhub-` (ends with `-`), `jhub.-prod` (segment starts with `-`) | rejected |
| 53 × `a` / 54 × `a` | accepted / rejected |

A chart can be stricter, because it builds object names from the release name. z2jh uses `<release>-user-scheduler` for some permission (RBAC) objects that apply to the whole cluster (section 5). A good habit: short, lowercase, hyphens only, for example `jupyterhub`, `jhub-prod` or `jhub-test`.

## 3. Where Helm stores the release

By default, Helm stores each revision as one Kubernetes **Secret** in the **release's namespace**:

```text
sh.helm.release.v1.jhub-prod.v1     type: helm.sh/release.v1
│       │       │  │         └── release REVISION 1 (not chart version 1, not app version 1)
│       │       │  └──────────── release name
│       │       └─────────────── storage-format version of the record
└───────┴─────────────────────── fixed prefix
```

That Secret holds the **whole release**, compressed and Base64-encoded:

- the chart (templates and default values);
- the values you gave;
- the final, filled-in Kubernetes files;
- hooks, the status, the description and timestamps.

Four things follow from this:

- **`helm rollback` and `helm get` work without the repository.** The old chart is inside the record ([[helm-history-rollback-and-uninstall_en#4. Roll back|III-D-08 roll back]]).
- **Your values are only as private as that Secret.** Anyone who can read Secrets in `jupyter-prod` can read every value you gave, passwords and OAuth secrets included (how Kubernetes Secrets work: [[k8s-configmaps-secrets-and-downward-api_en#3. Secrets|III-C-12 Secrets]]).
- **The record can't be bigger than Kubernetes' object limit of about 1 MiB.** This only matters for very large charts.
- **You can store it elsewhere** with `HELM_DRIVER` (`secret` is the default; `configmap`, `sql` and `memory` are the alternatives). Everyone who manages a release must use the same one.

```bash
kubectl get secrets -n jupyter-prod -l owner=helm     # one Secret per retained revision
helm list -A                                          # releases in all namespaces of the current cluster
helm status  jhub-prod -n jupyter-prod
helm history jhub-prod -n jupyter-prod
```

Always look up the existing release (name **and** namespace) before upgrading.

## 4. Several releases of one chart

From one computer, you can install the same chart version, or different chart versions, into one cluster as **separate releases**:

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

Example output of `helm list -A` (the `UPDATED` column is shortened):

| NAME | NAMESPACE | REVISION | UPDATED | STATUS | CHART | APP VERSION |
|---|---|---:|---|---|---|---|
| jhub-dev | jupyter-dev | 1 | 2026-11-27 10:40 | deployed | jupyterhub-4.2.0 | 5.3.0 |
| jhub-prod | jupyter-prod | 1 | 2026-11-27 10:30 | deployed | jupyterhub-4.4.3 | 5.5.3 |
| jhub-test | jupyter-test | 1 | 2026-11-27 10:35 | deployed | jupyterhub-4.4.3 | 5.5.3 |

That's one Helm program, one repository, one chart name, **two** chart versions and **three** releases. Helm itself is installed only once, on your computer. Each release counts its own revisions.

In Helm 4, `helm list` shows releases in **every** state by default (`deployed`, `failed`, `pending-*`, …). Narrow it down with `--deployed`, `--failed` or `--pending`. Helm 3 only showed deployed and failed releases by default.

Each release can have its own login method, storage, CPU and memory limits, GPU access and so on, because each has its own values file.

## 5. Why one namespace per z2jh release

Chart 4.4.3 gives most of its objects **fixed names that don't include the release name** (the poster's "Helm-managed objects (helm get manifest), with fixed names" box):

- Deployments `hub`, `proxy` and `user-scheduler`
- Services `hub`, `proxy-api` and `proxy-public`
- PVC `hub-db-dir` (the hub database)
- Secret and ConfigMap `hub`
- NetworkPolicies `hub`, `proxy` and `singleuser`
- DaemonSet `continuous-image-puller`, StatefulSet `user-placeholder`, ServiceAccounts, Roles, PodDisruptionBudgets …

So two z2jh releases in **one** namespace would fight over the same objects, and the second install fails with an ownership error. **Different release names aren't enough; use separate namespaces.**

Other shared things to check:

- **Objects that belong to the whole cluster.** The `ClusterRole` and `ClusterRoleBinding` are named `jhub-prod-user-scheduler`, which includes the release name. So two releases both called `jhub`, even in different namespaces, would clash. Give every release a name that's unique in the whole cluster (`jhub-test-…`, `jhub-dev-…` likewise).
- **Access from outside.** `proxy-public` is a `LoadBalancer` Service by default, so every release asks for its own cloud load balancer or IP address (on your own hardware you need MetalLB, a NodePort or an Ingress). Each needs its own host name and TLS certificate.
- **Room.** Machine capacity, GPU quotas, storage classes and the PriorityClasses that user scheduling uses.

**Not part of the release:** while running, the hub (KubeSpawner) creates a Pod `jupyter-<user>` for each user's server and a PVC `claim-<user>` for each home folder. They aren't in Helm's records, so Helm never rolls them back and `helm uninstall` doesn't delete them ([[helm-history-rollback-and-uninstall_en#6. Uninstall|III-D-08 uninstall]]).
