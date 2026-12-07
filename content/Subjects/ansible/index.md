---
title: "Ansible"
---

# Ansible

Ansible configures many machines from one control node. You describe the wanted state in YAML, and Ansible pushes small programs (modules) over SSH, runs them and collects the results. Nothing stays installed on the managed hosts, and a correct playbook can be run again safely. These notes follow the two-page *Ansible Usage Summary* poster (panels A–Q, ansible-core 2.21). Every note links to its Chinese version at the top.

中文：从 [[Ansible_Overview_ZH|Ansible 总览]] 开始；每篇笔记顶部都有中文版链接。

Start with [[Ansible_Overview_EN|Ansible Overview]]: how one run works from control node to managed host, the five building blocks (module, task, role, collection, playbook), which note explains each panel of the poster, and a suggested reading order.

## Describe the work

Which hosts to manage, and what a playbook asks them to do.

1. [[Ansible_Inventory_and_Connections_EN|Inventory and Connections]]: hosts and groups, host patterns, `group_vars` / `host_vars`, and how Ansible reaches each host.
2. [[Ansible_Playbook_Anatomy_EN|Playbook Anatomy]]: playbook → play → block → task, which keyword is valid where, and the four kinds of lines in a task.
3. [[Ansible_Modules_EN|Modules]]: the built-in modules by job, FQCNs, reading `ansible-doc`, and module attributes.
4. [[Ansible_Task_Keywords_and_Error_Handling_EN|Task Keywords and Error Handling]]: all 42 task keywords by purpose, plus `block` / `rescue` / `always`.
5. [[Ansible_Variables_Jinja2_and_Vault_EN|Variables, Jinja2 and Vault]]: where variables come from, which source wins, templating, and secrets.

## Run it

What happens when the playbook runs, and how to run it safely.

1. [[Ansible_Play_Execution_and_Results_EN|Play Execution and Results]]: order inside a play, handlers, strategies, result states, idempotency and check mode.
2. [[Ansible_Configuration_EN|Configuration]]: which `ansible.cfg` is loaded and which setting wins.
3. [[Ansible_Command_Line_EN|Command Line]]: everyday `ansible-playbook` options, the other commands, and a safe routine for every change.

## Reuse it

Packaging work so other plays and projects can use it.

1. [[Ansible_Roles_EN|Roles]]: role layout, three ways to call a role, static import vs dynamic include.
2. [[Ansible_Collections_EN|Collections]]: what a collection contains, installing with `ansible-galaxy`, combining content across collections, and an HPC example.

## Related

- [[SSH_Key_Mesh_for_Ansible_and_HPC_EN|SSH Key Mesh for Ansible and HPC]]: the SSH keys and host trust a control node needs before its first run.
- [[Ubuntu_pipx_Python_Applications_EN|pipx Python Applications]]: installing Ansible itself on Ubuntu.
- [[Subjects/helm/index|Helm]]: Kubernetes releases, which a playbook can drive ([[Helm_Automation_with_Ansible_EN|Helm Automation with Ansible]]).

The poster is in this folder as `ansible_summary_A3_page1.svg` and `ansible_summary_A3_page2.svg`, with PDF versions `ansible_summary.pdf`, `page1.pdf` and `page2.pdf`.
