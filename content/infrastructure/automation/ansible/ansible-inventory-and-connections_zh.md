---
title: "III.A.03 Ansible 清单与连接"
unlisted: true
permalink: infra/ansible/ansible_inventory_and_connections_zh
---

[[ansible-inventory-and-connections_en|III.A.03 English]] · [[infrastructure/automation/ansible/index|III.A.00 Ansible]] · [[ansible-overview_zh|III.A.01 Ansible 总览]]

清单（inventory）说明**管理谁**：主机、主机所属的组，以及附加在它们上面的变量。每个 play 的 `hosts:` 行和命令行上的每个 `--limit` 都从清单中选择主机。本篇介绍清单文件、主机模式、放在清单旁边的变量文件，以及 Ansible 怎样连到每台主机。对应海报面板 B。

![III.A.02 海报面板 B：清单、主机模式与连接变量（英文）](ansible_summary_a3_page1.svg)

## 1. 清单：管理哪些主机

一个 YAML 格式的清单文件。其中的组与面板 A 中画出的受管节点一致（`cp01` 属于 `kube_control_plane`，工作节点属于 `kube_node`）：

```yaml
# inventory/hosts.yml
all:
  children:
    kube_control_plane:
      hosts:
        cp01:
          ansible_host: 10.0.0.11
    kube_node:
      hosts:
        worker01:
        worker02:
      vars:
        ansible_user: admin
```

- `all` 包含所有主机；`children` 用来嵌套组。
- 主机条目可以带变量（如上面的 `ansible_host`）；组的 `vars:` 作用于组内所有主机。
- 文件可以是 **YAML 或 INI** 格式。

查看 Ansible 实际构建出的清单：

```bash
ansible-inventory -i inventory/hosts.yml --graph   # 组和主机的树
ansible-inventory -i inventory/hosts.yml --list    # 含全部变量的 JSON
```

## 2. 主机模式

同样的模式既可用于 play 的 `hosts:`，也可用于命令行选项 `--limit`：

| 模式 | 选中 |
|---|---|
| `all` | 所有主机 |
| `kube_node` | 一个组 |
| `worker01` | 一台主机 |
| `worker*` | 通配符 |
| `a:b` | a 或 b |
| `a:&b` | 同时属于 a 和 b |
| `a:!b` | 属于 a 但不属于 b |
| `kube_node[0]` | 组中的第一台主机 |

## 3. 清单旁的变量

清单旁边的文件**按名字加载**：文件名必须与组名或主机名一致。

| 文件 | 作用于 |
|---|---|
| `group_vars/all.yml` | 所有主机 |
| `group_vars/kube_node.yml` | 该组 |
| `host_vars/worker01.yml` | 该主机 |

这些来源在优先级顺序中的位置见 [[ansible-variables-jinja2-and-vault_zh#2. 变量优先级|III.A.09 变量优先级]]（第 2 级和第 4 级）。

**连接变量**告诉 Ansible 怎样连到主机：`ansible_host`、`ansible_user`、`ansible_port`、`ansible_connection`、`ansible_python_interpreter`。

## 4. 动态清单与隐式清单

- **动态清单：**清单插件在运行时从云 API、Kubernetes 或 CMDB 构建主机列表，而不是读静态文件。
- **隐式的组和主机：**`all` 和 `ungrouped` 两个组总是存在；`localhost` 即使没有列出也存在。

## 5. 连接与传输

Ansible 的**连接插件**决定传输方式。Linux 主机默认使用 `ansible.builtin.ssh`：模块代码和参数通过 SSH 传过去，JSON 结果也经同一通道返回（面板 A）。还有其他插件（`local`、网络 CLI、NETCONF、HTTP API），许多网络模块在控制节点上运行，从那里与设备通信。用 `ansible_connection` 变量或 `connection` 关键字选择插件（[[ansible-task-keywords-and-error-handling_zh#1.4 连接、权限与委派|III.A.08 连接相关关键字]]）。

受管节点只需要 SSH 和 Python，不安装任何代理。让控制节点能登录许多节点的 SSH 密钥，以及它必须信任的主机密钥，在 [[ssh-key-mesh-for-ansible-and-hpc_zh|VI.D.03 用于 Ansible 与 HPC 的 SSH 密钥网]] 中配置。

## 6. SSH 文件传输

SSH 同时负责执行远程命令；文件传输只是连接流程的一部分。对于 `ansible.builtin.ssh`，默认的传输方式是 `smart`：先试 SFTP，再试 SCP，最后用管道传输。所以更准确的说法是“优先尝试 SFTP”，而不是“Ansible 总是用 SFTP”。

在 `ansible.cfg` 中显式指定 SFTP：

```ini
[ssh_connection]
transfer_method = sftp
```

可以用 `transfer_method = scp` 选择传统的 SCP；文档给出的 OpenSSH 9+ 兼容设置是 `scp_extra_args = -O`。只有确实需要旧协议时才这样做。参见 [SSH connection options](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/ssh_connection.html)。
