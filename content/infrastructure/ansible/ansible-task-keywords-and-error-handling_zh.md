---
title: "III-A-08 关键字与错误处理"
unlisted: true
permalink: infra/ansible/ansible_task_keywords_and_error_handling_zh
---

[[ansible-task-keywords-and-error-handling_en|III-A-08 English]] · [[infrastructure/ansible/index|III-A Ansible]] · [[ansible-overview_zh|III-A-01 Ansible 总览]]

一个任务除了说明要做 *什么*，还可以说明在哪些机器上、什么时候、怎样、以哪个用户的身份运行，以及怎样处理它的结果。这些额外的设置就是 **任务关键字**（task keyword），是[[ansible-playbook-anatomy_zh#3. 四部分模型|III-A-04 四部分模型]]的第 3 部分。

这一篇按用途列出全部 42 个任务关键字（海报面板 I），并演示怎样用 `block`、`rescue` 和 `always` 处理失败（面板 J）。哪些关键字也能用在 play 和 block 上，见 [[ansible-playbook-anatomy_zh#2. 哪个关键字在哪一层有效|III-A-04 关键字层级]]。

![III-A-07 海报面板 I 和 J：任务关键字与错误处理（英文）](ansible_summary_a3_page2.svg)

## 1. 按用途划分的任务关键字

用 `ansible-doc -t keyword KEYWORD` 可以查任何一个关键字。

### 1.1 描述任务并给模块传参

7 个关键字。

| 关键字 | 含义 |
|---|---|
| `name` | 输出里显示的标签；`--start-at-task` 找的就是它 |
| `action` | 指定模块的另一种写法 |
| `args` | 模块的设置，写成单独的一块 |
| `local_action` | `action` 加上 `delegate_to: localhost` |
| `collections` | 去哪里找短的模块名 |
| `module_defaults` | 给选定的模块设置默认值 |
| `vars` | 只在这个任务里存在的变量 |

### 1.2 条件与结果

8 个关键字。

| 关键字 | 含义 |
|---|---|
| `when` | 只有表达式为真时才运行 |
| `changed_when` | 重新定义任务何时算作 changed |
| `failed_when` | 重新定义任务何时算作 failed |
| `ignore_errors` | 失败后继续（计为 ignored） |
| `ignore_unreachable` | 连不上某台机器时继续 |
| `any_errors_fatal` | 一台机器失败，所有机器的 play 都停下 |
| `check_mode` | 这个任务总是做演练（`true`），或者从不做演练（`false`） |
| `diff` | 显示这个任务改动前后的内容 |

### 1.3 循环、重试、计时与并行

11 个关键字。

| 关键字 | 含义 |
|---|---|
| `loop` | 对列表里的每一项重复一次；当前这一项是 `item` |
| `loop_control` | `label`、`loop_var`、`index_var`、`pause`、`extended` |
| `with_<lookup>` | 旧式循环写法：`with_items`、`with_fileglob` … |
| `until` | 重试直到表达式为真 |
| `retries` | `until` 的最大重试次数（默认 3） |
| `delay` | 两次重试之间的秒数（默认 5） |
| `async` | 在后台运行；最多允许运行多少秒 |
| `poll` | 每隔几秒查看一次后台任务；`0` = 启动后马上往下走 |
| `run_once` | 整批只在一台机器上运行 |
| `throttle` | 限制同时运行这个任务的机器数 |
| `timeout` | N 秒后放弃这个任务 |

### 1.4 连接、权限与委派

11 个关键字。

| 关键字 | 含义 |
|---|---|
| `become` | 以另一个用户的身份运行，通常是 root（默认用 sudo） |
| `become_user` | 变成哪个用户（默认：root） |
| `become_method` | `sudo`、`su`、`doas` … |
| `become_flags` | 给那个程序的额外选项 |
| `become_exe` | 那个程序在哪里 |
| `remote_user` | 用来登录的用户 |
| `connection` | 怎么连接：`ssh`、`local` … |
| `port` | 连哪个端口 |
| `delegate_to` | 在另一台机器上运行这个任务，比如 `localhost` |
| `delegate_facts` | 把收集到的 facts 记在那台机器名下 |
| `environment` | 模块运行时的环境变量 |

### 1.5 结果、handler、选择与调试

5 个关键字。

| 关键字 | 含义 |
|---|---|
| `register` | 把任务的结果存进一个变量 |
| `notify` | 任务报告 changed 时叫 handler 来运行 |
| `tags` | 给 `--tags` 和 `--skip-tags` 用的标签 |
| `no_log` | 隐藏设置和结果（用于机密） |
| `debugger` | 打开一步一步的调试器：`on_failed`、`always` … |

## 2. 用 block、rescue 和 always 处理错误

```yaml
- name: Upgrade with a way back
  block:
    - name: Run the upgrade
      ansible.builtin.command: /opt/upgrade.sh
  rescue:                       # 只有 block 中有任务失败时才运行
    - name: Roll back
      ansible.builtin.command: /opt/rollback.sh
  always:                       # 无论如何都运行
    - name: Report
      ansible.builtin.debug: {msg: "upgrade step finished"}
  become: true                  # 作用于内部所有任务
```

这和编程里的 *try / catch / finally* 是一个道理。

- `rescue:` 只在 `block:` 里有任务失败时才运行。它处理掉的失败在汇总里计为 **rescued**（[[ansible-play-execution-and-results_zh#5. 结果状态与 PLAY RECAP|III-A-06 结果状态]]）。
- `always:` 不管 block 成功还是失败都会运行。
- 写在 block 上的关键字（这里是 `become`，`when` 和 `tags` 也一样）作用于里面的每个任务。

## 3. 其他失败控制

| 控制 | 效果 |
|---|---|
| `failed_when:` | 你自己定什么算失败，比如 `r.rc not in [0, 2]` |
| `changed_when: false` | 用于只看不改的命令，这样第二次运行仍显示什么都没变 |
| `ignore_errors: true` | 继续往下走；失败计为 ignored |
| `any_errors_fatal: true` | 第一次失败就让每台机器的 play 都停下 |
| `max_fail_percentage` | 写在 play 上：每批最多允许百分之多少的机器失败，超过就停下 |
| `force_handlers: true` | 即使有失败，也运行已经被通知的 handler |
| `ansible.builtin.meta` | `flush_handlers`、`end_play`、`end_host`、`clear_host_errors` |
| `fail`、`assert` | 带着你自己的错误信息停下的模块 |
