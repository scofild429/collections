---
title: "Ansible"
permalink: infra/ansible/index
---

Ansible configures many machines from one control node. You describe the wanted state in YAML, and Ansible pushes small programs (modules) over SSH, runs them and collects the results. Nothing stays installed on the managed hosts, and a correct playbook can be run again safely.

These notes follow the two-page *Ansible Usage Summary* poster (panels A–Q, ansible-core 2.21), kept in this folder as [page 1](ansible_summary_a3_page1.svg) and [page 2](ansible_summary_a3_page2.svg), and as [[ansible_summary.pdf|a PDF]] for printing.

中文：从 [[ansible-overview_zh|Ansible 总览]] 开始；每篇笔记顶部都有中文版链接。

Start with [[ansible-overview_en|Ansible Overview]]: how one run works from control node to managed host, the five building blocks (module, task, role, collection, playbook), which note explains each panel of the poster, and a suggested reading order.

## Describe the work

Which hosts to manage, and what a playbook asks them to do.

1. [[ansible-inventory-and-connections_en|Inventory and Connections]] — hosts and groups, host patterns, `group_vars` / `host_vars`, and how Ansible reaches each host.
2. [[ansible-playbook-anatomy_en|Playbook Anatomy]] — playbook → play → block → task, which keyword is valid where, and the four kinds of lines in a task.
3. [[ansible-modules_en|Modules]] — the built-in modules by job, FQCNs, reading `ansible-doc`, and module attributes.
4. [[ansible-task-keywords-and-error-handling_en|Task Keywords and Error Handling]] — all 42 task keywords by purpose, plus `block` / `rescue` / `always`.
5. [[ansible-variables-jinja2-and-vault_en|Variables, Jinja2 and Vault]] — where variables come from, which source wins, templating, and secrets.

## Run it

What happens when the playbook runs, and how to run it safely.

1. [[ansible-play-execution-and-results_en|Play Execution and Results]] — order inside a play, handlers, strategies, result states, idempotency and check mode.
2. [[ansible-configuration_en|Configuration]] — which `ansible.cfg` is loaded and which setting wins.
3. [[ansible-command-line_en|Command Line]] — everyday `ansible-playbook` options, the other commands, and a safe routine for every change.

## Reuse it

Packaging work so other plays and projects can use it.

1. [[ansible-roles_en|Roles]] — role layout, three ways to call a role, static import vs dynamic include.
2. [[ansible-collections_en|Collections]] — what a collection contains, installing with `ansible-galaxy`, combining content across collections, and an HPC example.

## Related

Prepare [[ssh-key-mesh-for-ansible-and-hpc_en|SSH access for the controller]], then use [[helm-automation-with-ansible_en|Ansible to deploy a Helm release]].
