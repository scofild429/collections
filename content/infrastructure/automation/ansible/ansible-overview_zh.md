---
title: "III.A.01 Ansible 总览"
unlisted: true
permalink: infra/ansible/ansible_overview_zh
---

[[ansible-overview_en|III.A.01 English]] · [[infrastructure/automation/ansible/index|III.A.00 Ansible]]

Ansible 从一台控制节点配置许多机器。你用 YAML 描述期望的状态，Ansible 通过 SSH 把小程序（模块）推送到目标机器上运行，再收回结果。本篇说明这些部分如何组合在一起，以及每一部分在哪篇笔记里详细讲解；同时把两页 **Ansible Usage Summary** 海报的每个面板对应到讲解它的笔记。

![III.A.02 Ansible 使用速览海报第 1 页：面板 A–E（英文）](ansible_summary_a3_page1.svg)

## 1. Ansible 如何工作

海报面板 A 展示了整个系统：**一台控制节点把工作推送给许多受管节点**。

**控制节点**是运行 Ansible 的机器（Linux、macOS 或 WSL）。只有它需要安装 `ansible-core` 和 Python；在 Ubuntu 上可以[[ubuntu-pipx-python-applications_zh#3. 用 pipx 安装 Ansible|VII.D.02 用 pipx 安装 Ansible]]。项目的输入都是纯文本文件，放在 Git 里管理：

| 输入 | 内容 | 详见 |
|---|---|---|
| `ansible.cfg` | 设置：默认清单、远程用户、forks、become、角色路径、SSH 选项 | [[ansible-configuration_zh\|III.A.10 配置]] |
| `inventory/` | 管理**谁**：主机和组，以及 `group_vars/`、`host_vars/` 中的变量 | [[ansible-inventory-and-connections_zh\|III.A.03 清单]] |
| `playbook.yml` | 做**什么**：把主机映射到任务的 play；每个任务调用一个模块 | [[ansible-playbook-anatomy_zh\|III.A.04 Playbook 结构]] |
| `roles/` | 可复用的任务、handler、模板、文件和默认变量的组合 | [[ansible-roles_zh\|III.A.11 角色]] |
| 集合（collections） | 打包好的模块和插件：`ansible.builtin`、`ansible.posix`、`kubernetes.core` … | [[ansible-collections_zh\|III.A.12 集合]] |
| vault 文件 | 加密的变量（机密），只在运行期间于内存中解密 | [[ansible-variables-jinja2-and-vault_zh#5. 用 Ansible Vault 保护机密\|III.A.09 Vault]] |

不写 playbook 也可以临时（ad hoc）运行一个模块：`ansible kube_node -m ansible.builtin.ping`。

**执行引擎 `ansible-playbook` 按步骤工作**（海报上的编号 ① 到 ⑦）：

1. 加载**设置**：`ansible.cfg`、环境变量、命令行参数。
2. 构建**清单**，合并每台主机的**变量**。
3. 解析 **playbook**；对每个 **play**，把 `hosts:` 解析成主机列表。
4. 用 `setup` 模块**收集 facts**（除非 `gather_facts: false`）。
5. 对每个**任务**、在每台主机上（默认 5 个 **fork** 并行）：用 Jinja2 渲染参数，判断 `when`，发送模块。
6. 收集每台主机的 **JSON 结果**（ok、changed 或 failed）；处理 `register` 和 `notify`。
7. 运行被通知的 **handler**，然后打印 **PLAY RECAP**。

**受管节点**只需要 SSH 和 Python。模块代码和参数通过 SSH（默认连接方式）传过去，需要时用 `become`（sudo）提权。在每个节点上，模块（1）比较当前状态与期望状态，（2）只修改不一致的部分，（3）返回 JSON：ok、changed、failed、skipped 或 unreachable。之后临时文件被删除：不会留下任何安装，也没有常驻的代理进程。这就是海报上三个标签的含义：**无代理（agentless）**、**推送模型（push model）**、**幂等（idempotent）**。

## 2. 基本构件

Ansible 有几种相关的构件，但它们解决的是**不同的问题**：

| 概念 | 是什么 | 做什么 | 编程类比 |
|---|---|---|---|
| **模块（Module）** | 一个功能单元 | 执行一个操作（安装软件包、复制文件、配置设备） | 函数 / API 操作 |
| **任务（Task）** | 对一个模块的调用，带参数和其他任务设置 | 描述一个期望的动作 | 函数调用 |
| **角色（Role）** | 可复用、有固定结构的一组任务及配套内容 | 实现一个配置流程 | 可复用的应用组件 |
| **集合（Collection）** | 有名字、有版本的 Ansible 内容包 | 组织和分发模块、角色、插件等 | 库 / 软件包 |
| **Playbook** | 包含若干 play 的 YAML 编排文档 | 选择主机，并把任务和角色组合起来 | 主程序 / 编排 |

**关键关系：**

> **Playbook 使用角色和任务 → 任务调用模块 → 集合打包角色、模块和插件。**

模块和角色可以来自**不同的集合**。角色**不必**放在集合里，playbook 也**不必**使用角色。

```mermaid
flowchart TD
    P["Playbook"] --> R["角色"]
    P --> T1["直接写的任务"]
    R --> T2["角色中的任务"]
    T1 --> M1["调用模块"]
    T2 --> M2["调用模块"]
    C["集合：namespace.collection"] -. "可以打包" .-> R
    C -. "可以提供" .-> M1
    C -. "可以提供" .-> M2
```

**注意：**虚线表示*打包与名称解析*，不表示执行。集合本身**不是**可执行的流程。

## 3. 什么在哪里执行

集合**存放在控制节点上**。Ansible 在控制节点读取 playbook 和角色，并解析所需的模块和插件名称。对于常规的 Linux 目标，常见的执行路径如下：

```mermaid
sequenceDiagram
    participant U as 管理员
    participant C as Ansible 控制节点
    participant H as 受管 Linux 主机
    U->>C: ansible-playbook site.yml
    C->>C: 解析 playbook，加载角色
    C->>C: 解析模块和集合
    C->>H: 建立连接（通常是 SSH）
    C->>H: 用任务参数运行模块
    H-->>C: 返回结果（changed、failed、数据）
    C-->>U: 显示汇总
```

**例外：**并非所有模块都在受管主机上执行。许多网络自动化模块在**控制节点**上运行，通过 CLI、NETCONF 或厂商 API 与交换机、路由器通信。本地动作、委派的任务和插件也有各自的执行方式（[[ansible-inventory-and-connections_zh#5. 连接与传输|III.A.03 连接]]）。

各层的职责：

| 层 | 例子 | 职责 |
|---|---|---|
| 编排 | Playbook、play、任务顺序 | 配置哪些主机、哪些流程 |
| 复用 | 角色 | 多步骤配置如何组织 |
| 操作 | 模块 | 执行哪个动作或状态变更 |
| 分发 / 名称解析 | 集合 | 相关的 Ansible 内容打包在哪里 |
| 传输 | SSH、网络 CLI、NETCONF、HTTP API | 动作如何到达受管系统 |
| 受管系统 | Ubuntu 主机、以太网交换机、存储设备 | 配置和观测在哪里生效 |

## 4. 海报导览

海报共两页 A3，两页的颜色含义相同：**1 元数据**（灰）、**2 操作：模块 + 参数**（蓝）、**3 执行：关键字**（橙）、**4 能力：ATTRIBUTES**（紫），另外还有**清单**、**变量**和**机密**。海报依据 2026-11-13 核对的 ansible-core 2.21 文档；用 `ansible --version` 查看你自己的版本。

![III.A.07 Ansible 使用速览海报第 2 页：面板 F–Q（英文）](ansible_summary_a3_page2.svg)

| 面板 | 主题 | 详见 |
|---|---|---|
| A | Ansible 如何工作 | 本篇第 1 节 |
| B | 清单 | [[ansible-inventory-and-connections_zh\|III.A.03 清单与连接]] |
| C | Playbook 结构、关键字层级 | [[ansible-playbook-anatomy_zh\|III.A.04 Playbook 结构]] |
| D | 四部分模型；模块属性 | [[ansible-playbook-anatomy_zh#3. 四部分模型\|III.A.04 Playbook 结构]]；[[ansible-modules_zh#7. 属性：模块支持什么\|III.A.05 模块]] |
| E | 一次运行的步骤 | [[ansible-play-execution-and-results_zh\|III.A.06 Play 执行与结果]] |
| F、G、H | 内置模块、高价值模块、`ansible-doc` | [[ansible-modules_zh\|III.A.05 模块]] |
| I、J | 任务关键字；block、rescue、always | [[ansible-task-keywords-and-error-handling_zh\|III.A.08 任务关键字与错误处理]] |
| K、L、M | 变量、Jinja2、Vault | [[ansible-variables-jinja2-and-vault_zh\|III.A.09 变量、Jinja2 与 Vault]] |
| N | `ansible.cfg` | [[ansible-configuration_zh\|III.A.10 配置]] |
| O | 角色、include、集合 | [[ansible-roles_zh\|III.A.11 角色]]；[[ansible-collections_zh\|III.A.12 集合]] |
| P、Q | 命令行、好习惯 | [[ansible-command-line_zh\|III.A.13 命令行]] |

两页也合在一个 PDF 里，便于打印：[[ansible_summary.pdf|III.A.14 ansible_summary.pdf]]。

## 5. 阅读顺序

1. [[ansible-inventory-and-connections_zh|III.A.03 清单与连接]]：管理哪些主机，Ansible 怎样连到它们。
2. [[ansible-playbook-anatomy_zh|III.A.04 Playbook 结构]]：playbook 里有什么，任务中的四类行。
3. [[ansible-modules_zh|III.A.05 模块]]：任务调用的操作。
4. [[ansible-play-execution-and-results_zh|III.A.06 Play 执行与结果]]：playbook 运行时发生了什么。
5. [[ansible-task-keywords-and-error-handling_zh|III.A.08 任务关键字与错误处理]]：控制任务何时、如何、以谁的身份运行。
6. [[ansible-variables-jinja2-and-vault_zh|III.A.09 变量、Jinja2 与 Vault]]：因主机而异的数据，以及机密。
7. [[ansible-configuration_zh|III.A.10 配置]]：`ansible.cfg`，以及哪个设置生效。
8. [[ansible-roles_zh|III.A.11 角色]]：可复用的流程。
9. [[ansible-collections_zh|III.A.12 集合]]：打包、安装和组合内容。
10. [[ansible-command-line_zh|III.A.13 命令行]]：各个命令，以及每次变更的安全流程。

控制节点的 SSH 密钥准备见 [[ssh-key-mesh-for-ansible-and-hpc_zh|VI.D.03 用于 Ansible 与 HPC 的 SSH 密钥网]]。Helm release 也可以由 Ansible 驱动：[[helm-automation-with-ansible_zh|III.D.09 用 Ansible 自动化 Helm]]，属于 [[helm-overview_zh|III.D.01 Helm 笔记]]。

## 6. 何时创建哪种构件

| 你需要…… | 创建 / 使用…… | 原因 |
|---|---|---|
| 一次性安装软件包或配置服务 | **任务 + 现有模块** | 最小的有用构件 |
| 在许多服务器上重复一套多步骤配置 | **角色** | 复用流程、变量、handler、模板 |
| 实现现有模块都不支持的操作 | **自定义模块** | 暴露一个新的、定义清晰的操作 |
| 在多个项目间分发若干相关的角色 / 模块 | **集合** | 命名空间、版本、依赖、发布 |
| 按顺序把角色应用到选定的主机组 | **Playbook** | 基础设施编排 |

建议的学习顺序：

1. **模块：**学习输入、输出、幂等性和 FQCN。
2. **任务与 playbook：**学习 `hosts`、`become`、清单、`when`、`register` 和 handler。
3. **角色：**把重复的任务提炼成可复用组件。
4. **集合：**安装依赖，理解命名空间，打包自定义自动化内容。
5. **进阶组合：**角色依赖、`include_role`、`import_role` 和测试。

## 7. 常见误解

每行给出纠正，链接指向详细说明。

| 误解 | 纠正 |
|---|---|
| “角色就是一个大模块。” | 不完全对。**模块执行一个操作**；**角色编排任务**并提供配置资源（[[ansible-roles_zh#1. 什么是角色\|III.A.11 角色]]）。 |
| “是集合在执行角色。” | 不是。**集合负责打包和命名内容**；Ansible 执行的是 playbook 或角色引用的任务（第 2 节）。 |
| “每个角色都必须放在集合里。” | 不是。独立角色完全有效，而且用得很广（[[ansible-collections_zh#3. 集合是必需的吗？\|III.A.12 集合]]）。 |
| “模块只能在它所在集合的角色里使用。” | 不是。角色可以调用任何已安装、可解析、兼容的集合中的模块，最好用 FQCN（[[ansible-collections_zh#6. 跨集合组合内容\|III.A.12 组合]]）。 |
| “`collections:` 关键字会安装集合。” | 不会。它只定义短名称的搜索范围；安装内容靠 `ansible-galaxy`（[[ansible-collections_zh#4. 名称解析：FQCN 还是 collections 关键字\|III.A.12 名称解析]]）。 |
| “安装集合就装好了全部运行时依赖。” | 不一定。目标端的软件包、Python 库、SDK 和凭据可能需要另外准备（[[ansible-collections_zh#5. 安装集合与角色\|III.A.12 安装]]）。 |
| “模块总是通过 SSH 在受管 Linux 机器上执行。” | 不是。连接插件、委派、本地任务和网络模块支持多种执行方式（第 3 节）。 |

## 8. 速查

```text
Module:      ansible.builtin.apt
Task:        - name: Install a package
               ansible.builtin.apt: ...
Role:        mylab.infrastructure.webserver
Collection:  mylab.infrastructure
Playbook:    site.yml

PLAYBOOK
  ├── 调用 ROLE
  │     └── 运行 TASK
  │            └── 调用 MODULE
  └── 也可以直接运行 TASK

COLLECTION = 可以提供 ROLES + MODULES + PLUGINS 的包/命名空间
```

**一句话总结：模块执行操作；角色组织操作；集合打包可复用的 Ansible 内容；playbook 在多台主机上编排这一切。**

这些笔记中的图用 Mermaid 编写，以文本形式保存，便于修改；Quartz 和 Obsidian 都能渲染。
