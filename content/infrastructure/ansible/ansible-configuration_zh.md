---
title: "III-A-10 Ansible 配置"
unlisted: true
permalink: infra/ansible/ansible_configuration_zh
---

[[ansible-configuration_en|III-A-10 English]] · [[infrastructure/ansible/index|III-A Ansible]] · [[ansible-overview_zh|III-A-01 Ansible 总览]]

`ansible.cfg` 保存 Ansible 自己的设置：默认用哪个清单、以哪个用户登录、同时处理多少台机器、怎样变成 root，以及 SSH 选项。这一篇讲 Ansible 读哪个设置文件；同一件事在命令行、playbook 或变量里也设了时，以哪个为准；以及怎样查看 Ansible 真正在用的设置。这一篇对应海报面板 N。

![III-A-07 海报面板 N：项目级 ansible.cfg 设置（英文）](ansible_summary_a3_page2.svg)

## 1. 加载哪个配置文件

Ansible 按下面的顺序找，只用 **它找到的第一个文件**，不会把几个文件合起来：

1. `ANSIBLE_CONFIG` 指定的路径（如果设置了）。
2. 当前工作目录中的 `ansible.cfg`。
3. `~/.ansible.cfg`。
4. `/etc/ansible/ansible.cfg`。

在项目根目录、playbook 旁边放一个 `ansible.cfg`。

如果 `ANSIBLE_CONFIG` 指向一个不存在的文件，不要以为它在被使用；用 `ansible --version` 看看实际选中的是哪个文件。出于安全考虑，Ansible 不会自动读取一个所有用户都能写的文件夹里的 `ansible.cfg`。参见 [configuration-file discovery](https://docs.ansible.com/ansible/latest/reference_appendices/config.html)。

```bash
ANSIBLE_CONFIG=/work/ansible.cfg ansible-playbook -i inventory.ini site.yml
```

把上面的路径换成你自己项目的路径。

## 2. 哪个设置生效

大致上，从最弱到最强：

| 类别 | 例子 |
|---|---|
| 设置文件 | 选中的 `ansible.cfg`；环境变量会覆盖它 |
| 命令行选项 | `-u deploy` |
| Playbook 关键字 | `remote_user: deploy` |
| 变量 | 清单里的 `ansible_user`、play 和任务里的变量、extra 变量 |
| 直接设置 | 在可以的情况下，直接交给模块或插件的选项 |

并不是每个设置都能用上面每一种方式给出；要查这个设置或插件的文档。变量有它们自己的排名（[[ansible-variables-jinja2-and-vault_zh#2. 变量优先级|III-A-09 变量优先级]]），`-e` 传入的额外变量优先于其他所有变量。环境变量并不总是优先。

例如，清单里的 `ansible_user` 可以覆盖 `-u`，而 `-e ansible_user=deploy` 又会覆盖其他所有地方对这个变量的设置。像 `path` 这样的模块参数是直接设置的，但它的 `{{ }}` 表达式仍然可以引用一个变量。参见 [Ansible precedence rules](https://docs.ansible.com/ansible/latest/reference_appendices/general_precedence.html)。

## 3. 项目级 ansible.cfg

面板 N 中的例子：

```ini
[defaults]
inventory   = inventory/hosts.yml
remote_user = admin
forks       = 20

[privilege_escalation]
become      = true
```

- 设置了 `inventory`，就不用在每条命令里都敲 `-i`。
- `forks` 决定 Ansible 同时处理多少台机器（默认 5；见 [[ansible-play-execution-and-results_zh#3. 策略、serial 与限流|III-A-06 策略与 forks]]）。
- SSH 传输选项放在 `[ssh_connection]` 部分（[[ansible-inventory-and-connections_zh#6. SSH 文件传输|III-A-03 SSH 文件传输]]）。

## 4. 查看配置

```bash
ansible --version                   # 版本和选中的配置文件
ansible-config list                 # 所有设置、支持的来源、默认值
ansible-config view                 # 选中配置文件的内容
ansible-config dump                 # 实际生效的配置
ansible-config dump --only-changed  # 与默认值不同的设置
```

`view` 只有在找到了设置文件时才有用。`dump` 显示的是 Ansible 自己的设置，而不是 playbook 里每台机器每个变量的最终值。
