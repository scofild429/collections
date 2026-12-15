---
title: "III-A-13 Ansible 命令行"
unlisted: true
permalink: infra/ansible/ansible_command_line_zh
---

[[ansible-command-line_en|III-A-13 English]] · [[infrastructure/ansible/index|III-A Ansible]] · [[ansible-overview_zh|III-A-01 Ansible 总览]]

这一篇是一张速查表。它列出你每天会用到的 `ansible-playbook` 选项和其他 `ansible-*` 命令。它还给出推出变更时一套安全的步骤，以及让项目少出意外的好习惯。这一篇对应海报面板 P 和 Q。

![III-A-07 海报面板 P 和 Q：命令行速查与好习惯（英文）](ansible_summary_a3_page2.svg)

## 1. ansible-playbook 选项

`ansible-playbook site.yml` 加上：

| 选项 | 效果 |
|---|---|
| `-i inventory/hosts.yml` | 选择清单（[[ansible-inventory-and-connections_zh\|III-A-03 清单]]） |
| `-l worker01`（`--limit`） | 只在这些机器或组上运行（[[ansible-inventory-and-connections_zh#2. 主机模式\|III-A-03 主机模式]]） |
| `-t rdma` · `--skip-tags slow` | 运行或跳过带标签的任务 |
| `-e key=value` · `-e @vars.yml` | 额外变量（extra vars），优先级高于其他所有来源 |
| `-C`（`--check`）· `-D`（`--diff`） | 什么都不改的演练；显示改动前后的差别（[[ansible-play-execution-and-results_zh#7. 检查模式与 diff\|III-A-06 检查模式]]） |
| `--list-hosts` · `--list-tasks` | 显示会运行什么，什么都不改 |
| `--step` · `--start-at-task "name"` | 每个任务前先问你；从指定的任务开始 |
| `-b` · `-K` · `-u admin` · `-k` | 变成 root；询问 sudo 密码；以这个用户登录；询问 SSH 密码 |
| `-f 20` · `-v` … `-vvvv` | 同时处理多少台机器；打印更多细节 |

## 2. 其他命令

| 命令 | 用途 |
|---|---|
| `ansible HOSTS -m MODULE -a "k=v"` | 临时用一次：不用 playbook，直接运行一个模块 |
| `ansible-inventory --graph` \| `--list` | 显示机器、组和它们的变量 |
| `ansible-config dump --only-changed` | 显示你改过、和默认值不同的设置（[[ansible-configuration_zh#4. 查看配置\|III-A-10 配置]]） |
| `ansible-galaxy collection list` | 显示已安装的集合；还有 `install`、`role init`（[[ansible-collections_zh#5. 安装集合与角色\|III-A-12 安装]]） |
| `ansible-doc FQCN` | 读模块或关键字的帮助（[[ansible-modules_zh#6. 用 ansible-doc 阅读模块文档\|III-A-05 ansible-doc]]） |
| `ansible-vault …` | 处理加密的变量文件（[[ansible-variables-jinja2-and-vault_zh#5. 用 Ansible Vault 保护机密\|III-A-09 Vault]]） |
| `ansible-console` · `ansible-pull` | 一个交互式的 Ansible 提示符；让一台机器下载一个 Git 仓库，并在本机运行它 |

## 3. 每次变更的安全流程

```bash
ansible-playbook site.yml --syntax-check
ansible-lint site.yml                          # 单独的工具
ansible-playbook site.yml --check --diff --limit worker01
ansible-playbook site.yml --limit worker01
ansible-playbook site.yml                      # 第 2 次运行：changed=0
```

```mermaid
flowchart LR
    A["--syntax-check"] --> B["ansible-lint"] --> C["在一台主机上 --check --diff"] --> D["在一台主机上应用"] --> E["在所有主机上应用"] --> F["再运行一次：changed=0"]
```

## 4. 好习惯

- 给每个任务起名字，模块写全名（FQCN，比如 `ansible.builtin.copy`）。
- 优先用描述你想要的结果的模块，少用 `command` 和 `shell`。
- 给 `"{{ var }}"` 和 `"0644"` 这类文件权限加引号；是/否的值写成 `true` / `false`。
- 密码放进 Vault；在 `requirements.yml` 里固定集合版本。
- 先在一台机器上试改动（`--limit`），再用 `serial` 一次几台地推出去。
- 项目放进 Git，并运行两次：第二次应该报告 `changed=0`，意思是已经没有要做的事了。
