---
title: "III.A.10 Ansible 配置"
unlisted: true
permalink: infra/ansible/ansible_configuration_zh
---

[[ansible-configuration_en|III.A.10 English]] · [[infrastructure/automation/ansible/index|III.A.00 Ansible]] · [[ansible-overview_zh|III.A.01 Ansible 总览]]

`ansible.cfg` 保存执行引擎本身的设置：默认清单、远程用户、forks、提权、SSH 选项。本篇说明 Ansible 加载哪个配置文件、其中的设置与命令行选项、playbook 关键字和变量相比谁优先，以及怎样查看 Ansible 实际使用的配置。对应海报面板 N。

![III.A.07 海报面板 N：项目级 ansible.cfg 设置（英文）](ansible_summary_a3_page2.svg)

## 1. 加载哪个配置文件

Ansible 按以下顺序查找，只使用**第一个找到的文件**，不会合并多个文件：

1. `ANSIBLE_CONFIG` 指定的路径（如果设置了）。
2. 当前工作目录中的 `ansible.cfg`。
3. `~/.ansible.cfg`。
4. `/etc/ansible/ansible.cfg`。

在项目根目录、playbook 旁边放一个 `ansible.cfg`。

不要以为把 `ANSIBLE_CONFIG` 指向一个不存在的文件就一定会用那份配置；用 `ansible --version` 确认实际选中的文件。从全局可写的当前目录自动加载配置是受限制的。参见 [configuration-file discovery](https://docs.ansible.com/ansible/latest/reference_appendices/config.html)。

```bash
ANSIBLE_CONFIG=/work/ansible.cfg ansible-playbook -i inventory.ini site.yml
```

上面的路径是代指某个已有项目的占位符。

## 2. 哪个设置生效

大致的类别，从低到高的优先级：

| 类别 | 例子 |
|---|---|
| 配置 | 选中的 `ansible.cfg`，然后是受支持的环境变量覆盖 |
| 命令行选项 | `-u deploy` |
| Playbook 关键字 | `remote_user: deploy` |
| 变量 | 清单中的 `ansible_user`、play/任务变量、extra 变量 |
| 直接赋值 | 在适用时直接传给模块或插件的选项 |

这并不意味着每个参数都支持所有来源，具体要查该设置或插件的文档。变量内部还有一套单独的优先级（[[ansible-variables-jinja2-and-vault_zh#2. 变量优先级|III.A.09 变量优先级]]）；`-e` extra 变量在变量中优先级最高。环境变量并不总是优先级最高的设置。

例如，清单中的 `ansible_user` 可以覆盖 `-u`，而 `-e ansible_user=deploy` 又覆盖该变量的其他定义。像 `path` 这样的模块参数属于直接赋值的选项；不过它的 Jinja 表达式仍可能引用变量。参见 [Ansible precedence rules](https://docs.ansible.com/ansible/latest/reference_appendices/general_precedence.html)。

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

- 设置 `inventory` 后，每条命令都不必再写 `-i`。
- `forks` 决定同时连接多少台主机（默认 5；见 [[ansible-play-execution-and-results_zh#3. 策略、serial 与限流|III.A.06 策略与 forks]]）。
- SSH 传输选项放在 `[ssh_connection]` 部分（[[ansible-inventory-and-connections_zh#6. SSH 文件传输|III.A.03 SSH 文件传输]]）。

## 4. 查看配置

```bash
ansible --version                   # 版本和选中的配置文件
ansible-config list                 # 所有设置、支持的来源、默认值
ansible-config view                 # 选中配置文件的内容
ansible-config dump                 # 实际生效的配置
ansible-config dump --only-changed  # 与默认值不同的设置
```

`view` 需要有一个被选中的配置文件。`dump` 不会列出 playbook 中每台主机、每个任务解析后的变量。
