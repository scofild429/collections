---
title: "VII.D.02 Python Command-Line Apps with pipx"
permalink: notes/linux_handbook/ubuntu_pipx_python_applications_en
---

[[ubuntu-pipx-python-applications_zh|VII.D.02 中文版]] · [[systems/linux/packages/index|VII.D.00 Package management]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

Installing Python command-line applications on Ubuntu 26.04 with `pipx`, using Ansible as the example. System packages come from APT ([[ubuntu-apt-package-management_en|VII.D.01 APT Package Management]]); using Ansible itself is in [[ansible-overview_en|III.A.01 Ansible Overview]], and preparing SSH keys for it in [[ssh-key-mesh-for-ansible-and-hpc_en|VI.D.03 SSH Key Mesh for Ansible and HPC]].

## 1. What pipx is

`pipx` installs **Python command-line applications** in separate Python virtual environments (venvs). It automatically:

1. Creates an isolated venv for each application.
2. Installs the application and its Python dependencies there.
3. Exposes its commands through `~/.local/bin` (on your `PATH`), so they work from any directory **without activating the venv**.

```mermaid
flowchart LR
  P["pipx install ansible"] --> V["Isolated venv for ansible<br/>(ansible + its dependencies)"]
  V -->|"links its commands into"| B["~/.local/bin<br/>ansible, ansible-playbook, …"]
  B -->|"on PATH"| S["Works from any directory,<br/>no venv activation"]
```

| Installing | Use |
|---|---|
| An application, such as Ansible, Ruff or Poetry | `pipx` |
| A library imported by your own Python project | `pip` inside that project's venv |

**In short:** `pipx` = automatic per-application venv + globally accessible commands for your user account.

## 2. Install pipx (Ubuntu 26.04)

```bash
sudo apt update
sudo apt install -y pipx
pipx ensurepath
```

**Close and reopen the terminal** so the updated `PATH` takes effect. Then verify:

```bash
pipx --version
```

## 3. Install Ansible with pipx

```bash
pipx install --include-deps ansible
```

`--include-deps` also exposes commands provided by dependencies such as `ansible-core` (including `ansible` and `ansible-playbook`).

Check the installation:

```bash
ansible --version
ansible-playbook --version
pipx list
```

Optional: inspect where your shell finds Ansible:

```bash
command -v ansible
readlink -f "$(command -v ansible)"
```

The first command typically shows `~/.local/bin/ansible`; the second resolves the link into pipx's isolated environment. **If the version commands work, Ansible is installed and callable.**

## 4. Useful pipx commands

| Command | Purpose |
|---|---|
| `pipx list` | Show installed applications |
| `pipx upgrade ansible` | Upgrade Ansible |
| `pipx upgrade-all` | Upgrade all pipx applications |
| `pipx uninstall ansible` | Uninstall Ansible |
| `pipx inject ansible PACKAGE` | Add a Python package to Ansible's venv |
