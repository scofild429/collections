---
title: "III-D-09 用 Ansible 自动化 Helm"
unlisted: true
permalink: infra/helm/helm_automation_with_ansible_zh
---

[[helm-automation-with-ansible_en|III-D-09 English]] · [[infrastructure/helm/index|III-D Helm]] · [[helm-overview_zh|III-D-01 Helm 总览]]

当部署软件的是脚本而不是人时，每次的结果都应该一样。办法是：把每个版本号和每个名字都写成固定的值（**固定**，pin），让 Ansible playbook 每次运行同样的 `helm upgrade --install`。这一篇讲要固定哪些值、对应的 `kubernetes.core` 任务，以及挑选版本和推出变更的顺序。Ansible 本身见 [[ansible-overview_zh|III-A-01 Ansible 总览]]。

## 1. 把每个版本固定为变量

下面的名字是 **你自己定义的示例 Ansible 变量**。Helm 和 JupyterHub 并不认识它们：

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

`jupyterhub_release_name` 保存这次 Helm 安装的名字（**release**），让 playbook 每次都用同一个（[[helm-release-identity-and-storage_zh#1. 什么标识一个 release|III-D-06 release 标识]]）。它不是 chart 的设置。哪些版本能搭配在一起，要遵循 [[helm-version-compatibility_zh#3. 兼容性规则|III-D-03 兼容性规则]]。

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

- `kubernetes.core.helm` 在目标机器上运行 `helm` 程序，所以那台机器需要装有你固定的 Helm 版本。
- 确认你用的 `kubernetes.core` 集合版本已经和你的 Helm 主版本一起测试过。（Helm 4 改了 `--atomic`/`--force` 的名字；旧名字仍然能用，但会打印警告。）
- 用模块的 `kubeconfig`/`context` 选项，或者 `K8S_AUTH_*` 环境变量，固定它要连的集群。
- 安装集合见 [[ansible-collections_zh#5. 安装集合与角色|III-A-12 安装集合]]；模块文档见 [`kubernetes.core.helm`](https://docs.ansible.com/ansible/latest/collections/kubernetes/core/helm_module.html)。

## 3. 推荐顺序

1. 查清集群实际运行的是哪个 Kubernetes 版本，以及你现在连的是哪个集群（`kubectl version`、`kubectl config current-context`）。
2. 挑一个合适的 kubectl 版本（最多差一个次版本）。
3. 挑一个合适的 Helm 版本（Helm 官方的对照表，`n-3`）。
4. 挑一个合适的 JupyterHub chart 版本（`kubeVersion`），并读一读它的更新列表和升级说明。
5. 针对这个 chart 版本，**只写你要改的设置**，并检查它们（`helm template` 或 `--dry-run=server`；见 [[helm-values-and-rendering_zh|III-D-05 Values 与渲染]]）。
6. 一次定好 release 名和命名空间，存成变量，以后一直用它们。
7. 升级 chart 之前，备份 hub 数据库和用户数据。
8. 真正动手之前，先在一个测试安装（`jhub-test`）上，用同样的 chart 版本和类似的设置试一次升级。
9. 升级真正的（生产）安装，检查它（`helm status`、`kubectl get pods`），并把上一个修订号记在手边，以便 `helm rollback`（[[helm-history-rollback-and-uninstall_zh#4. 回滚|III-D-08 回滚]]）。
