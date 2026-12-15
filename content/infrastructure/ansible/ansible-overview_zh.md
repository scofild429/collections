---
title: "III-A-01 Ansible 总览"
unlisted: true
permalink: infra/ansible/ansible_overview_zh
---

[[ansible-overview_en|III-A-01 English]] · [[infrastructure/ansible/index|III-A Ansible]]

手工配置十台服务器，就是把同样的命令敲十遍，也多了十次出错的机会。**Ansible** 从一台电脑，也就是 **控制节点**（control node），配置许多机器。你用 YAML 写下每台机器最后应该是什么样子，Ansible 通过 SSH 把小程序（**模块**，module）送到那些机器上运行，再把结果收回来。这一篇讲这些部分怎样组合在一起，以及每一部分在哪篇笔记里细讲。它还把两页 **Ansible Usage Summary** 海报的每个面板对应到讲解它的笔记。

![III-A-02 Ansible 使用速览海报第 1 页：面板 A–E（英文）](ansible_summary_a3_page1.svg)

## 1. Ansible 如何工作

海报面板 A 展示整个系统：**一台控制节点把工作推给许多受管节点**。

**控制节点** 是你运行 Ansible 的那台电脑（Linux、macOS 或 WSL）。只有它需要装 `ansible-core` 和 Python；在 Ubuntu 上见 [[ubuntu-pipx-python-applications_zh#3. 用 pipx 安装 Ansible|VII-D-02 用 pipx 安装 Ansible]]。它用到的输入全是纯文本文件，可以放进 Git 里管理：

| 输入 | 内容 | 详见 |
|---|---|---|
| `ansible.cfg` | 设置：默认清单、登录用户、同时处理几台机器、切换成 root、角色放在哪里、SSH 选项 | [[ansible-configuration_zh\|III-A-10 配置]] |
| `inventory/` | 管 **谁**：机器（主机）和组，以及 `group_vars/`、`host_vars/` 里的变量 | [[ansible-inventory-and-connections_zh\|III-A-03 清单]] |
| `playbook.yml` | 做 **什么**：一个个 play，每个 play 给一些机器一张任务清单；每个任务调用一个模块 | [[ansible-playbook-anatomy_zh\|III-A-04 Playbook 结构]] |
| `roles/` | 可以重复使用的一包任务、handler、模板、文件和默认变量 | [[ansible-roles_zh\|III-A-11 角色]] |
| 集合（collections） | 打包好的模块和插件：`ansible.builtin`、`ansible.posix`、`kubernetes.core` … | [[ansible-collections_zh\|III-A-12 集合]] |
| vault 文件 | 加了密的变量（机密），只在运行时在内存里解密 | [[ansible-variables-jinja2-and-vault_zh#5. 用 Ansible Vault 保护机密\|III-A-09 Vault]] |

要临时做一件小事，不写 playbook 也能直接运行一个模块：`ansible kube_node -m ansible.builtin.ping`。

**主命令 `ansible-playbook` 一步一步地干活**（海报上的编号 ① 到 ⑦）：

1. 加载 **设置**：`ansible.cfg`、环境变量、命令行选项。
2. 建好 **清单**，把每台机器的 **变量** 合并起来。
3. 读 **playbook**；对每个 **play**，把 `hosts:` 变成一份机器名单。
4. 用 `setup` 模块 **收集** 每台机器的 **facts**（除非 `gather_facts: false`）。
5. 对每个 **任务**、在每台机器上（默认一次 5 台，叫 **fork**）：用 Jinja2 填好设置，检查 `when`，把模块发过去。
6. 从每台机器收回一个 **JSON 格式的结果**（ok、changed 或 failed）；处理 `register` 和 `notify`。
7. 运行被通知到的 **handler**，然后打印 **PLAY RECAP** 总结。

**受管机器** 只需要 SSH 和 Python。模块的代码和它的设置通过 SSH（默认方式）传过去，需要时用 `become`（sudo）以 root 身份运行。在每台机器上，模块（1）比较现在的样子和应该的样子，（2）只改不一样的地方，（3）用 JSON 报告回来：ok、changed、failed、skipped 或 unreachable。然后它的临时文件会被删掉：机器上不会留下装好的东西，也没有程序在后台一直运行。这就是海报上三个标签的意思：**无代理**（agentless，机器上什么都不用装）、**推送模型**（push model，由控制节点把活派出去）和 **幂等**（idempotent，再跑一遍也不会改动已经对了的东西）。

## 2. 基本构件

Ansible 有几种相关的构件，每种解决 **不同的问题**：

| 概念 | 是什么 | 做什么 | 编程类比 |
|---|---|---|---|
| **模块（Module）** | 一件只干一种活的工具 | 干活（装软件包、复制文件、配置设备） | 一个函数 |
| **任务（Task）** | 用一次模块，带上它的设置 | 描述你想做成的一件事 | 调用一次函数 |
| **角色（Role）** | 一组可以重复使用、整理好的任务，以及它们需要的文件 | 完成一整套配置工作 | 一个可复用的组件 |
| **集合（Collection）** | 一个有名字、有版本号的 Ansible 内容包 | 把模块、角色、插件等打包并分享出去 | 一个库或软件包 |
| **Playbook** | 由若干 play 组成的 YAML 文件 | 挑选机器，把任务和角色组合起来 | 主程序 |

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

**留意虚线：**它们的意思是“打包在里面”和“通过它找到”，不是“运行”。集合本身从来不运行任何东西。

## 3. 什么在哪里执行

集合 **存在控制节点上**。Ansible 在那里读 playbook 和角色，弄清它们指的是哪些模块和插件。对普通的 Linux 机器，通常是这样走的：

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

**不过：**不是每个模块都在受管机器上运行。很多网络模块在 **控制节点** 上运行，通过交换机和路由器的命令行、NETCONF 或厂商的 API 跟它们打交道。本地动作、交给另一台机器去做（委派）的任务和插件，也各有各的运行方式（[[ansible-inventory-and-connections_zh#5. 连接与传输|III-A-03 连接]]）。

谁负责什么：

| 层 | 例子 | 职责 |
|---|---|---|
| 协调 | Playbook、play、任务顺序 | 哪些机器干哪些活 |
| 复用 | 角色 | 多步骤的配置怎样组织 |
| 干活 | 模块 | 要做什么、改什么 |
| 打包和命名 | 集合 | 相关的 Ansible 内容打包在哪里 |
| 传输 | SSH、网络命令行、NETCONF、网页 API | 活怎样送到机器上 |
| 受管系统 | Ubuntu 机器、以太网交换机、存储设备 | 改动真正发生的地方 |

## 4. 海报导览

海报共两页 A3，两页的颜色意思一样：**1 元数据**（灰）、**2 操作：模块 + 参数**（蓝）、**3 执行：关键字**（橙）、**4 能力：ATTRIBUTES**（紫），另外还有 **清单**、**变量** 和 **机密**。它和我在 2026-11-13 核对过的 ansible-core 2.21 文档一致；运行 `ansible --version` 看看你用的是哪个版本。

![III-A-07 Ansible 使用速览海报第 2 页：面板 F–Q（英文）](ansible_summary_a3_page2.svg)

| 面板 | 主题 | 详见 |
|---|---|---|
| A | Ansible 如何工作 | 本篇第 1 节 |
| B | 清单 | [[ansible-inventory-and-connections_zh\|III-A-03 清单与连接]] |
| C | Playbook 结构、关键字层级 | [[ansible-playbook-anatomy_zh\|III-A-04 Playbook 结构]] |
| D | 四部分模型；模块属性 | [[ansible-playbook-anatomy_zh#3. 四部分模型\|III-A-04 Playbook 结构]]；[[ansible-modules_zh#7. 属性：模块支持什么\|III-A-05 模块]] |
| E | 一次运行，一步一步 | [[ansible-play-execution-and-results_zh\|III-A-06 Play 执行与结果]] |
| F、G、H | 内置模块、高价值模块、`ansible-doc` | [[ansible-modules_zh\|III-A-05 模块]] |
| I、J | 任务关键字；block、rescue、always | [[ansible-task-keywords-and-error-handling_zh\|III-A-08 任务关键字与错误处理]] |
| K、L、M | 变量、Jinja2、Vault | [[ansible-variables-jinja2-and-vault_zh\|III-A-09 变量、Jinja2 与 Vault]] |
| N | `ansible.cfg` | [[ansible-configuration_zh\|III-A-10 配置]] |
| O | 角色、include、集合 | [[ansible-roles_zh\|III-A-11 角色]]；[[ansible-collections_zh\|III-A-12 集合]] |
| P、Q | 命令行、好习惯 | [[ansible-command-line_zh\|III-A-13 命令行]] |

两页也合在一个 PDF 里，便于打印：[[ansible_summary.pdf|III-A-14 ansible_summary.pdf]]。

## 5. 阅读顺序

1. [[ansible-inventory-and-connections_zh|III-A-03 清单与连接]]：哪些机器，Ansible 怎样连到它们。
2. [[ansible-playbook-anatomy_zh|III-A-04 Playbook 结构]]：playbook 里有什么，以及任务里的四类行。
3. [[ansible-modules_zh|III-A-05 模块]]：任务用的工具。
4. [[ansible-play-execution-and-results_zh|III-A-06 Play 执行与结果]]：playbook 运行时会发生什么。
5. [[ansible-task-keywords-and-error-handling_zh|III-A-08 任务关键字与错误处理]]：控制任务什么时候、怎样、以哪个用户运行。
6. [[ansible-variables-jinja2-and-vault_zh|III-A-09 变量、Jinja2 与 Vault]]：每台机器各不相同的数据，以及机密。
7. [[ansible-configuration_zh|III-A-10 配置]]：`ansible.cfg`，以及哪个设置说了算。
8. [[ansible-roles_zh|III-A-11 角色]]：可以重复使用的工作流程。
9. [[ansible-collections_zh|III-A-12 集合]]：打包、安装和组合内容。
10. [[ansible-command-line_zh|III-A-13 命令行]]：各个命令，以及每次改动都适用的稳妥流程。

控制节点的 SSH 密钥怎样准备，见 [[ssh-key-mesh-for-ansible-and-hpc_zh|VI-D-03 用于 Ansible 与 HPC 的 SSH 密钥网]]。Helm release 也可以由 Ansible 来驱动，见 [[helm-automation-with-ansible_zh|III-D-09 用 Ansible 自动化 Helm]]（属于 [[helm-overview_zh|III-D-01 Helm 笔记]]）。

## 6. 何时创建哪种构件

| 你需要…… | 创建 / 使用…… | 原因 |
|---|---|---|
| 装一次软件包或配置一次服务 | **任务 + 现成的模块** | 最小的有用构件 |
| 在许多服务器上重复一套多步骤配置 | **角色** | 重复使用步骤、变量、handler 和模板 |
| 做一件现成模块都做不了的事 | **你自己的模块** | 加上一种新的、定义清楚的活 |
| 在项目之间分享几个相关的角色或模块 | **集合** | 名字、版本号、依赖、发布 |
| 按顺序把角色用到挑好的几组机器上 | **Playbook** | 协调整套配置 |

建议的学习顺序：

1. **模块：**输入什么、输出什么、幂等，以及全名（FQCN）。
2. **任务和 playbook：**`hosts`、`become`、清单、`when`、`register` 和 handler。
3. **角色：**把重复的任务变成可以重复使用的部件。
4. **集合：**装上你需要的，弄懂命名空间，打包你自己的内容。
5. **组合起来：**角色依赖、`include_role`、`import_role` 和测试。

## 7. 常见误解

每一行给出更正；链接通往细节。

| 误解 | 纠正 |
|---|---|
| “角色就是一个大模块。” | 不太对。**模块只干一件活**；**角色协调许多任务**，还带上它们需要的文件（[[ansible-roles_zh#1. 什么是角色\|III-A-11 角色]]）。 |
| “是集合在运行角色。” | 不是。**集合只负责打包和命名内容**；Ansible 运行的是 playbook 或角色指向的任务（第 2 节）。 |
| “每个角色都必须放在集合里。” | 不是。单独的角色完全没问题，而且非常常见（[[ansible-collections_zh#3. 集合是必需的吗？\|III-A-12 集合]]）。 |
| “模块只能被它所在集合里的角色使用。” | 不是。角色可以用任何已经装好、和你的版本合得来的集合里的模块，最好写全名（[[ansible-collections_zh#6. 跨集合组合内容\|III-A-12 组合]]）。 |
| “`collections:` 关键字会安装集合。” | 不会。它只说明去哪里查短名字；装东西靠 `ansible-galaxy`（[[ansible-collections_zh#4. 名称解析：FQCN 还是 collections 关键字\|III-A-12 名称解析]]）。 |
| “装好集合，它运行需要的东西就都装好了。” | 不一定。目标机器上的软件包、Python 库、厂商工具包和登录信息可能要另外准备（[[ansible-collections_zh#5. 安装集合与角色\|III-A-12 安装]]）。 |
| “模块总是通过 SSH 在受管的 Linux 机器上运行。” | 不是。连接插件、委派、本地任务和网络模块提供了好几种运行方式（第 3 节）。 |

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

**一句话：模块干活；角色把活组织起来；集合打包可以重复使用的 Ansible 内容；playbook 让这一切在你的机器上用起来。**

这些笔记里的图用 Mermaid 写成，Mermaid 是一种用文字画图的格式，所以你仍然可以当文字来改；Quartz 和 Obsidian 会把它们画出来。
