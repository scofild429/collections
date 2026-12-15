---
title: "III-A-04 Playbook 结构"
unlisted: true
permalink: infra/ansible/ansible_playbook_anatomy_zh
---

[[ansible-playbook-anatomy_en|III-A-04 English]] · [[infrastructure/ansible/index|III-A Ansible]] · [[ansible-overview_zh|III-A-01 Ansible 总览]]

**playbook** 是一个 YAML 文件，一步一步告诉 Ansible 要做什么。不过，里面的每一行起的作用并不一样。这一篇讲谁装在谁里面（playbook → play → block → task），哪个关键字可以出现在哪一层，以及一个 **四部分模型**：它把任务里的每一行归成四类之一：一个标签、工作本身、它怎么运行，或者模块能做什么。对应海报面板 C 和 D。playbook 运行时发生了什么，见 [[ansible-play-execution-and-results_zh|III-A-06 Play 执行与结果]]。

![III-A-02 海报面板 C 和 D：playbook 结构与四部分模型（英文）](ansible_summary_a3_page1.svg)

## 1. 包含关系：playbook、play、block、task

```mermaid
flowchart TD
    PB["PLAYBOOK site.yml<br/>由 play 组成的 YAML 列表，自上而下运行"] --> P1["PLAY：主机 → 有序的工作列表"]
    PB --> P2["PLAY 2 …"]
    P1 --> K["play 关键字：作为内部所有内容的默认值"]
    P1 --> PRE["pre_tasks"]
    P1 --> R["roles"]
    P1 --> T["tasks"]
    P1 --> POST["post_tasks"]
    P1 --> H["handlers"]
    T --> B["BLOCK（可选）：block / rescue / always"]
    B --> TK["TASK：恰好调用一个模块"]
```

| 层级 | 是什么 |
|---|---|
| **Playbook**（`site.yml`） | 由 play 组成的 YAML 列表，从上往下运行 |
| **Play** | 说明哪些机器做哪一串工作，例如 `- name: Prepare HPC workers` |
| Play 关键字 | *在哪里*、*怎样*：`hosts`、`become`、`gather_facts`、`vars`、`vars_files`、`serial`、`strategy`、`environment`、`tags`。它们成为 play 里所有东西的默认值 |
| `pre_tasks:` | 必须在角色之前运行的任务 |
| `roles:` | 每个角色 = 一包任务 + handler + 模板 + 文件 + 默认变量（[[ansible-roles_zh\|III-A-11 角色]]） |
| `tasks:` | 主任务列表，在 play 的每台主机上按顺序运行 |
| **Block**（可选） | `block:` 把任务归成一组，让它们共用 `when`、`become`、`tags`；`rescue:` 只在 block 失败时运行，`always:` 每次都运行（[[ansible-task-keywords-and-error-handling_zh#2. 用 block、rescue 和 always 处理错误\|III-A-08 错误处理]]） |
| **Task** | 恰好调用一个模块；任务严格按顺序运行 |
| `post_tasks:` | 在主列表之后运行的任务 |
| `handlers:` | 只有在某个 **改了东西**（changed）的任务通知它们时才运行；在下一个刷新点运行一次 |

面板 C 中画出的任务及其 handler：

```yaml
- name: Deploy chrony config
  ansible.builtin.template:
    src: chrony.conf.j2
    dest: /etc/chrony.conf
  become: true
  tags: [time]
  notify: Restart chronyd

# 在 play 的 handlers 中：
- name: Restart chronyd
  ansible.builtin.systemd_service: {name: chronyd, state: restarted}
```

## 2. 哪个关键字在哪一层有效

| 有效位置 | 关键字 |
|---|---|
| **只能用在 play 上** | `hosts`、`gather_facts`、`serial`、`strategy`、`order`、`roles`、`pre_tasks`、`tasks`、`post_tasks`、`handlers`、`vars_files`、`vars_prompt`、`max_fail_percentage`、`force_handlers` |
| **只能用在 block 上** | `block`、`rescue`、`always` |
| **只能用在 task 上** | 模块本身、`args`、`loop`、`loop_control`、`until`、`retries`、`delay`、`register`、`changed_when`、`failed_when`、`async`、`poll` |
| **play、block、task 都可以** | `name`、`become`、`vars`、`tags`、`environment`、`check_mode`、`diff`、`no_log`、`ignore_errors`、`any_errors_fatal`、`run_once`、`throttle`、`timeout`、`connection`、`remote_user`、`module_defaults` |
| **不能用在 play 上** | `when`、`delegate_to`：可用于角色、block 和 task |

在 play、角色或 block 上设置的值，是它里面每个任务的 **默认值**；任务自己设的值胜出。block 或角色上的 `when` 和 `tags` 会复制到里面的每个任务上。每个任务关键字是做什么的，列在 [[ansible-task-keywords-and-error-handling_zh#1. 按用途划分的任务关键字|III-A-08 任务关键字]]。

## 3. 四部分模型

按你写的每一行回答的是什么问题来归类：

| 部分 | 回答的问题 | 在 YAML 里写什么 | 在哪里 |
|---|---|---|---|
| **1 元数据**（标签） | 这个 play 或任务叫什么？ | `name:` | 一个只起标签作用的关键字。它出现在输出里；`notify` 和 `--start-at-task` 找的就是它 |
| **2 操作**（工作本身） | 要做什么，用哪些输入？ | `ansible.builtin.package:` 以及 `name`、`state`、`use` | **模块** 和它的 **参数**，参数缩进在模块下面 |
| **3 执行**（怎么运行） | 在哪些机器上、什么时候、怎样、以哪个用户的身份运行，结果怎么处理？ | `hosts`、`become`、`when`、`loop`、`register`、`notify`、`tags`、`check_mode`、`diff` | play、block 和 task 的 **关键字**，和模块名对齐 |
| **4 能力**（能做什么） | 这个模块支不支持我要的功能？ | 什么都不写。你去查 `check_mode`、`diff_mode`、`async`、`platform` … | 模块文档：`ansible-doc MODULE` 的 **ATTRIBUTES** 部分（[[ansible-modules_zh#7. 属性：模块支持什么\|III-A-05 属性]]） |

这四部分是你脑子里给每一行分类的办法，不是文件里的四个段落。文件真正的结构是第 1 节里讲的那样。

## 4. 一个任务的颜色标注

```yaml
- name: Install admin tools                    # 1 给人和日志看的标签
  ansible.builtin.package:                     # 2 模块，FQCN 形式：namespace.collection.module
    name: "{{ admin_packages }}"               # 2 参数：哪些软件包（模板化的变量）
    state: present                             # 2 参数：期望状态：present、absent 或 latest
  become: true                                 # 3 关键字：提权运行（sudo）
  when: ansible_facts['os_family'] == 'Debian' # 3 关键字：只在 Debian 和 Ubuntu 主机上运行
  register: pkg_result                         # 3 关键字：把结果保存为变量
  tags: [packages]                             # 3 关键字：可用 --tags packages 选中
```

一个 **操作** 就是一个模块加上它的参数值。`state:` 通常说明事情最后应该是什么样：软件包用 `present` / `absent` / `latest`，文件用 `directory` / `link` / `absent`，服务用 `started` / `stopped` / `restarted`。模块名是 FQCN（`ansible.builtin.package` = 命名空间 . 集合 . 模块；见 [[ansible-modules_zh#2. 完全限定集合名（FQCN）|III-A-05 FQCN]]）。

## 5. 完整示例（install.yml）

`install.yml`：

```yaml
---
- name: Install an HTTP server
  hosts: webservers
  become: true

  tasks:
    - name: Ensure Nginx is installed
      ansible.builtin.apt:
        name: nginx
        state: present
        update_cache: true
```

这样运行它：

```bash
ansible-playbook -i inventory.ini install.yml
```

怎么读它：

- `- name: Ensure Nginx is installed` 是 **任务名**（第 1 部分）。
- `ansible.builtin.apt` 是这个任务用的 **模块**（第 2 部分）。
- `name`、`state` 和 `update_cache` 是模块的 **设置**（第 2 部分）。
- `become: true` 是一个 **play 设置**，让东西以 root 身份运行，通常借助 `sudo`（第 3 部分，传给任务）。

## 6. 容易混淆的成对概念

| 这些看起来很像 | 但其实 |
|---|---|
| 任务上的 `name:` / `package:` 下的 `name:` | 一个标签（1）/ 软件包名（2） |
| 任务上的 `check_mode: true` / 文档中的 `check_mode` | 一个关键字（3）/ 一个属性（4） |
| `register` / `set_fact` | 保存任务结果的关键字 / 创建变量的模块 |
| `when` / `assert` | 跳过任务的关键字 / 检查不通过时让任务失败的模块 |
| `until` + `retries` / `wait_for` | 让任务重复的关键字 / 等一个端口或文件的模块 |
| `tags:` / `--tags` | 在 YAML 里给任务贴标签 / 在命令行上挑出贴了标签的任务 |
| `notify:` / `handlers:` | 点一个 handler 的名 / 那个 handler 写在哪里 |

**看缩进就知道谁是谁：**参数在模块 *下面*，关键字和模块 *对齐*。

参见 [Ansible — Working with playbooks](https://docs.ansible.com/ansible/latest/playbook_guide/index.html)。
