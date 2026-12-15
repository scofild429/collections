---
title: "VII-D-02 pipx Python Apps"
permalink: notes/linux_handbook/ubuntu_pipx_python_applications_en
---

[[ubuntu-pipx-python-applications_zh|VII-D-02 中文版]] · [[systems/linux-packages/index|VII-D Package management]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

Many handy command-line tools are written in Python. On Ubuntu 26.04, the clean way to install them is `pipx`, and this page walks through it with Ansible as the example. Ordinary system software comes from APT instead ([[ubuntu-apt-package-management_en|VII-D-01 APT Package Management]]). How to use Ansible is in [[ansible-overview_en|III-A-01 Ansible Overview]], and how to set up the SSH keys it needs is in [[ssh-key-mesh-for-ansible-and-hpc_en|VI-D-03 SSH Key Mesh for Ansible and HPC]].

## 1. What pipx is

A Python program usually needs other Python packages, its **dependencies**. If every program shares one pile of packages, sooner or later two of them need different versions and one breaks. A **virtual environment** (venv) solves this: it's a private folder of packages for one program.

`pipx` installs **Python command-line applications**, each in its own venv, and does the fiddly parts for you:

1. It creates a separate venv for each application.
2. It installs the application and its dependencies into that venv.
3. It puts the application's commands in `~/.local/bin`, which is on your `PATH` (the list of folders the terminal searches for commands). So the commands work from any folder, **without switching into the venv first**.

```mermaid
flowchart LR
  P["pipx install ansible"] --> V["Isolated venv for ansible<br/>(ansible + its dependencies)"]
  V -->|"links its commands into"| B["~/.local/bin<br/>ansible, ansible-playbook, …"]
  B -->|"on PATH"| S["Works from any directory,<br/>no venv activation"]
```

| Installing | Use |
|---|---|
| An application, such as Ansible, Ruff or Poetry | `pipx` |
| A library that your own Python project imports | `pip` inside that project's venv |

**In short:** `pipx` gives each application its own venv automatically, and makes its commands available everywhere for your user account.

## 2. Install pipx (Ubuntu 26.04)

```bash
sudo apt update
sudo apt install -y pipx
pipx ensurepath
```

**Close the terminal and open a new one** so it picks up the new `PATH`. Then check that it works:

```bash
pipx --version
```

## 3. Install Ansible with pipx

```bash
pipx install --include-deps ansible
```

The `ansible` package doesn't provide the main commands itself. They come from one of its dependencies, `ansible-core`. `--include-deps` makes those commands available too, including `ansible` and `ansible-playbook`.

Check the install:

```bash
ansible --version
ansible-playbook --version
pipx list
```

If you're curious where the `ansible` command actually lives:

```bash
command -v ansible
readlink -f "$(command -v ansible)"
```

The first command usually prints `~/.local/bin/ansible`. That's only a shortcut, and the second command follows it to the real file inside pipx's private venv. **If the version commands work, Ansible is installed and ready to use.**

## 4. Useful pipx commands

| Command | Purpose |
|---|---|
| `pipx list` | Show installed applications |
| `pipx upgrade ansible` | Update Ansible |
| `pipx upgrade-all` | Update every pipx application |
| `pipx uninstall ansible` | Remove Ansible |
| `pipx inject ansible PACKAGE` | Add an extra Python package to Ansible's venv |
