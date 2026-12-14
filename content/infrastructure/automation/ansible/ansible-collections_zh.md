---
title: "III.A.12 Ansible 集合"
unlisted: true
permalink: infra/ansible/ansible_collections_zh
---

[[ansible-collections_en|III.A.12 English]] · [[infrastructure/automation/ansible/index|III.A.00 Ansible]] · [[ansible-overview_zh|III.A.01 Ansible 总览]]

集合（collection）是一个有名字、有版本的 Ansible 内容包：角色、模块和插件都在同一个 `namespace.collection` 名字之下。本篇介绍集合包含什么、其内容如何命名、Ansible 如何解析短名称、如何用 `ansible-galaxy` 安装集合和角色、不同集合的内容如何组合，以及一个 HPC 集合的设计示例。对应海报面板 O 中关于集合的一半。

![III.A.07 海报面板 O：角色、include 与集合（英文）](ansible_summary_a3_page2.svg)

## 1. 什么是集合

**集合**把 Ansible 内容打包，便于安装、版本管理和复用。它可以包含**角色、模块、过滤器、lookup、清单插件、playbook 以及其他受支持的组件**。`ansible-core` 只自带 `ansible.builtin`；其他内容都要从 Galaxy 或其他来源安装（第 5 节）。

集合名示例：

```text
mylab.infrastructure
```

集合的源码树可以是这样：

```text
mylab-infrastructure/
├── galaxy.yml
├── README.md
├── roles/
│   ├── webserver/
│   │   ├── tasks/main.yml
│   │   └── handlers/main.yml
│   ├── database/
│   └── monitoring/
├── plugins/
│   ├── modules/
│   │   ├── inspect_network.py
│   │   └── configure_rdma.py
│   ├── filter/
│   └── inventory/
└── playbooks/
```

安装到集合搜索路径下之后，目录层级按惯例是：

```text
ansible_collections/
└── mylab/
    └── infrastructure/
        ├── roles/
        ├── plugins/
        └── ...
```

`inspect_network` 和 `configure_rdma` 是**假设的自定义模块**，并不是 Ansible 中一定存在的模块。

## 2. 集合内的完全限定名

| 内容 | 完全限定名 |
|---|---|
| 集合本身 | `mylab.infrastructure` |
| webserver 角色 | `mylab.infrastructure.webserver` |
| monitoring 角色 | `mylab.infrastructure.monitoring` |
| 自定义网络检查模块 | `mylab.infrastructure.inspect_network` |
| 自定义 RDMA 模块 | `mylab.infrastructure.configure_rdma` |

角色和模块的名字都遵循 `namespace.collection.item` 的模式（模块的形式见 [[ansible-modules_zh#2. 完全限定集合名（FQCN）|III.A.05 FQCN]]）。

## 3. 集合是必需的吗？

**不是。**你可以在项目的 `roles/` 目录中编写独立角色（[[ansible-roles_zh#2. 角色目录结构|III.A.11 角色目录结构]]）。也可以从配置好的本地模块路径（例如项目的 `library/` 目录）加载自定义模块。

当你想在多个项目或团队之间一致地**版本化、共享和分发**相关内容时，集合才特别有用。

## 4. 名称解析：FQCN 还是 collections 关键字

**显式 FQCN（推荐）：**

```yaml
- name: Allow HTTP
  community.general.ufw:
    rule: allow
    port: "80"
```

`ufw` 来自哪里毫无歧义。

**为短名称设置集合搜索列表：**

```yaml
---
- name: Configure firewall
  hosts: servers
  collections:
    - community.general

  tasks:
    - name: Allow HTTP
      ufw:
        rule: allow
        port: "80"
```

`collections:` 影响的是 **Ansible 如何解析短名称**，它**不会**安装集合。

一条特别重要的规则：

> play 的 `collections:` 搜索列表**不会自动继承**给该 play 所调用角色中的任务。

需要时，角色可以在 `meta/main.yml` 中声明自己的搜索列表：

```yaml
---
collections:
  - community.general
  - ansible.posix
```

集合内的角色会自动把自己所在的集合放进搜索范围。为避免意外，在共享的自动化内容中**模块、角色和插件都优先使用 FQCN**。

## 5. 安装集合与角色

主要的命令行工具是 **`ansible-galaxy`**。

安装集合：

```bash
ansible-galaxy collection install community.general
ansible-galaxy collection install ansible.posix
ansible-galaxy collection list
```

安装独立角色：

```bash
ansible-galaxy role install geerlingguy.nginx
ansible-galaxy role list
```

注意命名上的区别：

- `geerlingguy.nginx`：通常是**传统 Galaxy 角色**的名字（`author.role`）。
- `mylab.infrastructure.webserver`：**集合中的角色**（`namespace.collection.role`）。

在依赖文件 `requirements.yml` 中声明依赖：

```yaml
---
collections:
  - name: community.general
  - name: ansible.posix

roles:
  - name: geerlingguy.nginx
```

从依赖文件安装：

```bash
ansible-galaxy install -r requirements.yml
```

面板 O 的版本用 `ansible-galaxy collection install -r requirements.yml` 安装三个集合，覆盖了大部分 HPC 和 Kubernetes 工作：

| 集合 | 常用模块 |
|---|---|
| `ansible.posix` | `sysctl`、`mount`、`authorized_key`、`firewalld` |
| `community.general` | `modprobe`、`timezone`、`nmcli`、`lvol` |
| `kubernetes.core` | `k8s`、`k8s_info`、`helm`（[[helm-automation-with-ansible_zh\|III.D.09 Helm 自动化]]） |

为了可重现，**固定并测试版本**，确保与你的 Ansible Core 版本和目标平台兼容。集合还可以在其 `galaxy.yml` 元数据中声明对其他**集合的依赖**。

> **依赖的区别：**安装集合并不一定会安装运行其模块所需的外部 Python 包、操作系统软件包、厂商 SDK 或其他前提条件。

## 6. 跨集合组合内容

| 组合 | 是否支持 | 例子 |
|---|---|---|
| Playbook → 模块 | 是 | 任务直接调用 `ansible.builtin.apt` |
| Playbook → 角色 | 是 | `roles: [mylab.infrastructure.webserver]` |
| 角色 → 模块 | 是 | 角色任务调用 `community.general.ufw` |
| 角色 A → 角色 B | 是 | `include_role` / `import_role` / 角色依赖 |
| 集合 A 中的角色 → 集合 B 中的模块 | 是 | `mylab.hpc.rdma_setup` 调用 `ansible.builtin.apt` |
| 集合 A 中的角色 → 集合 B 中的角色 | 是 | 用对方角色的 FQCN 做 `include_role` |
| 集合 → 集合依赖 | 是 | 在 `galaxy.yml` 中声明依赖 |
| 模块 → 角色 | 不是常规支持的模式 | 模块执行操作；编排属于任务、角色和 playbook |

**一个角色可以使用多个集合中的模块：**

```yaml
# roles/webserver/tasks/main.yml
---
- name: Install Nginx using a built-in module
  ansible.builtin.apt:
    name: nginx
    state: present

- name: Configure firewall using a community module
  community.general.ufw:
    rule: allow
    port: "80"
    proto: tcp
```

角色不必属于任何一个模块所在的集合。**但被引用的集合仍然必须在控制节点上可用**，模块在主机端的要求也必须满足。

**一个角色可以调用另一个集合中的角色：**

```yaml
---
- name: Run a monitoring role
  ansible.builtin.include_role:
    name: anotherteam.monitoring.agent
```

这种跨集合调用要求 `anotherteam.monitoring` 已安装或可以被解析。这个名字是假设的。

**一个 playbook 可以组合许多集合：**

```yaml
---
- name: Prepare servers
  hosts: servers
  become: true

  roles:
    - mylab.infrastructure.webserver
    - mylab.infrastructure.monitoring

  tasks:
    - name: Install iperf3
      ansible.builtin.apt:
        name: iperf3
        state: present

    - name: Allow iperf3's default TCP port
      community.general.ufw:
        rule: allow
        port: "5201"
        proto: tcp
```

这里两个角色在两个任务之前运行，因为 play 级别的 `roles:` 先于 `tasks:` 运行（[[ansible-play-execution-and-results_zh#1. 一个 play 内的执行顺序|III.A.06 一个 play 内的执行顺序]]）。

```mermaid
flowchart LR
    P["Playbook"] --> RA["mylab.hpc.rdma_setup 角色"]
    P --> T["直接写的任务"]
    RA --> A["ansible.builtin.apt"]
    RA --> U["community.general.ufw"]
    RA --> RB["anotherteam.monitoring.agent 角色"]
    T --> S["ansible.builtin.service"]
```

**要点：**只要依赖已安装且兼容，一个角色就可以使用其他命名空间发布的模块和角色。

## 7. 设计一个集合：HPC 与 RoCE 示例

假设一个 HPC 环境有 Ubuntu 计算节点、支持 RDMA 的网卡（RNIC），以及支持 RoCE 的以太网交换机。你可以**设计**一个名为 `mylab.hpc` 的集合：

```text
mylab-hpc/
├── galaxy.yml
├── roles/
│   ├── node_base/
│   │   └── tasks/main.yml
│   ├── rdma_setup/
│   │   └── tasks/main.yml
│   ├── network_test/
│   │   └── tasks/main.yml
│   └── switch_config/
│       └── tasks/main.yml
└── plugins/
    └── modules/
        ├── inspect_rnic.py
        └── inspect_roce.py
```

这些角色和自定义模块名只是**示意**，并不是已发布的集合。

| 目标 | 角色 | 可能用到的 Ansible 构件 |
|---|---|---|
| 基础设置 | `mylab.hpc.node_base` | `apt`、`copy`、`service` |
| RDMA 软件设置 | `mylab.hpc.rdma_setup` | `apt`、`template`、自定义检查模块 |
| 网络测试 | `mylab.hpc.network_test` | `command`、register 的结果、断言 |
| 交换机配置 | `mylab.hpc.switch_config` | 厂商支持的集合、API、网络模块 |

Playbook 可以是：

```yaml
---
- name: Configure HPC compute nodes
  hosts: hpc_nodes
  become: true
  roles:
    - mylab.hpc.node_base
    - mylab.hpc.rdma_setup
    - mylab.hpc.network_test

- name: Configure RoCE switches
  hosts: switches
  roles:
    - mylab.hpc.switch_config
```

概念上的流程：

```mermaid
flowchart TD
    P["HPC 部署 playbook"] --> H["计算节点 play"]
    P --> S["交换机 play"]
    H --> B["node_base 角色"]
    H --> R["rdma_setup 角色"]
    H --> N["network_test 角色"]
    S --> SC["switch_config 角色"]
    B --> OS["Linux 软件包 / 文件 / 服务模块"]
    R --> RDMA["RDMA 配置与检查"]
    N --> TEST["iperf3 与 RDMA 验证任务"]
    SC --> V["厂商 CLI、NETCONF 或 API 模块"]
```

**网络方面的提醒：**RoCE 需要硬件和网络的专门支持。PFC、ECN、QoS 和交换机缓冲区的配置取决于厂商和操作系统。普通的 Linux 软件包模块无法配置交换机 ASIC。请使用兼容的厂商模块或受支持的接口；不要假设每台以太网交换机都提供相同的自动化 API。主机和交换机之间必须一致的配置列在 [[roce-configuration-and-troubleshooting_zh#4. 必须一致的配置|IV.K.06 RoCE 必须一致的配置]]中。

## 8. 参考资料

- [Ansible — Using collections in a playbook](https://docs.ansible.com/ansible/latest/collections_guide/collections_using_playbooks.html)
- [Ansible — Developing collections](https://docs.ansible.com/ansible/latest/dev_guide/developing_collections.html)
- [Ansible — Galaxy user guide](https://docs.ansible.com/ansible/latest/galaxy/user_guide.html)
