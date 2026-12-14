---
title: "III.A.13 Ansible Command Line"
permalink: infra/ansible/ansible_command_line_en
---

[[ansible-command-line_zh|III.A.13 中文版]] · [[infrastructure/automation/ansible/index|III.A.00 Ansible]] · [[ansible-overview_en|III.A.01 Ansible Overview]]

The options of `ansible-playbook` you will use daily, the other `ansible-*` commands, a safe sequence for rolling out any change, and the habits that keep a project predictable. It follows panels P and Q of the poster.

![III.A.07 Panels P and Q of the poster: command line cheat sheet and good habits](ansible_summary_a3_page2.svg)

## 1. ansible-playbook options

`ansible-playbook site.yml` plus:

| Option | Effect |
|---|---|
| `-i inventory/hosts.yml` | Choose the inventory ([[ansible-inventory-and-connections_en\|III.A.03 inventory]]) |
| `-l worker01` (`--limit`) | Restrict to hosts or groups ([[ansible-inventory-and-connections_en#2. Host patterns\|III.A.03 host patterns]]) |
| `-t rdma` · `--skip-tags slow` | Run or skip tagged tasks |
| `-e key=value` · `-e @vars.yml` | Extra vars, highest precedence |
| `-C` (`--check`) · `-D` (`--diff`) | Dry run; show before and after ([[ansible-play-execution-and-results_en#7. Check mode and diff\|III.A.06 check mode]]) |
| `--list-hosts` · `--list-tasks` | Show what would run, change nothing |
| `--step` · `--start-at-task "name"` | Confirm each task; resume at a task |
| `-b` · `-K` · `-u admin` · `-k` | Become; ask sudo password; login user; ask SSH password |
| `-f 20` · `-v` … `-vvvv` | Parallel forks; more detail |

## 2. The other commands

| Command | Use |
|---|---|
| `ansible HOSTS -m MODULE -a "k=v"` | Ad hoc: one module, no playbook |
| `ansible-inventory --graph` \| `--list` | Hosts, groups, their variables |
| `ansible-config dump --only-changed` | Settings that differ from defaults ([[ansible-configuration_en#4. Inspecting the configuration\|III.A.10 configuration]]) |
| `ansible-galaxy collection list` | Installed collections; also `install`, `role init` ([[ansible-collections_en#5. Installing collections and roles\|III.A.12 installing]]) |
| `ansible-doc FQCN` | Module and keyword documentation ([[ansible-modules_en#6. Reading module docs with ansible-doc\|III.A.05 ansible-doc]]) |
| `ansible-vault …` | Encrypted variable files ([[ansible-variables-jinja2-and-vault_en#5. Secrets with Ansible Vault\|III.A.09 Vault]]) |
| `ansible-console` · `ansible-pull` | Ad-hoc shell; a node pulls and runs a Git repo |

## 3. A safe sequence for every change

```bash
ansible-playbook site.yml --syntax-check
ansible-lint site.yml                          # separate tool
ansible-playbook site.yml --check --diff --limit worker01
ansible-playbook site.yml --limit worker01
ansible-playbook site.yml                      # 2nd run: changed=0
```

```mermaid
flowchart LR
    A["--syntax-check"] --> B["ansible-lint"] --> C["--check --diff on one host"] --> D["apply on one host"] --> E["apply everywhere"] --> F["run again: changed=0"]
```

## 4. Good habits

- Name every task and write modules as FQCN.
- Prefer state-describing modules over `command` and `shell`.
- Quote `"{{ var }}"` and file modes such as `"0644"`; write booleans as `true` / `false`.
- Keep secrets in Vault; pin collection versions in `requirements.yml`.
- Try changes on one host first (`--limit`), then roll out with `serial`.
- Keep the project in Git and run it twice: the second run should report `changed=0`.
