---
title: "VII.D.02 用 pipx 安装 Python 命令行应用"
unlisted: true
permalink: notes/linux_handbook/ubuntu_pipx_python_applications_zh
---

[[ubuntu-pipx-python-applications_en|VII.D.02 English]] · [[systems/linux/packages/index|VII.D.00 软件包管理]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

在 Ubuntu 26.04 上用 `pipx` 安装 Python 命令行应用，以 Ansible 为例。系统软件包来自 APT（[[ubuntu-apt-package-management_zh|VII.D.01 APT 软件包管理]]）；Ansible 本身的用法见 [[ansible-overview_zh|III.A.01 Ansible 总览]]，为它准备 SSH 密钥见 [[ssh-key-mesh-for-ansible-and-hpc_zh|VI.D.03 Ansible 与 HPC 的 SSH 密钥网络]]。

## 1. pipx 是什么

`pipx` 把 **Python 命令行应用**安装在各自独立的 Python 虚拟环境（venv）中。它会自动：

1. 为每个应用创建一个独立的 venv。
2. 把应用及其 Python 依赖安装到其中。
3. 通过 `~/.local/bin`（在你的 `PATH` 中）提供它的命令，因此在任何目录下都能使用，**无需激活 venv**。

```mermaid
flowchart LR
  P["pipx install ansible"] --> V["ansible 专用的独立 venv<br/>（ansible + 它的依赖）"]
  V -->|"把命令链接到"| B["~/.local/bin<br/>ansible、ansible-playbook、…"]
  B -->|"位于 PATH 中"| S["在任何目录下可用，<br/>无需激活 venv"]
```

| 要安装的是 | 使用 |
|---|---|
| 应用程序，例如 Ansible、Ruff 或 Poetry | `pipx` |
| 你自己的 Python 项目要导入的库 | 在该项目的 venv 中使用 `pip` |

**一句话：** `pipx` = 每个应用自动拥有独立 venv + 命令对你的用户账户全局可用。

## 2. 安装 pipx（Ubuntu 26.04）

```bash
sudo apt update
sudo apt install -y pipx
pipx ensurepath
```

**关闭并重新打开终端**，使更新后的 `PATH` 生效。然后验证：

```bash
pipx --version
```

## 3. 用 pipx 安装 Ansible

```bash
pipx install --include-deps ansible
```

`--include-deps` 还会提供依赖包（例如 `ansible-core`）中的命令（包括 `ansible` 和 `ansible-playbook`）。

检查安装：

```bash
ansible --version
ansible-playbook --version
pipx list
```

可选：查看 shell 从哪里找到 Ansible：

```bash
command -v ansible
readlink -f "$(command -v ansible)"
```

第一条命令通常显示 `~/.local/bin/ansible`；第二条把链接解析到 pipx 的独立环境中。**如果版本命令能正常运行，说明 Ansible 已安装且可以调用。**

## 4. 常用 pipx 命令

| 命令 | 用途 |
|---|---|
| `pipx list` | 显示已安装的应用 |
| `pipx upgrade ansible` | 升级 Ansible |
| `pipx upgrade-all` | 升级所有 pipx 应用 |
| `pipx uninstall ansible` | 卸载 Ansible |
| `pipx inject ansible PACKAGE` | 向 Ansible 的 venv 中添加一个 Python 包 |
