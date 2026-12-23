---
title: "III-A-09 变量与 Vault"
unlisted: true
permalink: infra/ansible/ansible_variables_jinja2_and_vault_zh
---

[[ansible-variables-jinja2-and-vault_en|III-A-09 English]] · [[infrastructure/ansible/index|III-A Ansible]] · [[ansible-overview_zh|III-A-01 Ansible 总览]]

一个 playbook 通常管理很多台机器，它们之间有些小差别：名字、地址、大小。**变量**（variable）装的就是这些差别。**Jinja2** 是一种填空语言，它把变量放进模块设置、条件和配置文件里。**Ansible Vault** 把其中机密的那些（密码、密钥）加密保存。

这一篇讲变量从哪里来、以哪个来源为准、你会遇到的几种变量、你需要的 Jinja2，以及怎样使用 Vault。这一篇对应海报面板 K、L、M（DATA 一栏）以及面板 C 底部的变量条。

![III-A-07 海报面板 K–M：变量、Jinja2 模板与 Ansible Vault（英文）](ansible_summary_a3_page2.svg)

## 1. 变量如何把各部分连起来

变量是一个名字，它的值在每台机器上可以不一样。用 `{{ name }}` 来使用它。同一个名字可以在好几个地方设置，以优先级最高的来源为准（第 2 节）。

```mermaid
flowchart LR
    S["来源：清单变量、play 和角色变量、facts、register 的结果"] --> J["由 Jinja2 渲染：{{ name }}"]
    J --> U["用于：模块参数、when 和 until 条件、模板文件"]
```

## 2. 变量优先级

从最弱（1）到最强（10）：

| 级别 | 来源 |
|---:|---|
| 10 | 命令行上的 `-e` / `--extra-vars`：总是优先 |
| 9 | 传给角色或 `include_*` 的值 |
| 8 | `set_fact` 的值和 `register` 的结果 |
| 7 | `include_vars` |
| 6 | 任务 `vars:`，然后是 block `vars:` |
| 5 | 角色 `vars/main.yml` |
| 4 | play 的 `vars_files:`，然后 `vars_prompt:`，然后 `vars:` |
| 3 | `setup` 收集到的每台机器的 facts |
| 2 | 清单：`host_vars/`，然后 `group_vars/<group>`，然后 `group_vars/all` |
| 1 | 角色 `defaults/main.yml`：最弱，本来就是让人替换的 |

实际上这意味着：

- 默认值放在角色的 `defaults/` 或 `group_vars/` 里，不要放在 play 的 `vars:`（第 4 级）里。否则它们会悄悄覆盖清单里按机器设置的值（第 2 级）。这正是 [[ssh-key-mesh-for-ansible-and-hpc_zh#7. 三个 Ansible 陷阱|VI-D-03 三个 Ansible 陷阱]]中的陷阱 1。
- 变量的这套排名，和 Ansible 自己设置的排名是分开的；两者怎样配合见 [[ansible-configuration_zh#2. 哪个设置生效|III-A-10 哪个设置生效]]。

## 3. 变量的种类

| 种类 | 来源 |
|---|---|
| **清单** | `group_vars/`、`host_vars/`，或直接写在清单文件里：按组或按机器的设置（[[ansible-inventory-and-connections_zh#3. 清单旁的变量\|III-A-03 清单]]） |
| **Play、角色** | `vars:`、`vars_files:`、角色的 `defaults/` 和 `vars/` |
| **Facts** | `setup` 在每台机器上查到的：`ansible_facts['os_family']`、`['distribution']`、`['default_ipv4']['address']`、`['processor_vcpus']`、`['memtotal_mb']` |
| **Register 结果** | 用 `register: r` 保存的任务结果，得到 `r.rc`、`r.stdout`、`r.stdout_lines`、`r.changed`、`r.failed` |
| **魔法变量**（内置的） | `inventory_hostname`、`hostvars`、`groups`、`group_names`、`ansible_play_hosts`、`ansible_check_mode`、`playbook_dir`、`role_path` |
| **循环变量** | `item`，或用 `loop_control.loop_var` 指定的名字 |

读另一台机器的数据：`hostvars['cp01']['ansible_facts']['hostname']`。

## 4. Jinja2 模板

| 主题 | 规则 |
|---|---|
| **语法** | `{{ expr }}` 输出一个值。模板文件里还会用到 `{% if %}`、`{% for %}` 和 `{# comment #}` |
| **引号** | 以 `{{` 开头的 YAML 值必须加引号：`dest: "{{ dir }}/app.conf"`。`when:`、`until:` 和 `that:` 直接写表达式，不加花括号 |
| **过滤器**（对一个值做转换） | `value \| filter`：`default('x')`、`mandatory`、`int`、`bool`、`lower`、`join(',')`、`length`、`unique`、`sort`、`map(attribute='name')`、`selectattr('state', 'eq', 'up')`、`combine(d)`、`dict2items`、`to_json`、`to_nice_yaml`、`from_json`、`b64decode`、`regex_replace(a, b)`、`basename` |
| **测试**（回答是或否的问题） | `value is test`：`defined`、`none`、`succeeded`、`failed`、`changed`、`skipped`、`match('re')`；还有 `x in list` |
| **查找（lookup）** | **在控制机上** 读取数据：`lookup('ansible.builtin.env', 'HOME')`、`lookup('ansible.builtin.file', 'key.pub')`、`query('ansible.builtin.fileglob', '*.conf')` |

一个模板文件，由 `template` 模块为每台机器分别填好：

```jinja
{# templates/chrony.conf.j2，由 template 模块为每台主机渲染 #}
{% for server in ntp_servers %}
server {{ server }} iburst
{% endfor %}
```

## 5. 用 Ansible Vault 保护机密

| 命令 | 效果 |
|---|---|
| `ansible-vault create secrets.yml` | 新建一个加密文件 |
| `ansible-vault edit secrets.yml` | 编辑它；`view` 只是查看 |
| `ansible-vault encrypt secrets.yml` | 加密一个已有的文件；还有 `decrypt`，以及换密码用的 `rekey` |
| `ansible-vault encrypt_string` | 加密单个值，好粘贴到 YAML 里 |
| `ansible-playbook … --ask-vault-pass` | 或 `--vault-password-file FILE` |

**一个好用的套路：**`vars.yml` 里写 `db_pass: "{{ vault_db_pass }}"`，旁边加密的 `vault.yml` 定义 `vault_db_pass`。任何人读这个项目，不用解密就能看出有哪些变量。

Vault 文件只在 playbook 运行时于内存中解密。处理机密的任务要加 `no_log: true`，因为 `--diff` 和 `-v` 可能把它们打印在屏幕上。
