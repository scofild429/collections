---
title: "III-A-12 Ansible 集合"
unlisted: true
permalink: infra/ansible/ansible_collections_zh
---

[[ansible-collections_en|III-A-12 English]] · [[infrastructure/ansible/index|III-A Ansible]] · [[ansible-overview_zh|III-A-01 Ansible 总览]]

**集合**（collection）是一包 Ansible 附加内容，比如角色、模块和插件，用一个名字（`namespace.collection`）和一个版本号一起发布。大家就是用集合来分享 Ansible 内容的，有点像应用的安装包。

这一篇依次讲：集合里装着什么，里面的东西怎样命名；Ansible 怎样弄清短名字指的是什么；怎样用 `ansible-galaxy` 安装集合和角色；不同集合的东西怎样拼在一起；最后是一个 HPC 集合的设计示例。这一篇对应海报面板 O 中讲集合的那一半。

![III-A-07 海报面板 O：角色、include 与集合（英文）](ansible_summary_a3_page2.svg)

## 1. 什么是集合

**集合** 把 Ansible 内容打成一包，方便安装、标版本和重复使用。它可以包含 **角色、模块、过滤器、lookup、清单插件、playbook 和其他部件**。`ansible-core` 只自带 `ansible.builtin`；其他一切都要从 Galaxy（Ansible 的公共仓库）或别的地方安装（第 5 节）。

集合名示例：

```text
mylab.infrastructure
```

一个集合的源码树可能长这样：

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

装进 Ansible 找集合的文件夹之后，布局通常是：

```text
ansible_collections/
└── mylab/
    └── infrastructure/
        ├── roles/
        ├── plugins/
        └── ...
```

`inspect_network` 和 `configure_rdma` 是为这个例子 **编出来的自定义模块**；Ansible 里并没有它们。

## 2. 集合内的完全限定名

| 内容 | 完全限定名 |
|---|---|
| 集合本身 | `mylab.infrastructure` |
| webserver 角色 | `mylab.infrastructure.webserver` |
| monitoring 角色 | `mylab.infrastructure.monitoring` |
| 自定义网络检查模块 | `mylab.infrastructure.inspect_network` |
| 自定义 RDMA 模块 | `mylab.infrastructure.configure_rdma` |

对角色和模块来说，这些名字都遵循 `namespace.collection.item` 的模式（模块的写法见 [[ansible-modules_zh#2. 完全限定集合名（FQCN）|III-A-05 FQCN]]）。

## 3. 集合是必需的吗？

**不是。**你可以在项目的 `roles/` 文件夹里单独写一个角色（[[ansible-roles_zh#2. 角色目录结构|III-A-11 角色目录结构]]）。也可以从本地文件夹加载你自己的模块，比如项目的 `library/` 文件夹。

当你想在多个项目或团队之间，用同样的方式给相关内容 **标版本、分享和分发** 时，集合才真正划算。

## 4. 名称解析：FQCN 还是 collections 关键字

**显式 FQCN（推荐）：**

```yaml
- name: Allow HTTP
  community.general.ufw:
    rule: allow
    port: "80"
```

`ufw` 来自哪里，一点疑问都没有。

**一份用来找短名字的集合列表：**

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

`collections:` 只改变 **Ansible 去哪里找短名字**。它 **不会** 安装任何东西。

一条容易让人栽跟头的规则：

> play 的 `collections:` 列表 **不会传给** 这个 play 所用角色里的任务。

需要时，角色可以在 `meta/main.yml` 里声明自己的搜索列表：

```yaml
---
collections:
  - community.general
  - ansible.posix
```

集合里的角色会自动在自己的集合里找。为了不出意外，在你要分享的任何东西里，**模块、角色和插件都用全名（FQCN）**。

## 5. 安装集合与角色

主要的命令是 **`ansible-galaxy`**。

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

注意名字上的区别：

- `geerlingguy.nginx`：通常是一个 **老式的 Galaxy 角色**（`author.role`）。
- `mylab.infrastructure.webserver`：**集合里的一个角色**（`namespace.collection.role`）。

在依赖文件 `requirements.yml` 里列出你的项目需要什么：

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

面板 O 的版本用 `ansible-galaxy collection install -r requirements.yml` 安装三个集合。它们覆盖了大部分 HPC 和 Kubernetes 工作：

| 集合 | 常用模块 |
|---|---|
| `ansible.posix` | `sysctl`、`mount`、`authorized_key`、`firewalld` |
| `community.general` | `modprobe`、`timezone`、`nmcli`、`lvol` |
| `kubernetes.core` | `k8s`、`k8s_info`、`helm`（[[helm-automation-with-ansible_zh\|III-D-09 Helm 自动化]]） |

想每次得到同样的结果，就 **固定版本并测试它们**，确保和你的 Ansible Core 版本以及目标系统配得上。一个集合也可以在它的 `galaxy.yml` 文件里列出它需要的其他集合。

> **注意：**安装一个集合，并不一定会把它的模块运行时需要的 Python 包、系统软件包、厂商工具包或其他东西也装上。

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
| 模块 → 角色 | 不是常规用法 | 模块做单件事；把多件事组织起来是任务、角色和 playbook 的活 |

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

角色不必和它用到的模块属于同一个集合。但 **那些集合必须装在控制机上**，模块在受管机器上需要的依赖也必须装好。

**一个角色可以调用另一个集合中的角色：**

```yaml
---
- name: Run a monitoring role
  ansible.builtin.include_role:
    name: anotherteam.monitoring.agent
```

要让这一招管用，`anotherteam.monitoring` 必须已经装好（或者能用别的办法找到）。这个名字是编的。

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

这里两个角色在两个任务之前运行，因为 play 级别的 `roles:` 先于 `tasks:` 运行（[[ansible-play-execution-and-results_zh#1. 一个 play 内的执行顺序|III-A-06 一个 play 内的执行顺序]]）。

```mermaid
flowchart LR
    P["Playbook"] --> RA["mylab.hpc.rdma_setup 角色"]
    P --> T["直接写的任务"]
    RA --> A["ansible.builtin.apt"]
    RA --> U["community.general.ufw"]
    RA --> RB["anotherteam.monitoring.agent 角色"]
    T --> S["ansible.builtin.service"]
```

**要点：**一个角色可以使用别人发布的模块和角色，只要它们装好了，并且和你的版本配得上。

## 7. 设计一个集合：HPC 与 RoCE 示例

假设你在运行一个 HPC 集群：Ubuntu 计算机器、支持 RDMA（快速的直接内存传输）的网卡（这种网卡叫 RNIC），以及支持 RoCE（以太网上的 RDMA）的以太网交换机。你可以 **设计** 一个叫 `mylab.hpc` 的集合：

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

这些角色和模块名只是 **例子**；并没有发布过这样的集合。

| 目标 | 角色 | 可能用到的 Ansible 部件 |
|---|---|---|
| 基础设置 | `mylab.hpc.node_base` | `apt`、`copy`、`service` |
| RDMA 软件设置 | `mylab.hpc.rdma_setup` | `apt`、`template`、你自己写的检查模块 |
| 网络测试 | `mylab.hpc.network_test` | `command`、保存下来的结果、断言 |
| 交换机设置 | `mylab.hpc.switch_config` | 交换机厂商的集合、API、网络模块 |

playbook 可以是：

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

它们怎样拼在一起：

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

**关于网络的一句提醒：**RoCE 需要硬件和网络本身的支持。PFC、ECN、QoS 和交换机缓冲区怎样设置，取决于交换机厂商和它的操作系统。普通的 Linux 软件包模块没法配置交换机的芯片。请用交换机厂商支持的模块或接口，不要以为每台以太网交换机都能用同样的方式自动化。主机和交换机之间必须一致的设置列在 [[roce-configuration-and-troubleshooting_zh#4. 必须一致的配置|IV-L-06 RoCE 必须一致的配置]]中。

## 8. 参考资料

- [Ansible — Using collections in a playbook](https://docs.ansible.com/ansible/latest/collections_guide/collections_using_playbooks.html)
- [Ansible — Developing collections](https://docs.ansible.com/ansible/latest/dev_guide/developing_collections.html)
- [Ansible — Galaxy user guide](https://docs.ansible.com/ansible/latest/galaxy/user_guide.html)
