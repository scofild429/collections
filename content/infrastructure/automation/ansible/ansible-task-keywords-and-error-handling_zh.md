---
title: "III.A.08 Ansible 任务关键字与错误处理"
unlisted: true
permalink: infra/ansible/ansible_task_keywords_and_error_handling_zh
---

[[ansible-task-keywords-and-error-handling_en|III.A.08 English]] · [[infrastructure/automation/ansible/index|III.A.00 Ansible]] · [[ansible-overview_zh|III.A.01 Ansible 总览]]

任务关键字是[[ansible-playbook-anatomy_zh#3. 四部分模型|III.A.04 四部分模型]]中的第 3 部分：它们决定任务在哪些主机上、何时、怎样、以谁的身份运行，以及结果如何处理。本篇按用途列出全部 42 个任务关键字（海报面板 I），并说明怎样用 `block`、`rescue` 和 `always` 处理失败（面板 J）。哪些关键字也能用在 play 和 block 上，见 [[ansible-playbook-anatomy_zh#2. 哪个关键字在哪一层有效|III.A.04 关键字层级]]。

![III.A.07 海报面板 I 和 J：任务关键字与错误处理（英文）](ansible_summary_a3_page2.svg)

## 1. 按用途划分的任务关键字

用 `ansible-doc -t keyword KEYWORD` 可以查看任何关键字。

### 1.1 描述任务并给模块传参

7 个关键字。

| 关键字 | 含义 |
|---|---|
| `name` | 输出中的标签；`--start-at-task` 的目标 |
| `action` | 指定模块的另一种写法 |
| `args` | 以单独映射的形式给出模块参数 |
| `local_action` | `action` 加上 `delegate_to: localhost` |
| `collections` | 短模块名的搜索路径 |
| `module_defaults` | 为选定模块设置默认参数 |
| `vars` | 仅在本任务内有效的变量 |

### 1.2 条件与结果

8 个关键字。

| 关键字 | 含义 |
|---|---|
| `when` | 只有表达式为真时才运行 |
| `changed_when` | 重新定义任务何时算作 changed |
| `failed_when` | 重新定义任务何时算作 failed |
| `ignore_errors` | 失败后继续（计为 ignored） |
| `ignore_unreachable` | 主机不可达后继续 |
| `any_errors_fatal` | 一台主机失败：所有主机的 play 都停止 |
| `check_mode` | 在此处强制（`true`）或免除（`false`）试运行 |
| `diff` | 显示本任务修改前后的内容 |

### 1.3 循环、重试、计时与并行

11 个关键字。

| 关键字 | 含义 |
|---|---|
| `loop` | 对列表中每个元素重复；当前元素是 `item` |
| `loop_control` | `label`、`loop_var`、`index_var`、`pause`、`extended` |
| `with_<lookup>` | 旧式循环写法：`with_items`、`with_fileglob` … |
| `until` | 重试直到表达式为真 |
| `retries` | `until` 的最大重试次数（默认 3） |
| `delay` | 两次重试之间的秒数（默认 5） |
| `async` | 后台运行；最长运行时间（秒） |
| `poll` | 两次检查之间的秒数；`0` = 启动后立即继续 |
| `run_once` | 整批只在一台主机上运行 |
| `throttle` | 限制同时运行本任务的主机数 |
| `timeout` | N 秒后中止任务动作 |

### 1.4 连接、权限与委派

11 个关键字。

| 关键字 | 含义 |
|---|---|
| `become` | 开启提权（默认：sudo） |
| `become_user` | 切换成哪个用户（默认：root） |
| `become_method` | `sudo`、`su`、`doas` … |
| `become_flags` | 传给提权程序的额外参数 |
| `become_exe` | 提权程序的路径 |
| `remote_user` | 登录所用的用户 |
| `connection` | 连接插件：`ssh`、`local` … |
| `port` | 连接端口 |
| `delegate_to` | 在另一台主机上运行本任务，例如 `localhost` |
| `delegate_facts` | 把收集到的 facts 归到被委派的主机 |
| `environment` | 模块运行时的环境变量 |

### 1.5 结果、handler、选择与调试

5 个关键字。

| 关键字 | 含义 |
|---|---|
| `register` | 把任务结果保存到变量 |
| `notify` | 任务报告 changed 时触发 handler |
| `tags` | 供 `--tags` 和 `--skip-tags` 使用的标签 |
| `no_log` | 隐藏参数和结果（机密） |
| `debugger` | 打开任务调试器：`on_failed`、`always` … |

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

- `rescue:` 只在 `block:` 中有任务失败时运行。它处理掉的失败在汇总中计为 **rescued**（[[ansible-play-execution-and-results_zh#5. 结果状态与 PLAY RECAP|III.A.06 结果状态]]）。
- `always:` 不论 block 成功还是失败都会运行。
- block 上的关键字（这里是 `become`，`when` 和 `tags` 也一样）作用于内部每个任务。

## 3. 其他失败控制

| 控制 | 效果 |
|---|---|
| `failed_when:` | 自定义失败规则，例如 `r.rc not in [0, 2]` |
| `changed_when: false` | 用于只读命令，让重复运行保持干净 |
| `ignore_errors: true` | 继续执行；失败计为 ignored |
| `any_errors_fatal: true` | 第一次失败就让所有主机的 play 停止 |
| `max_fail_percentage` | play 级别：每批允许失败主机的比例 |
| `force_handlers: true` | 即使失败也运行已通知的 handler |
| `ansible.builtin.meta` | `flush_handlers`、`end_play`、`end_host`、`clear_host_errors` |
| `fail`、`assert` | 用来主动报错的模块 |
