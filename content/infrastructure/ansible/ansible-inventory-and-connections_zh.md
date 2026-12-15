---
title: "III-A-03 Ansible 清单"
unlisted: true
permalink: infra/ansible/ansible_inventory_and_connections_zh
---

[[ansible-inventory-and-connections_en|III-A-03 English]] · [[infrastructure/ansible/index|III-A Ansible]] · [[ansible-overview_zh|III-A-01 Ansible 总览]]

**清单**（inventory）是 Ansible 的通讯录。它说明 **要管理哪些机器**（**主机**，host）、它们属于哪些组，以及跟它们配套的变量。每个 play 的 `hosts:` 行和命令行上的每个 `--limit` 都是从清单里挑机器。这一篇讲清单文件、挑主机的模式、放在清单旁边的变量文件，以及 Ansible 接下来怎样连到每台机器。这一篇对应海报面板 B。

![III-A-02 海报面板 B：清单、主机模式与连接变量（英文）](ansible_summary_a3_page1.svg)

## 1. 清单：管理哪些主机

下面是一个 YAML 格式的清单文件。其中的组和面板 A 里画出的受管机器一致（`cp01` 在 `kube_control_plane` 里，工作节点在 `kube_node` 里）：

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

- `all` 包含每一台主机；`children` 把组放进组里。
- 一台主机可以有自己的变量（上面的 `ansible_host`）；一个组的 `vars:` 作用于组里的每台主机。
- 文件可以是 **YAML 或 INI** 格式。

看看 Ansible 实际把它理解成了什么：

```bash
ansible-inventory -i inventory/hosts.yml --graph   # 组和主机的树
ansible-inventory -i inventory/hosts.yml --list    # 含全部变量的 JSON
```

## 2. 主机模式

同样的模式既能用在 play 的 `hosts:` 里，也能用在命令行选项 `--limit` 里：

| 模式 | 选中 |
|---|---|
| `all` | 每一台主机 |
| `kube_node` | 一个组 |
| `worker01` | 一台主机 |
| `worker*` | 名字以 `worker` 开头的每台主机 |
| `a:b` | 在 a 里或在 b 里 |
| `a:&b` | 同时在 a 和 b 里 |
| `a:!b` | 在 a 里但不在 b 里 |
| `kube_node[0]` | 组里的第一台主机 |

## 3. 清单旁的变量

Ansible **按名字** 读取清单旁边的文件：文件名必须和某个组名或主机名一致。

| 文件 | 作用于 |
|---|---|
| `group_vars/all.yml` | 每一台主机 |
| `group_vars/kube_node.yml` | 那个组 |
| `host_vars/worker01.yml` | 那台主机 |

这些来源在优先级顺序中的位置见 [[ansible-variables-jinja2-and-vault_zh#2. 变量优先级|III-A-09 变量优先级]]（第 2 级和第 4 级）。

**连接变量** 告诉 Ansible 怎样连到一台机器：`ansible_host`、`ansible_user`、`ansible_port`、`ansible_connection`、`ansible_python_interpreter`。

## 4. 动态清单与隐式清单

- **动态清单：**不用固定的文件，而是由清单插件在每次运行 Ansible 时去问云服务商、Kubernetes 或资产数据库（CMDB），现场建出机器列表。
- **不用写就有的组和主机：**`all` 和 `ungrouped` 两个组总是存在；`localhost` 即使你没列出来也存在。

## 5. 连接与传输

Ansible 怎样连到一台机器，由它的 **连接插件**（connection plugin）决定。Linux 机器默认用 `ansible.builtin.ssh`：模块代码和参数经 SSH 传过去，结果（JSON 格式）也从同一条路传回来（面板 A）。还有别的插件（`local`、网络设备命令行、NETCONF、网页 API）。很多网络模块在控制机上运行，从那里和设备通信。用 `ansible_connection` 变量或 `connection` 关键字来选插件（[[ansible-task-keywords-and-error-handling_zh#1.4 连接、权限与委派|III-A-08 连接相关关键字]]）。

受管机器只需要 SSH 和 Python；你不用在上面装任何 Ansible 软件。让一台控制机能登录很多台其他机器的 SSH 密钥，以及它必须信任的主机密钥，在 [[ssh-key-mesh-for-ansible-and-hpc_zh|VI-D-03 用于 Ansible 与 HPC 的 SSH 密钥网]] 中配置。

## 6. SSH 文件传输

远程命令也是通过 SSH 运行的；复制文件只是 SSH 工作的一部分。对 `ansible.builtin.ssh` 来说，默认的复制方式是 `smart`：先试 SFTP，再试 SCP，最后直接通过 SSH 连接本身把文件送过去。所以“Ansible 先试 SFTP”是对的；“Ansible 总是用 SFTP”就不对了。

在 `ansible.cfg` 里明确选择 SFTP：

```ini
[ssh_connection]
transfer_method = sftp
```

可以用 `transfer_method = scp` 选择老式的 SCP；对 OpenSSH 9 及以后的版本，文档给出的设置是 `scp_extra_args = -O`。只在你真的需要老办法时才这样做。参见 [SSH connection options](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/ssh_connection.html)。
