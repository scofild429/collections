---
title: "Helm"
permalink: infra/helm/index
---

Helm is the package manager for Kubernetes. It fetches an application package (a chart), merges the chart's defaults with your values, renders Kubernetes manifests and applies them, then records a release that you can upgrade, inspect, roll back and uninstall.

These notes follow one real deployment throughout: the JupyterHub chart `jupyterhub/jupyterhub` 4.4.3, installed as release `jhub-prod` in namespace `jupyter-prod`. They also follow the steps of the [A3 workflow poster](helm-workflow-a3.svg), and were checked against Helm 4.3.2 on 2026-11-27.

中文：从 [[helm-overview_zh|Helm 总览]] 开始；每篇笔记顶部都有中文版链接。

Start with [[helm-overview_en|Helm Overview]]: what Helm does, the vocabulary (chart, values, release, revision), a map of the poster's steps, a command reference, and how the material was checked against Helm and the real chart.

## Prepare

Poster steps 1–6, all on your workstation: nothing is installed in the cluster yet.

1. [[helm-version-compatibility_en|Version Compatibility]] — targeting the right cluster, and Kubernetes, kubectl, Helm, chart and app versions that fit together.
2. [[helm-repositories-and-charts_en|Repositories and Charts]] — where charts come from, what is inside one, and how to find and inspect a version.
3. [[helm-values-and-rendering_en|Values and Rendering]] — writing only your overrides, values precedence, `helm template` and `--dry-run=server`.

## Deploy and operate

Poster steps 7–10, against the cluster.

1. [[helm-release-identity-and-storage_en|Release Identity and Storage]] — what names a release, the Secret where Helm stores it, and several releases side by side.
2. [[helm-install-and-upgrade_en|Install and Upgrade]] — every argument of `helm upgrade --install`, what happens inside it, and how to verify the result.
3. [[helm-history-rollback-and-uninstall_en|History, Rollback and Uninstall]] — revisions, rollback, stuck operations, and what uninstall leaves behind.

## Automate

The same steps, run from a playbook instead of by hand.

1. [[helm-automation-with-ansible_en|Automation with Ansible]] — pinning every version and identifier in a playbook, and the order for rolling out a change.

## Related

Review [[infrastructure/containers/kubernetes/index|Kubernetes objects]], try [[k8s-milvus-on-kind-with-helm_en|a local Helm deployment on kind]], or automate a release with [[infrastructure/automation/ansible/index|Ansible]].
