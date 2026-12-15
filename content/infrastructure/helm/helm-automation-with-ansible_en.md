---
title: "III-D-09 Helm with Ansible"
permalink: infra/helm/helm_automation_with_ansible_en
---

[[helm-automation-with-ansible_zh|III-D-09 中文版]] · [[infrastructure/helm/index|III-D Helm]] · [[helm-overview_en|III-D-01 Helm Overview]]

When a script deploys your software instead of a person, the result should be the same every time. The way to get there: write down every version number and every name as a fixed value (**pin** it), and let an Ansible playbook run the same `helm upgrade --install` on every run. This page shows which values to pin, the matching `kubernetes.core` tasks, and the order in which to pick versions and roll out a change. Ansible itself is explained in [[ansible-overview_en|III-A-01 Ansible Overview]].

## 1. Pin every version as a variable

The names below are **example Ansible variables you define yourself**. Helm and JupyterHub don't know them:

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

`jupyterhub_release_name` stores the name of the Helm installation (the **release**) so the playbook uses the same one every time ([[helm-release-identity-and-storage_en#1. What identifies a release|III-D-06 release identity]]). It isn't a chart setting. Which versions go together follows [[helm-version-compatibility_en#3. Compatibility rules|III-D-03 the compatibility rules]].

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

- `kubernetes.core.helm` runs the `helm` program on the target machine, so that machine needs the Helm version you pinned.
- Check that your version of the `kubernetes.core` collection has been tested with your Helm major version. (Helm 4 renamed `--atomic`/`--force`; the old names still work but print a warning.)
- Fix which cluster it talks to with the module's `kubeconfig`/`context` options, or with the `K8S_AUTH_*` environment variables.
- Installing the collection: [[ansible-collections_en#5. Installing collections and roles|III-A-12 Installing collections]]. Module docs: [`kubernetes.core.helm`](https://docs.ansible.com/ansible/latest/collections/kubernetes/core/helm_module.html).

## 3. Recommended order

1. Find out which Kubernetes version the cluster really runs, and which cluster you're pointed at (`kubectl version`, `kubectl config current-context`).
2. Pick a kubectl version that fits (at most one minor version away).
3. Pick a Helm version that fits (Helm's official table, `n-3`).
4. Pick a JupyterHub chart version that fits (`kubeVersion`), and read its list of changes and upgrade notes.
5. Write **only the settings you change** for that chart version and check them (`helm template` or `--dry-run=server`; see [[helm-values-and-rendering_en|III-D-05 Values and Rendering]]).
6. Choose the release name and namespace once, store them as variables and always use those.
7. Back up the hub database and user data before upgrading the chart.
8. Try the upgrade on a test installation (`jhub-test`) with the same chart version and similar settings before doing it for real.
9. Upgrade the real (production) installation, check it (`helm status`, `kubectl get pods`), and keep the previous revision number handy for `helm rollback` ([[helm-history-rollback-and-uninstall_en#4. Roll back|III-D-08 roll back]]).
