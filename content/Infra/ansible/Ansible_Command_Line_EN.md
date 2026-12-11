---
title: "Ansible Command Line"
---

# Ansible Command Line

中文版：[[Ansible_Command_Line_ZH]] · Overview: [[Ansible_Overview_EN|Ansible Overview]]

The options of `ansible-playbook` you will use daily, the other `ansible-*` commands, a safe sequence for rolling out any change, and the habits that keep a project predictable. It follows panels P and Q of the poster.

![Panels P and Q of the poster: command line cheat sheet and good habits](ansible_summary_A3_page2.svg)

## 1. ansible-playbook options

`ansible-playbook site.yml` plus:

| Option | Effect |
|---|---|
| `-i inventory/hosts.yml` | Choose the inventory ([[Ansible_Inventory_and_Connections_EN\|inventory]]) |
| `-l worker01` (`--limit`) | Restrict to hosts or groups ([[Ansible_Inventory_and_Connections_EN#2. Host patterns\|host patterns]]) |
| `-t rdma` · `--skip-tags slow` | Run or skip tagged tasks |
| `-e key=value` · `-e @vars.yml` | Extra vars, highest precedence |
| `-C` (`--check`) · `-D` (`--diff`) | Dry run; show before and after ([[Ansible_Play_Execution_and_Results_EN#7. Check mode and diff\|check mode]]) |
| `--list-hosts` · `--list-tasks` | Show what would run, change nothing |
| `--step` · `--start-at-task "name"` | Confirm each task; resume at a task |
| `-b` · `-K` · `-u admin` · `-k` | Become; ask sudo password; login user; ask SSH password |
| `-f 20` · `-v` … `-vvvv` | Parallel forks; more detail |

## 2. The other commands

| Command | Use |
|---|---|
| `ansible <hosts> -m <module> -a "k=v"` | Ad hoc: one module, no playbook |
| `ansible-inventory --graph` \| `--list` | Hosts, groups, their variables |
| `ansible-config dump --only-changed` | Settings that differ from defaults ([[Ansible_Configuration_EN#4. Inspecting the configuration\|configuration]]) |
| `ansible-galaxy collection list` | Installed collections; also `install`, `role init` ([[Ansible_Collections_EN#5. Installing collections and roles\|installing]]) |
| `ansible-doc <fqcn>` | Module and keyword documentation ([[Ansible_Modules_EN#6. Reading module docs with ansible-doc\|ansible-doc]]) |
| `ansible-vault …` | Encrypted variable files ([[Ansible_Variables_Jinja2_and_Vault_EN#5. Secrets with Ansible Vault\|Vault]]) |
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
