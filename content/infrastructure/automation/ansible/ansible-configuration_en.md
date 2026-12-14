---
title: "III.A.10 Ansible Configuration"
permalink: infra/ansible/ansible_configuration_en
---

[[ansible-configuration_zh|III.A.10 中文版]] · [[infrastructure/automation/ansible/index|III.A.00 Ansible]] · [[ansible-overview_en|III.A.01 Ansible Overview]]

`ansible.cfg` holds the settings of the engine itself: default inventory, remote user, forks, privilege escalation, SSH options. This note explains which configuration file Ansible loads, how its settings rank against command-line options, playbook keywords and variables, and how to see the configuration Ansible is really using. It follows panel N of the poster.

![III.A.07 Panel N of the poster: ansible.cfg project settings](ansible_summary_a3_page2.svg)

## 1. Which configuration file is loaded

Ansible searches in this order and uses the **first file found**, rather than merging the files:

1. The path specified by `ANSIBLE_CONFIG`, if set.
2. `ansible.cfg` in the current working directory.
3. `~/.ansible.cfg`.
4. `/etc/ansible/ansible.cfg`.

Keep one `ansible.cfg` in the project root, next to the playbooks.

Do not assume that setting `ANSIBLE_CONFIG` to a missing file guarantees use of that configuration; verify the selected file with `ansible --version`. Automatic loading from a world-writable current directory is restricted. See [configuration-file discovery](https://docs.ansible.com/ansible/latest/reference_appendices/config.html).

```bash
ANSIBLE_CONFIG=/work/ansible.cfg ansible-playbook -i inventory.ini site.yml
```

The paths above are placeholders for an existing project.

## 2. Which setting wins

The broad categories, from lower to higher precedence, are:

| Category | Examples |
|---|---|
| Configuration | Selected `ansible.cfg`, then a supported environment override |
| Command-line options | `-u deploy` |
| Playbook keywords | `remote_user: deploy` |
| Variables | Inventory `ansible_user`, play/task variables, extra variables |
| Direct assignment | Options passed directly to a module or plugin where applicable |

This is not a rule that every parameter supports every source. Consult the setting/plugin documentation. Within variables there is a separate precedence hierarchy ([[ansible-variables-jinja2-and-vault_en#2. Variable precedence|III.A.09 variable precedence]]); `-e` extra variables have the highest variable precedence. An environment variable is not universally the highest-priority setting.

For example, `ansible_user` from inventory can override `-u`, and `-e ansible_user=deploy` overrides other definitions of that variable. A module argument such as `path` is a directly assigned option; its Jinja expression may still resolve a variable. See [Ansible precedence rules](https://docs.ansible.com/ansible/latest/reference_appendices/general_precedence.html).

## 3. A project ansible.cfg

The example in panel N:

```ini
[defaults]
inventory   = inventory/hosts.yml
remote_user = admin
forks       = 20

[privilege_escalation]
become      = true
```

- `inventory` saves typing `-i` on every command.
- `forks` sets how many hosts are contacted in parallel (default 5; see [[ansible-play-execution-and-results_en#3. Strategy, serial and throttling|III.A.06 strategy and forks]]).
- SSH transport options live in the `[ssh_connection]` section ([[ansible-inventory-and-connections_en#6. SSH file transfer|III.A.03 SSH file transfer]]).

## 4. Inspecting the configuration

```bash
ansible --version                   # Version and selected config file
ansible-config list                 # Settings, supported sources, defaults
ansible-config view                 # Contents of the selected config file
ansible-config dump                 # Effective configuration settings
ansible-config dump --only-changed  # Settings changed from defaults
```

`view` requires a selected configuration file. `dump` is not a report of every resolved host/task variable in a playbook.
