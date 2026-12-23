---
title: "III-A-05 Ansible 模块"
unlisted: true
permalink: infra/ansible/ansible_modules_zh
---

[[ansible-modules_en|III-A-05 English]] · [[infrastructure/ansible/index|III-A Ansible]] · [[ansible-overview_zh|III-A-01 Ansible 总览]]

**模块**（module）是真正做事的那一部分：装一个软件包、用模板写一个文件、重启一个服务。可以把模块想成 Ansible 工具箱里的工具；每个任务恰好挑一件。

这一篇讲模块怎样命名、按用途分组的内置模块、最值得先学的那十几个、怎样用 `ansible-doc` 读模块的帮助，以及说明一个模块能做什么、不能做什么的 ATTRIBUTES 部分。这一篇对应海报第 2 页的面板 F、G、H，以及面板 D 中的属性表。

![III-A-07 海报面板 F–H：模块、高价值模块与 ansible-doc（英文）](ansible_summary_a3_page2.svg)

## 1. 什么是模块

**模块** 做一件特定的事；Ansible 把它作为 **任务** 的一部分来运行（[[ansible-playbook-anatomy_zh#3. 四部分模型|III-A-04 第 2 部分：操作]]）。例如：

| 模块（FQCN） | 用途 | 来源 |
|---|---|---|
| `ansible.builtin.apt` | 在 Debian/Ubuntu 上安装或删除软件包 | `ansible-core` 内置 |
| `ansible.builtin.copy` | 把文件或文字复制到受管机器上 | `ansible-core` 内置 |
| `ansible.builtin.template` | 填好 Jinja2 模板并写出结果 | `ansible-core` 内置 |
| `ansible.builtin.service` | 管理服务 | `ansible-core` 内置 |
| `community.general.ufw` | 管理 UFW 防火墙规则 | `community.general` 集合 |
| `ansible.posix.firewalld` | 管理 firewalld | `ansible.posix` 集合 |

在受管机器上，模块比较现在的样子和应该的样子，只改不一样的地方，然后用 JSON 报告回来（[[ansible-play-execution-and-results_zh#6. 幂等性|III-A-06 幂等性]]）。

## 2. 完全限定集合名（FQCN）

模块名的一般格式是：

```text
namespace.collection.module
```

例如：

```text
ansible.builtin.apt
   │       │    └── 模块名
   │       └─────── 集合名
   └─────────────── 命名空间
```

你可能会看到短名字 `apt:`，而不是 `ansible.builtin.apt:`。两者都可能管用，但 **在你会重复使用的项目里用全名（FQCN）**，尤其是别人的集合里可能有名字相近的模块时。FQCN 也是你交给 `ansible-doc` 的名字。Ansible 怎样弄清短名字指的是什么，见 [[ansible-collections_zh#4. 名称解析：FQCN 还是 collections 关键字|III-A-12 名称解析]]。

## 3. 按类别划分的内置模块

面板 F 把 `ansible.builtin` 的 70 个模块分了组（省略 `ansible.builtin.` 前缀）。**粗体** = 先学这些；`*` = 正在被淘汰（已弃用）。

| 类别 | 数量 | 模块 |
|---|---:|---|
| 软件包与软件源 | 13 | **package**、**apt**、**dnf**、dnf5、pip、package_facts、deb822_repository、apt_repository\*、apt_key\*、debconf、dpkg_selections、rpm_key、yum_repository |
| 文件与内容 | 16 | **copy**、**template**、**file**、**lineinfile**、**blockinfile**、**stat**、get_url、fetch、unarchive、git、find、replace、assemble、slurp、tempfile、subversion |
| 命令与等待 | 11 | **command**、**shell**、**reboot**、**wait_for**、script、raw、expect、wait_for_connection、cron、async_status、pause |
| 系统、用户、服务 | 11 | **systemd_service**、**user**、**group**、service、sysvinit、hostname、service_facts、mount_facts、getent、iptables、known_hosts |
| Facts、变量、控制 | 13 | **setup**、**debug**、**set_fact**、**assert**、gather_facts、fail、ping、include_vars、group_by、add_host、meta、set_stats、validate_argument_spec |
| 组合 | 5 | import_playbook、import_tasks、include_tasks、import_role、include_role |
| Web 与 API | 1 | **uri** |

数一数你装的有多少个：`ansible-doc -t module -l | grep -c '^ansible\.builtin\.'`

## 4. 高价值模块

面板 G：你想做什么、对应的模块，以及你最常设置的参数。

| 目标 | 模块 | 关键参数 |
|---|---|---|
| 软件包，任意发行版 | `package` | name, state, use |
| Ubuntu 上的软件包 | `apt` | name, state, update_cache |
| Rocky、RHEL 上的软件包 | `dnf` | name, state, enablerepo |
| 复制文件或内联文本 | `copy` | src 或 content, dest, mode |
| 渲染 Jinja2 模板 | `template` | src, dest, validate |
| 目录、链接、权限 | `file` | path, state, mode, owner |
| 确保文件中有某一行 | `lineinfile` | path, regexp, line |
| 管理带标记的文本块 | `blockinfile` | path, block, marker |
| 运行程序，不经过 shell | `command` | cmd 或 argv, chdir, creates |
| 使用管道和重定向 | `shell` | cmd, chdir, executable |
| systemd 单元 | `systemd_service` | name, state, enabled |
| 用户和组 | `user`、`group` | name, state, uid, groups |
| 按需收集 facts | `setup` | gather_subset, filter |
| 检查路径 | `stat` | path, follow |
| 检查条件 | `assert` | that, fail_msg |
| 打印值 | `debug` | msg, var |
| 下载文件 | `get_url` | url, dest, checksum, mode |
| 调用 HTTP API | `uri` | url, method, status_code, body |
| 重启并重新连接 | `reboot` | reboot_timeout, test_command |
| 等待端口或文件 | `wait_for` | host, port, path, timeout |

## 5. command 还是 shell

默认用 `command`。只有需要 shell 的功能时才用 `shell`：管道（`|`）、重定向（`>`）或通配符（`*`）。两者都没法判断要做的事是不是已经做过了，所以每次运行都会报告有改动；要加上 `creates:` / `removes:` 或 `changed_when:`。专门为这件事做的模块几乎总是更好的选择。

## 6. 用 ansible-doc 阅读模块文档

面板 H：

| 命令 | 显示 |
|---|---|
| `ansible-doc -t module -l` | 你装好的每一个模块 |
| `ansible-doc ansible.builtin.package` | 完整的帮助页；`/` 搜索，`q` 退出 |
| `ansible-doc -s FQCN` | 参数，写成可以直接粘贴的 YAML 片段 |
| `ansible-doc -j FQCN` | 同样的帮助，JSON 格式 |
| `ansible-doc -t keyword register` | 一个 playbook 关键字，而不是模块 |
| `ansible-doc -t lookup -l` | 其他种类的插件：`lookup`、`filter`、`test` … |

模块帮助页的各个部分，以及每部分回答的问题：

| 部分 | 问题 |
|---|---|
| SYNOPSIS | 模块做什么？ |
| REQUIREMENTS | 控制机或目标机器上必须先装好什么？ |
| PARAMETERS（OPTIONS） | 有哪些输入？每一个都看看 `type`、`required`、`default`、`choices`、`aliases`、`elements` |
| ATTRIBUTES | 它能做什么（第 4 部分）？检查模式、diff、async、平台 |
| NOTES | 要当心什么？版本和平台的限制 |
| EXAMPLES | 能用的 YAML 是什么样子？ |
| RETURN VALUES | `register` 之后可以读取哪些字段？ |

不要因为参数名看着眼熟，就以为两个模块对它的处理是一样的。

## 7. 属性：模块支持什么

属性是 **你去读的、关于一个模块的信息，而不是你要写的 YAML**（[[ansible-playbook-anatomy_zh#3. 四部分模型|III-A-04 四部分模型]]的第 4 部分）。面板 D 以 `ansible.builtin.package` 为例：

| 文档里的属性 | `package` 的支持情况 | 怎样用这个功能（第 3 部分） |
|---|---|---|
| `check_mode` | N/A：取决于底下的包管理工具（`apt`、`dnf` … 支持） | 命令行上的 `--check`，或任务关键字 `check_mode: true` |
| `diff_mode` | N/A：取决于底下的包管理工具 | 命令行上的 `--diff`，或任务关键字 `diff: true` |
| `async` | full | 任务关键字 `async:` 和 `poll:` |
| `action` | full：它有一部分在控制机上运行 | 自己就会发生，什么都不用写 |
| `bypass_host_loop` | none：照常每台机器运行一次 | 和 `run_once` 不是一回事 |
| `platform` | all，只要它找到的包管理工具允许 | 选对目标机器：清单组、基于 facts 的 `when` |

支持程度：**full** 支持 · **partial** 支持，但有限制 · **none** 不支持 · **N/A** 不能简单回答是或否，要读说明。

参见 [Ansible — Module index](https://docs.ansible.com/ansible/latest/collections/index_module.html)。
