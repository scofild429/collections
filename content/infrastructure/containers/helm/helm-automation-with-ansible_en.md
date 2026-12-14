---
title: "III.D.09 Helm Automation with Ansible"
permalink: infra/helm/helm_automation_with_ansible_en
---

[[helm-automation-with-ansible_zh|III.D.09 中文版]] · [[infrastructure/containers/helm/index|III.D.00 Helm]] · [[helm-overview_en|III.D.01 Helm Overview]]

For automated infrastructure, pin every version and every identifier explicitly and let a playbook run the same `helm upgrade --install` every time. This note shows the variables to pin, the matching `kubernetes.core` tasks, and the order in which to choose versions and roll out a change. Ansible itself is explained in [[ansible-overview_en|III.A.01 Ansible Overview]].

## 1. Pin every version as a variable

The names below are **example, user-defined Ansible variables**, not built-in Helm or JupyterHub options:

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

`jupyterhub_release_name` stores the Helm release identifier so the automation reuses it every time ([[helm-release-identity-and-storage_en#1. What identifies a release|III.D.06 release identity]]). It is not a chart setting. The version pairs follow [[helm-version-compatibility_en#3. Compatibility rules|III.D.03 the compatibility rules]].

## 2. The kubernetes.core tasks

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

- `kubernetes.core.helm` runs the `helm` binary on the target host, so the host needs the Helm version you pinned.
- Check that your `kubernetes.core` collection version is tested with the Helm major version you use (Helm 4 renamed `--atomic`/`--force`; the old names still work with a warning).
- Pin the cluster with the module's `kubeconfig`/`context` options, or with the `K8S_AUTH_*` environment variables.
- Installing the collection: [[ansible-collections_en#5. Installing collections and roles|III.A.12 Installing collections]]. Module docs: [`kubernetes.core.helm`](https://docs.ansible.com/ansible/latest/collections/kubernetes/core/helm_module.html).

## 3. Recommended order

1. Determine the actual Kubernetes version and the target context (`kubectl version`, `kubectl config current-context`).
2. Select a compatible kubectl version (±1 minor).
3. Select a compatible Helm version (official skew table, `n-3`).
4. Select a compatible JupyterHub chart version (`kubeVersion`), and read its changelog and upgrade notes.
5. Prepare **only your overrides** for that chart version and validate them (`helm template` or `--dry-run=server`; see [[helm-values-and-rendering_en|III.D.05 Values and Rendering]]).
6. Choose the release name and namespace once, store them as variables, and always reuse them.
7. Back up the hub database and user data before chart upgrades.
8. Test the upgrade on a non-production release (`jhub-test`) with the same chart version and similar values before applying it to production.
9. Upgrade production, verify it (`helm status`, `kubectl get pods`), and keep the previous revision number ready for `helm rollback` ([[helm-history-rollback-and-uninstall_en#4. Roll back|III.D.08 roll back]]).
