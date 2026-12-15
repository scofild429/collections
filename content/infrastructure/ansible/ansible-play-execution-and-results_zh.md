---
title: "III-A-06 Play 执行"
unlisted: true
permalink: infra/ansible/ansible_play_execution_and_results_zh
---

[[ansible-play-execution-and-results_en|III-A-06 English]] · [[infrastructure/ansible/index|III-A Ansible]] · [[ansible-overview_zh|III-A-01 Ansible 总览]]

这一篇讲你运行一个 playbook 时，Ansible 做了些什么。内容包括一个 play 里各部分的先后顺序、handler 什么时候运行、同时处理多少台机器、一个任务在一台机器上经历了什么，以及最后 PLAY RECAP 里那些结果是什么意思。这一篇对应海报面板 E。playbook 本身的结构见 [[ansible-playbook-anatomy_zh|III-A-04 Playbook 结构]]。

![III-A-02 海报面板 E：一次运行的步骤（英文）](ansible_summary_a3_page1.svg)

## 1. 一个 play 内的执行顺序

```mermaid
flowchart TD
    F["收集 facts（隐式 setup）"] --> PRE["pre_tasks:"] --> H1["刷新 handler"]
    H1 --> R["roles：按列出的顺序"] --> T["tasks：自上而下"] --> H2["刷新 handler"]
    H2 --> POST["post_tasks:"] --> H3["刷新 handler"] --> N["下一个 play，或 PLAY RECAP"]
```

一切顺利时，通常的顺序是：

1. 收集 facts（如果打开了）。
2. `pre_tasks`，然后是它们通知的 handler。
3. play 级别的 `roles`，被依赖的角色先于依赖它的角色处理。
4. `tasks`，包括在这里 import / include 的角色。
5. 角色和任务通知的 handler。
6. `post_tasks`，然后运行它们通知的 handler。

条件、标签、失败，以及同一个角色被列了两次时的规则，都会影响实际运行什么。这是一个 play 的布局。它并不保证每台机器都做完所有角色之后，才有机器开始普通任务：`serial` 分批和[执行策略](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_strategies.html)也有影响（第 3 节）。因为 play 级别的 `roles:` 在 `tasks:` 之前运行，所以当一个角色必须在某个特定位置运行时，就在 `tasks:` 里用 `include_role` 或 `import_role`（[[ansible-roles_zh#3. 使用角色的三种方式|III-A-11 使用角色的三种方式]]）。参见 [role execution order](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse_roles.html#using-roles-at-the-play-level)。

## 2. Handler

**handler** 是一种只有被别的任务叫到（**通知**，notify）时才运行的任务，典型的用法是“配置文件改了之后重启服务”。

- handler 在上面标出的那些点运行（**刷新点**，flush point），按它们 **定义** 的顺序（而不是被通知的顺序），而且 **每个只运行一次**，不管有多少任务通知了它。
- 只有报告 **changed** 的任务才会通知它的 handler。
- 想让它们早点运行，用 `ansible.builtin.meta: flush_handlers`。
- 如果一台机器失败了，这台机器上还在等着的 handler 就不会运行，除非设置 `force_handlers: true`（[[ansible-task-keywords-and-error-handling_zh#3. 其他失败控制|III-A-08 失败控制]]）。

## 3. 策略、serial 与限流

| 设置 | 效果 |
|---|---|
| 默认 `strategy: linear` | 一个任务在 **所有** 机器上做完（一次 5 台），下一个任务才开始 |
| `strategy: free` | 每台机器按自己的速度往前走 |
| `serial: 2` | 一次在 2 台机器上运行 **整个 play**（滚动更新） |
| `throttle` | 限制同时运行同一个任务的机器数 |
| `run_once` | 整批只在一台机器上运行这个任务 |
| forks（`-f 20`、`ansible.cfg`） | Ansible 同时和多少台机器打交道 |

一台机器上的任务失败后，这台机器就 **退出这个 play**；其他机器继续。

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

这条路径上用到的关键字（`when`、`loop`、`become`、`delegate_to`、`changed_when`、`failed_when`、`register`、`until`、`retries`）见 [[ansible-task-keywords-and-error-handling_zh|III-A-08 任务关键字与错误处理]]。

## 5. 结果状态与 PLAY RECAP

这些结果状态也就是 PLAY RECAP 里的计数：

| 状态 | 含义 |
|---|---|
| **ok** | 成功了；机器本来就是想要的样子 |
| **changed** | 成功了，并且改动了机器；触发 `notify` 的就是它 |
| **skipped** | 没运行：`when` 为假，或者模块没法做演练（检查模式） |
| **failed** | 出错；这台机器不再参加这个 play 剩下的部分 |
| **unreachable** | 连不上：SSH、登录或 Python 出了问题 |
| **rescued** | 被 `rescue:` 部分接住的失败 |
| **ignored** | 因为 `ignore_errors: true` 而被放过的失败 |

```text
worker01 : ok=5  changed=2  unreachable=0  failed=0
           skipped=1  rescued=0  ignored=0
```

## 6. 幂等性

**幂等**（idempotent）的意思是做两次和做一次效果一样，就像按一个已经亮着的电梯按钮。你描述的是 **事情最后应该是什么样子**，模块只改不一样的地方，所以一个 playbook 可以放心地再运行一次。正常的第二次运行会报告 `changed=0`。

大多数模块都是这样设计的：如果机器已经是你要的样子，再运行一次什么也不改。不过这是设计目标，不是每个模块、每条命令都能保证的（`command` 和 `shell` 总是报告 changed，除非你加上 `creates:`、`removes:` 或 `changed_when:`；见 [[ansible-modules_zh#5. command 还是 shell|III-A-05 command 还是 shell]]）。

## 7. 检查模式与 diff

检查模式（`--check`）走的是同样的步骤，但模块只 **预测** 它们会做什么。模块没法预测的任务会被跳过，而后面的任务可能依赖那些从没做过的改动。所以它是 **预览，不是证明**。`--diff` 会额外显示改动前后的文字，可能把机密暴露出来。一个模块支不支持检查模式和 diff，写在它的[[ansible-modules_zh#7. 属性：模块支持什么|III-A-05 属性]]中。
