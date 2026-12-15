---
title: "III-A-10 Ansible Settings"
permalink: infra/ansible/ansible_configuration_en
---

[[ansible-configuration_zh|III-A-10 中文版]] · [[infrastructure/ansible/index|III-A Ansible]] · [[ansible-overview_en|III-A-01 Ansible Overview]]

`ansible.cfg` holds the settings for Ansible itself: which inventory to use by default, which user to log in as, how many machines to work on at once, how to become root and SSH options. This page explains which settings file Ansible reads, which wins when the same thing is also set on the command line, in a playbook or in a variable, and how to see the settings Ansible is really using. It follows panel N of the poster.

![III-A-07 Panel N of the poster: ansible.cfg project settings](ansible_summary_a3_page2.svg)

## 1. Which configuration file is loaded

Ansible looks in these places in order and uses the **first file it finds**. It doesn't combine them:

1. The path specified by `ANSIBLE_CONFIG`, if set.
2. `ansible.cfg` in the current working directory.
3. `~/.ansible.cfg`.
4. `/etc/ansible/ansible.cfg`.

Keep one `ansible.cfg` in the project root, next to the playbooks.

If `ANSIBLE_CONFIG` points to a file that doesn't exist, don't assume it's being used; check which file was picked with `ansible --version`. For safety, Ansible won't automatically read `ansible.cfg` from a folder that every user can write to. See [configuration-file discovery](https://docs.ansible.com/ansible/latest/reference_appendices/config.html).

```bash
ANSIBLE_CONFIG=/work/ansible.cfg ansible-playbook -i inventory.ini site.yml
```

Replace the paths above with your own project's.

## 2. Which setting wins

Roughly, from weakest to strongest:

| Category | Examples |
|---|---|
| Settings file | The chosen `ansible.cfg`, then an environment variable that replaces it |
| Command-line options | `-u deploy` |
| Playbook keywords | `remote_user: deploy` |
| Variables | `ansible_user` in the inventory, variables in plays and tasks, extra variables |
| Set directly | Options given straight to a module or plugin, where that's possible |

Not every setting can be given in every one of these ways; check the documentation for the setting or plugin. Variables have their own ranking ([[ansible-variables-jinja2-and-vault_en#2. Variable precedence|III-A-09 variable precedence]]), and `-e` extra variables beat all other variables. An environment variable doesn't always win.

For example, `ansible_user` in the inventory can beat `-u`, and `-e ansible_user=deploy` beats every other place that variable is set. A module argument such as `path` is set directly, but its `{{ }}` expression can still pull in a variable. See [Ansible precedence rules](https://docs.ansible.com/ansible/latest/reference_appendices/general_precedence.html).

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

- `inventory` saves you typing `-i` on every command.
- `forks` sets how many machines Ansible works on at the same time (5 by default; see [[ansible-play-execution-and-results_en#3. Strategy, serial and throttling|III-A-06 strategy and forks]]).
- SSH transport options live in the `[ssh_connection]` section ([[ansible-inventory-and-connections_en#6. SSH file transfer|III-A-03 SSH file transfer]]).

## 4. Inspecting the configuration

```bash
ansible --version                   # Version and selected config file
ansible-config list                 # Settings, supported sources, defaults
ansible-config view                 # Contents of the selected config file
ansible-config dump                 # Effective configuration settings
ansible-config dump --only-changed  # Settings changed from defaults
```

`view` only works if a settings file was found. `dump` shows Ansible's own settings, not the final value of every variable for every machine in a playbook.
