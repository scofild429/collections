---
title: "III.A.06 Ansible Play 执行与结果"
unlisted: true
permalink: infra/ansible/ansible_play_execution_and_results_zh
---

[[ansible-play-execution-and-results_en|III.A.06 English]] · [[infrastructure/automation/ansible/index|III.A.00 Ansible]] · [[ansible-overview_zh|III.A.01 Ansible 总览]]

运行 playbook 时执行引擎做了什么：一个 play 内各部分的顺序、handler 何时运行、多台主机如何并行处理、一个任务在一台主机上走过的路径，以及 PLAY RECAP 中各种结果状态的含义。对应海报面板 E。被执行的结构见 [[ansible-playbook-anatomy_zh|III.A.04 Playbook 结构]]。

![III.A.02 海报面板 E：一次运行的步骤（英文）](ansible_summary_a3_page1.svg)

## 1. 一个 play 内的执行顺序

```mermaid
flowchart TD
    F["收集 facts（隐式 setup）"] --> PRE["pre_tasks:"] --> H1["刷新 handler"]
    H1 --> R["roles：按列出的顺序"] --> T["tasks：自上而下"] --> H2["刷新 handler"]
    H2 --> POST["post_tasks:"] --> H3["刷新 handler"] --> N["下一个 play，或 PLAY RECAP"]
```

正常成功时的顺序是：

1. 收集 facts（如果开启）。
2. `pre_tasks`，然后运行它们通知的 handler。
3. play 级别的 `roles`，依赖的角色先于依赖它的角色处理。
4. `tasks`，包括在这里 import / include 的角色。
5. 角色和任务通知的 handler。
6. `post_tasks`，然后运行它们通知的 handler。

条件、标签、失败和重复角色的规则会影响实际运行哪些内容。这只是 play 的结构，并不保证所有主机都完成全部角色之后，任何主机才开始普通任务：`serial` 分批和[执行策略](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_strategies.html)都会起作用（第 3 节）。由于 play 级别的 `roles:` 在 `tasks:` 之前运行，如果某个角色必须在特定位置运行，就在 `tasks:` 中用 `include_role` 或 `import_role`（[[ansible-roles_zh#3. 使用角色的三种方式|III.A.11 使用角色的三种方式]]）。参见 [role execution order](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse_roles.html#using-roles-at-the-play-level)。

## 2. Handler

- Handler 在上图所示的**刷新点**运行，按它们**定义**的顺序（而不是被通知的顺序），**每个只运行一次**，不管有多少任务通知了它。
- 只有报告 **changed** 的任务才会通知 handler。
- 用 `ansible.builtin.meta: flush_handlers` 提前刷新。
- 主机失败后，它待运行的 handler 不会执行，除非设置 `force_handlers: true`（[[ansible-task-keywords-and-error-handling_zh#3. 其他失败控制|III.A.08 失败控制]]）。

## 3. 策略、serial 与限流

| 设置 | 效果 |
|---|---|
| 默认 `strategy: linear` | 一个任务在**所有**主机上完成（每次 5 个 fork）后，才开始下一个任务 |
| `strategy: free` | 每台主机按自己的节奏往前跑 |
| `serial: 2` | 每次在 2 台主机上运行**整个 play**（滚动更新） |
| `throttle` | 限制同一任务同时运行的主机数 |
| `run_once` | 整批只在一台主机上运行该任务 |
| forks（`-f 20`、`ansible.cfg`） | 同时连接多少台主机 |

某台主机上的任务失败后，这台主机**退出该 play**；其他主机继续。

## 4. 一个任务在一台主机上

```mermaid
flowchart TD
    A["渲染参数：变量 + Jinja2"] --> W{"when 为真？"}
    W -- 否 --> S["skipped"]
    W -- 是 --> L["有 loop？对每个元素重复下面的步骤"]
    L --> C["以 remote_user 连接，然后 become（或 delegate_to 另一台主机）"]
    C --> M["带参数运行模块（--check：只做预测）"]
    M --> J["结果 JSON → changed_when / failed_when → register"]
    J --> OK["ok：无需改动"]
    J --> CH["changed：notify → handler"]
    J --> FL["failed：until 重试 → rescue 或 ignore_errors，否则主机退出 play"]
```

这条路径上用到的关键字（`when`、`loop`、`become`、`delegate_to`、`changed_when`、`failed_when`、`register`、`until`、`retries`）见 [[ansible-task-keywords-and-error-handling_zh|III.A.08 任务关键字与错误处理]]。

## 5. 结果状态与 PLAY RECAP

结果状态也就是 PLAY RECAP 中的计数项：

| 状态 | 含义 |
|---|---|
| **ok** | 成功；主机本来就处于期望状态 |
| **changed** | 成功并修改了主机；正是它触发 `notify` |
| **skipped** | 未运行：`when` 为假，或模块不支持检查模式 |
| **failed** | 出错；该主机不再参与本 play 的后续部分 |
| **unreachable** | 连不上：SSH、认证或 Python 问题 |
| **rescued** | 被 `rescue:` 部分捕获的失败 |
| **ignored** | 因 `ignore_errors: true` 而被允许的失败 |

```text
worker01 : ok=5  changed=2  unreachable=0  failed=0
           skipped=1  rescued=0  ignored=0
```

## 6. 幂等性

你描述的是**期望状态**，模块只改动不一致的部分，所以 playbook 可以安全地重复运行。健康的第二次运行会报告 `changed=0`。

模块通常被设计成幂等的：如果主机已经符合要求的状态，重复运行一般不会做多余的修改。但这是设计目标，并不是每个模块、每条命令都能保证（`command` 和 `shell` 总是报告 changed，除非你加上 `creates:`、`removes:` 或 `changed_when:`；见 [[ansible-modules_zh#5. command 还是 shell|III.A.05 command 还是 shell]]）。

## 7. 检查模式与 diff

检查模式（`--check`）走同一条路径，但模块只做**预测**。模块不支持检查模式的任务会被跳过，后面的任务又可能依赖这些从未发生的变更，所以它是**预览，不是证明**。`--diff` 会额外显示修改前后的文本，可能暴露机密。模块是否支持检查模式和 diff，列在它的[[ansible-modules_zh#7. 属性：模块支持什么|III.A.05 属性]]中。
