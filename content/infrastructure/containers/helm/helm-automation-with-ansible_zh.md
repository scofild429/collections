---
title: "III.D.09 用 Ansible 自动化 Helm"
unlisted: true
permalink: infra/helm/helm_automation_with_ansible_zh
---

[[helm-automation-with-ansible_en|III.D.09 English]] · [[infrastructure/containers/helm/index|III.D.00 Helm]] · [[helm-overview_zh|III.D.01 Helm 总览]]

在自动化的基础设施中，要显式固定每个版本和每个标识，让 playbook 每次都运行同样的 `helm upgrade --install`。本篇给出要固定的变量、对应的 `kubernetes.core` 任务，以及选择版本和推出变更的顺序。Ansible 本身见 [[ansible-overview_zh|III.A.01 Ansible 总览]]。

## 1. 把每个版本固定为变量

下面的名字是**示例性的、用户自定义的 Ansible 变量**，并不是 Helm 或 JupyterHub 的内置选项：

```yaml
kubernetes_version: "1.35.0"   # 目标集群（要去检查，不要假设）
kubectl_version: "1.35.0"      # 与 API 服务器相差 ±1 个次版本以内
helm_version: "4.1.0"          # 4.1.x 支持 Kubernetes 1.35–1.32

jupyterhub_chart_repo_name: "jupyterhub"
jupyterhub_chart_repo: "https://hub.jupyter.org/helm-chart/"
jupyterhub_chart_version: "4.4.3"
jupyterhub_release_name: "jhub-prod"
jupyterhub_namespace: "jupyter-prod"
jupyterhub_values_file: "files/config-prod.yaml"
```

`jupyterhub_release_name` 保存 Helm release 的标识，让自动化每次都沿用它（[[helm-release-identity-and-storage_zh#1. 什么标识一个 release|III.D.06 release 标识]]）。它不是 chart 的设置。版本搭配遵循[[helm-version-compatibility_zh#3. 兼容性规则|III.D.03 兼容性规则]]。

## 2. kubernetes.core 任务

```yaml
- name: Register the JupyterHub chart repository
  kubernetes.core.helm_repository:
    name: "{{ jupyterhub_chart_repo_name }}"
    repo_url: "{{ jupyterhub_chart_repo }}"

- name: Install or upgrade JupyterHub
  kubernetes.core.helm:
    name: "{{ jupyterhub_release_name }}"                 # release 名
    chart_ref: "{{ jupyterhub_chart_repo_name }}/jupyterhub"
    chart_version: "{{ jupyterhub_chart_version }}"       # --version
    release_namespace: "{{ jupyterhub_namespace }}"       # --namespace
    create_namespace: true                                # --create-namespace
    values_files:
      - "{{ jupyterhub_values_file }}"                    # --values
    wait: true
```

- `kubernetes.core.helm` 在目标主机上运行 `helm` 可执行文件，所以该主机需要装有你固定的 Helm 版本。
- 确认你的 `kubernetes.core` 集合版本已针对你所用的 Helm 主版本测试过（Helm 4 改了 `--atomic`/`--force` 的名字；旧名字仍可用，但有警告）。
- 用模块的 `kubeconfig`/`context` 选项，或 `K8S_AUTH_*` 环境变量，固定目标集群。
- 安装集合：[[ansible-collections_zh#5. 安装集合与角色|III.A.12 安装集合]]。模块文档：[`kubernetes.core.helm`](https://docs.ansible.com/ansible/latest/collections/kubernetes/core/helm_module.html)。

## 3. 推荐顺序

1. 确定实际的 Kubernetes 版本和目标上下文（`kubectl version`、`kubectl config current-context`）。
2. 选择兼容的 kubectl 版本（±1 个次版本）。
3. 选择兼容的 Helm 版本（官方版本偏差表，`n-3`）。
4. 选择兼容的 JupyterHub chart 版本（`kubeVersion`），并阅读它的更新日志和升级说明。
5. 只为该 chart 版本准备**你的覆盖值**，并校验它们（`helm template` 或 `--dry-run=server`；见 [[helm-values-and-rendering_zh|III.D.05 Values 与渲染]]）。
6. 一次性定好 release 名和命名空间，保存为变量，并始终沿用。
7. 升级 chart 之前备份 hub 数据库和用户数据。
8. 在应用到生产之前，先在非生产 release（`jhub-test`）上用相同的 chart 版本和类似的 values 测试升级。
9. 升级生产环境，验证（`helm status`、`kubectl get pods`），并准备好上一个修订号以便 `helm rollback`（[[helm-history-rollback-and-uninstall_zh#4. 回滚|III.D.08 回滚]]）。
