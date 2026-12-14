---
title: "III.D.00 Helm"
permalink: infra/helm/index
cssclasses: [reading-index]
---

Helm fetches a Kubernetes application package (a chart), combines its defaults with your values, renders the manifests and applies them. It records a release that you can inspect, upgrade, roll back and uninstall. The example uses `jupyterhub/jupyterhub` 4.4.3 as release `jhub-prod` in namespace `jupyter-prod`, checked against Helm 4.3.2 on 2026-11-27.

- **[[helm-overview_en|III.D.01 Helm Overview]]** — Review [[infrastructure/containers/kubernetes/index|III.C.00 Kubernetes objects]] and learn how charts, values, releases and revisions fit together. Use the poster map, command reference and checks against the actual chart. [[helm-overview_zh|III.D.01 Helm 总览]]
- **[III.D.02 A3 workflow poster (SVG)](helm-workflow-a3.svg)** — Trace steps 1–6 on the workstation before installing anything. Steps 7–10 apply to the cluster.
- **[[helm-version-compatibility_en|III.D.03 Version Compatibility]]** — Confirm the target cluster and check compatibility across Kubernetes, kubectl, Helm, the chart and the application.
- **[[helm-repositories-and-charts_en|III.D.04 Repositories and Charts]]** — Find a specific chart version in a repository and inspect its contents.
- **[[helm-values-and-rendering_en|III.D.05 Values and Rendering]]** — Write just the overrides, check which values win and compare `helm template` with `--dry-run=server`.
- **[[helm-release-identity-and-storage_en|III.D.06 Release Identity and Storage]]** — Identify the release and the Secret that stores its state. Compare several releases side by side.
- **[[helm-install-and-upgrade_en|III.D.07 Install and Upgrade]]** — Work through each argument of `helm upgrade --install`, trace the operation and verify the result. Try the same sequence in [[k8s-milvus-on-kind-with-helm_en|I.H.03 a local Helm deployment on kind]].
- **[[helm-history-rollback-and-uninstall_en|III.D.08 History, Rollback and Uninstall]]** — Inspect revisions, roll back a release, recover from a stuck operation and check what remains after uninstalling.
- **[[helm-automation-with-ansible_en|III.D.09 Automation with Ansible]]** — Use an [[infrastructure/automation/ansible/index|III.A.00 Ansible]] playbook to repeat the workflow. Pin each version and identifier, then roll out the change in order.
