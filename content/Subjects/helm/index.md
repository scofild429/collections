---
title: "Helm"
---

# Helm

Helm is the package manager for Kubernetes. It fetches an application package (a chart), merges the chart's defaults with your values, renders Kubernetes manifests and applies them, then records a release that you can upgrade, inspect, roll back and uninstall. These notes follow one real deployment throughout: the JupyterHub chart `jupyterhub/jupyterhub` 4.4.3, installed as release `jhub-prod` in namespace `jupyter-prod`. They also follow the steps of the A3 workflow poster `helm-workflow-a3.svg`, and were checked against Helm 4.3.2 on 2026-11-27. Every note links to its Chinese version at the top.

中文：从 [[Helm_Overview_ZH|Helm 总览]] 开始；每篇笔记顶部都有中文版链接。

Start with [[Helm_Overview_EN|Helm Overview]]: what Helm does, the vocabulary (chart, values, release, revision), a map of the poster's steps, a command reference, and the review log of the earlier guide.

## Prepare

Poster steps 1–6, all on your workstation: nothing is installed in the cluster yet.

1. [[Helm_Version_Compatibility_EN|Version Compatibility]]: targeting the right cluster, and Kubernetes, kubectl, Helm, chart and app versions that fit together.
2. [[Helm_Repositories_and_Charts_EN|Repositories and Charts]]: where charts come from, what is inside one, and how to find and inspect a version.
3. [[Helm_Values_and_Rendering_EN|Values and Rendering]]: writing only your overrides, values precedence, `helm template` and `--dry-run=server`.

## Deploy and operate

Poster steps 7–10, against the cluster.

1. [[Helm_Release_Identity_and_Storage_EN|Release Identity and Storage]]: what names a release, the Secret where Helm stores it, and several releases side by side.
2. [[Helm_Install_and_Upgrade_EN|Install and Upgrade]]: every argument of `helm upgrade --install`, what happens inside it, and how to verify the result.
3. [[Helm_History_Rollback_and_Uninstall_EN|History, Rollback and Uninstall]]: revisions, rollback, stuck operations, and what uninstall leaves behind.

## Automate

1. [[Helm_Automation_with_Ansible_EN|Automation with Ansible]]: pinning every version and identifier in a playbook, and the order for rolling out a change.

## Related

- [[K8s_Milvus_on_kind_with_Helm_EN|Milvus on kind with Helm]]: a smaller worked example on a local cluster.
- [[K8s_Contexts_Namespaces_and_Pods_EN|Contexts, Namespaces and Pods]]: the kubeconfig contexts that decide which cluster Helm talks to.
- [[Subjects/ansible/index|Ansible]]: the automation tool behind the last note.
