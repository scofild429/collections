---
title: "III.A.13 Ansible 命令行"
unlisted: true
permalink: infra/ansible/ansible_command_line_zh
---

[[ansible-command-line_en|III.A.13 English]] · [[infrastructure/automation/ansible/index|III.A.00 Ansible]] · [[ansible-overview_zh|III.A.01 Ansible 总览]]

日常会用到的 `ansible-playbook` 选项、其他 `ansible-*` 命令、推出任何变更的安全流程，以及让项目保持可预期的好习惯。对应海报面板 P 和 Q。

![III.A.07 海报面板 P 和 Q：命令行速查与好习惯（英文）](ansible_summary_a3_page2.svg)

## 1. ansible-playbook 选项

`ansible-playbook site.yml` 加上：

| 选项 | 效果 |
|---|---|
| `-i inventory/hosts.yml` | 选择清单（[[ansible-inventory-and-connections_zh\|III.A.03 清单]]） |
| `-l worker01`（`--limit`） | 限定主机或组（[[ansible-inventory-and-connections_zh#2. 主机模式\|III.A.03 主机模式]]） |
| `-t rdma` · `--skip-tags slow` | 运行或跳过带标签的任务 |
| `-e key=value` · `-e @vars.yml` | extra 变量，优先级最高 |
| `-C`（`--check`）· `-D`（`--diff`） | 试运行；显示修改前后（[[ansible-play-execution-and-results_zh#7. 检查模式与 diff\|III.A.06 检查模式]]） |
| `--list-hosts` · `--list-tasks` | 显示将会运行什么，不做任何修改 |
| `--step` · `--start-at-task "name"` | 每个任务前确认；从某个任务继续 |
| `-b` · `-K` · `-u admin` · `-k` | 提权；询问 sudo 密码；登录用户；询问 SSH 密码 |
| `-f 20` · `-v` … `-vvvv` | 并行 fork 数；输出更详细 |

## 2. 其他命令

| 命令 | 用途 |
|---|---|
| `ansible HOSTS -m MODULE -a "k=v"` | 临时命令：运行一个模块，无需 playbook |
| `ansible-inventory --graph` \| `--list` | 主机、组及其变量 |
| `ansible-config dump --only-changed` | 与默认值不同的设置（[[ansible-configuration_zh#4. 查看配置\|III.A.10 配置]]） |
| `ansible-galaxy collection list` | 已安装的集合；还有 `install`、`role init`（[[ansible-collections_zh#5. 安装集合与角色\|III.A.12 安装]]） |
| `ansible-doc FQCN` | 模块和关键字文档（[[ansible-modules_zh#6. 用 ansible-doc 阅读模块文档\|III.A.05 ansible-doc]]） |
| `ansible-vault …` | 加密的变量文件（[[ansible-variables-jinja2-and-vault_zh#5. 用 Ansible Vault 保护机密\|III.A.09 Vault]]） |
| `ansible-console` · `ansible-pull` | 交互式临时命令 shell；由节点拉取并运行 Git 仓库 |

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

- 给每个任务命名，模块写成 FQCN。
- 优先使用描述状态的模块，而不是 `command` 和 `shell`。
- 给 `"{{ var }}"` 和 `"0644"` 这类文件权限加引号；布尔值写成 `true` / `false`。
- 机密放进 Vault；在 `requirements.yml` 中固定集合版本。
- 先在一台主机上试（`--limit`），再用 `serial` 逐批推出。
- 项目放在 Git 中，并运行两次：第二次应报告 `changed=0`。
