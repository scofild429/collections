---
title: "III.D.06 Helm Release Identity and Storage"
permalink: infra/helm/helm_release_identity_and_storage_en
---

[[helm-release-identity-and-storage_zh|III.D.06 中文版]] · [[infrastructure/containers/helm/index|III.D.00 Helm]] · [[helm-overview_en|III.D.01 Helm Overview]]

A release is one installation of a chart, and Helm finds it again by its name and namespace. This note covers what identifies a release, the naming rules, the Secret in which Helm stores the whole release, and how to run several releases of the same chart side by side. It follows the "Kubernetes cluster: what exists afterwards" panel of the workflow poster.

![III.D.02 Helm workflow poster: the Kubernetes cluster panel, with Helm-managed objects, release Secrets and cluster-scoped objects](helm-workflow-a3.svg)

## 1. What identifies a release

You choose the release name when you install (`helm install NAME …`, `helm upgrade --install NAME …`, or `helm install --generate-name`). It does not come from the repository or from the chart's version. Templates see it as `.Release.Name`, and many charts embed it in resource names and labels (`app.kubernetes.io/instance: jhub-prod`).

For normal namespace-scoped use, a release is identified by **(cluster, namespace, release name)**. Reuse exactly those identifiers for every later `upgrade`, `status`, `history`, `rollback` and `uninstall`. If you forget `-n`, Helm looks in the current context's namespace and reports `release: not found`, or worse, installs a *second* copy in `default`.

## 2. Naming rules

Verified with Helm 4.3.2:

- At most **53** characters.
- Must match `^[a-z0-9]([-a-z0-9]*[a-z0-9])?(\.[a-z0-9]([-a-z0-9]*[a-z0-9])?)*$`. In words: lowercase letters, digits, `-` and `.`; it must start and end with a letter or digit; every dot-separated segment must also start and end with a letter or digit.

| Name | Result |
|---|---|
| `jhub-prod`, `jhub.prod`, `jhub--prod`, `1jhub` | accepted |
| `Jhub` (uppercase), `jhub_prod` (underscore), `jhub-` (ends with `-`), `jhub.-prod` (segment starts with `-`) | rejected |
| 53 × `a` / 54 × `a` | accepted / rejected |

A chart can impose stricter limits because it builds resource names from the release name. z2jh uses `<release>-user-scheduler` for cluster-scoped RBAC objects (section 5). Practical convention: short, lowercase, hyphens only, for example `jupyterhub`, `jhub-prod` or `jhub-test`.

## 3. Where Helm stores the release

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

- **`helm rollback` and `helm get` work without the repository.** The old chart is inside the record ([[helm-history-rollback-and-uninstall_en#4. Roll back|III.D.08 roll back]]).
- **Your values are only as secret as the Secret.** Anyone who can read Secrets in `jupyter-prod` can read every value you passed, including passwords and OAuth client secrets (how Kubernetes Secrets work: [[k8s-configmaps-secrets-and-downward-api_en#3. Secrets|III.C.12 Secrets]]).
- **The record cannot exceed the Kubernetes object limit of about 1 MiB.** This matters only for very large charts.
- **The storage backend can be changed** with `HELM_DRIVER` (`secret` is the default; `configmap`, `sql` and `memory` are alternatives). All Helm users of a release must use the same driver.

```bash
kubectl get secrets -n jupyter-prod -l owner=helm     # one Secret per retained revision
helm list -A                                          # releases in all namespaces of the current cluster
helm status  jhub-prod -n jupyter-prod
helm history jhub-prod -n jupyter-prod
```

Always find the existing release (name **and** namespace) before upgrading.

## 4. Several releases of one chart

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

Each release can have different authentication, storage, resource limits, GPU access and so on, because each has its own values file.

## 5. Why one namespace per z2jh release

When rendered, chart 4.4.3 creates **fixed, release-independent names** for its namespaced objects (the poster's "Helm-managed objects (helm get manifest), with fixed names" box):

- Deployments `hub`, `proxy` and `user-scheduler`
- Services `hub`, `proxy-api` and `proxy-public`
- PVC `hub-db-dir` (the hub database)
- Secret and ConfigMap `hub`
- NetworkPolicies `hub`, `proxy` and `singleuser`
- DaemonSet `continuous-image-puller`, StatefulSet `user-placeholder`, ServiceAccounts, Roles, PodDisruptionBudgets …

Two z2jh releases in **one** namespace would therefore fight over the same objects. The second install fails with an ownership error. **Different release names alone are not enough; use separate namespaces.**

Other shared things to check:

- **Cluster-scoped objects.** The `ClusterRole` and `ClusterRoleBinding` are named `jhub-prod-user-scheduler`, which includes the release name. So two releases called `jhub` in two namespaces would collide. Keep release names unique across the cluster (`jhub-test-…`, `jhub-dev-…` likewise).
- **External access.** `proxy-public` is a `LoadBalancer` Service by default, so every release requests its own cloud load balancer or IP (on bare metal you need MetalLB, a NodePort or an Ingress). Hostnames and TLS certificates must differ.
- **Capacity.** Node capacity, GPU quotas, storage classes and the PriorityClasses used by user scheduling.

**Not part of the release:** the hub (KubeSpawner) creates a Pod `jupyter-<user>` for each running user server and a PVC `claim-<user>` for each home directory at runtime. They are not in the manifest, so Helm never rolls them back and `helm uninstall` does not delete them ([[helm-history-rollback-and-uninstall_en#6. Uninstall|III.D.08 uninstall]]).
