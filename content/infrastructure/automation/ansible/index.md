---
title: "III.A.00 Ansible"
permalink: infra/ansible/index
cssclasses: [reading-index]
---

Ansible configures hosts from a control node. Describe the desired state in YAML. Ansible sends modules over SSH, runs them and collects results without leaving an agent on the host. A well-designed playbook can run again safely.

- **[[ansible-overview_en|III.A.01 Ansible Overview]]** — Follow one run from controller to managed host. Identify the five building blocks (module, task, role, collection and playbook) and find the notes for each poster panel. [[ansible-overview_zh|III.A.01 Ansible 总览]]
- **[III.A.02 Ansible Usage Summary, page 1 (SVG)](ansible_summary_a3_page1.svg)** — Follow panels A–E from inventory to a playbook run. The two A3 pages cover ansible-core 2.21.
- **[[ansible-inventory-and-connections_en|III.A.03 Inventory and Connections]]** — Prepare [[ssh-key-mesh-for-ansible-and-hpc_en|VI.D.03 SSH access for the controller]], then choose hosts and groups using patterns, `group_vars` and `host_vars`. Check how Ansible connects to each host.
- **[[ansible-playbook-anatomy_en|III.A.04 Playbook Anatomy]]** — Read a playbook from play to block to task. Identify the four kinds of lines in a task and which keywords belong at each level.
- **[[ansible-modules_en|III.A.05 Modules]]** — Choose a built-in module by job. Check its FQCN and attributes in `ansible-doc`.
- **[[ansible-play-execution-and-results_en|III.A.06 Play Execution and Results]]** — Follow tasks and handlers through a play. Compare strategies and result states, then test idempotency in check mode.
- **[III.A.07 Ansible Usage Summary, page 2 (SVG)](ansible_summary_a3_page2.svg)** — Use panels F–Q for modules, task controls, variables, Vault, configuration, roles, collections and the command line.
- **[[ansible-task-keywords-and-error-handling_en|III.A.08 Task Keywords and Error Handling]]** — Look up all 42 task keywords by purpose. Handle errors with `block`, `rescue` and `always`.
- **[[ansible-variables-jinja2-and-vault_en|III.A.09 Variables, Jinja2 and Vault]]** — Trace variable sources and precedence, render a template and protect secrets with Vault.
- **[[ansible-configuration_en|III.A.10 Configuration]]** — Find the active `ansible.cfg` and determine which setting takes precedence.
- **[[ansible-roles_en|III.A.11 Roles]]** — Inspect the role layout and compare three ways to call a role, including static imports and dynamic includes.
- **[[ansible-collections_en|III.A.12 Collections]]** — Inspect a collection and install it with `ansible-galaxy`. Combine content from several collections in an HPC example.
- **[[ansible-command-line_en|III.A.13 Command Line]]** — Review everyday `ansible-playbook` options and companion commands, then follow a safe routine for each change. Apply that routine when using [[helm-automation-with-ansible_en|III.D.09 Ansible to deploy a Helm release]].
- **[[ansible_summary.pdf|III.A.14 Ansible Usage Summary (PDF)]]** — Print both A3 pages, panels A–Q, for use alongside a playbook.
