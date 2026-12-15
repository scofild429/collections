---
title: "VII-D-02 用 pipx 安装 Python 应用"
unlisted: true
permalink: notes/linux_handbook/ubuntu_pipx_python_applications_zh
---

[[ubuntu-pipx-python-applications_en|VII-D-02 English]] · [[systems/linux-packages/index|VII-D 软件包管理]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

很多好用的命令行工具是用 Python 写的。在 Ubuntu 26.04 上，安装它们最干净的办法是 `pipx`，这一篇以 Ansible 为例一步步讲。普通的系统软件则来自 APT（[[ubuntu-apt-package-management_zh|VII-D-01 APT 软件包管理]]）。Ansible 怎样使用，见 [[ansible-overview_zh|III-A-01 Ansible 总览]]；它需要的 SSH 密钥怎样准备，见 [[ssh-key-mesh-for-ansible-and-hpc_zh|VI-D-03 Ansible 与 HPC 的 SSH 密钥网络]]。

## 1. pipx 是什么

一个 Python 程序通常还需要别的 Python 包，也就是它的 **依赖**（dependency）。如果所有程序共用同一批包，迟早会有两个程序需要同一个包的不同版本，其中一个就会无法运行。**虚拟环境**（virtual environment，简称 venv）能解决这个问题：它是专门给一个程序使用的私有包文件夹。

`pipx` 用来安装 **Python 命令行应用**，每个应用放进自己的 venv，繁琐的步骤它都替你完成：

1. 为每个应用创建一个独立的 venv。
2. 把应用和它的依赖安装进这个 venv。
3. 把应用的命令放进 `~/.local/bin`。这个文件夹在你的 `PATH` 里（`PATH` 是终端查找命令时要找的文件夹列表），所以在任何文件夹里都能直接用这些命令，**不用先切换进 venv**。

```mermaid
flowchart LR
  P["pipx install ansible"] --> V["ansible 专用的独立 venv<br/>（ansible + 它的依赖）"]
  V -->|"把命令链接到"| B["~/.local/bin<br/>ansible、ansible-playbook、…"]
  B -->|"位于 PATH 中"| S["在任何目录下可用，<br/>无需激活 venv"]
```

| 要安装的是 | 用什么 |
|---|---|
| 应用程序，例如 Ansible、Ruff 或 Poetry | `pipx` |
| 你自己的 Python 项目要导入的库 | 在那个项目的 venv 里用 `pip` |

**一句话：** `pipx` 自动给每个应用一个独立的 venv，并让它的命令在你的用户账户下随处可用。

## 2. 安装 pipx（Ubuntu 26.04）

```bash
sudo apt update
sudo apt install -y pipx
pipx ensurepath
```

**关闭终端，再打开一个新的终端**，让它读取新的 `PATH`。然后检查一下能否使用：

```bash
pipx --version
```

## 3. 用 pipx 安装 Ansible

```bash
pipx install --include-deps ansible
```

`ansible` 这个包本身并不提供主要的命令，这些命令来自它的一个依赖 `ansible-core`。加上 `--include-deps`，这些命令也会一起安装，包括 `ansible` 和 `ansible-playbook`。

检查一下是否安装成功：

```bash
ansible --version
ansible-playbook --version
pipx list
```

如果你想知道 `ansible` 命令实际放在哪里：

```bash
command -v ansible
readlink -f "$(command -v ansible)"
```

第一条命令通常显示 `~/.local/bin/ansible`。那只是一个快捷方式，第二条命令顺着它找到 pipx 私有 venv 里的真正文件。**只要版本命令能正常运行，Ansible 就已经安装好，可以使用了。**

## 4. 常用 pipx 命令

| 命令 | 用途 |
|---|---|
| `pipx list` | 显示已安装的应用 |
| `pipx upgrade ansible` | 更新 Ansible |
| `pipx upgrade-all` | 更新所有用 pipx 安装的应用 |
| `pipx uninstall ansible` | 卸载 Ansible |
| `pipx inject ansible PACKAGE` | 往 Ansible 的 venv 里再加一个 Python 包 |
