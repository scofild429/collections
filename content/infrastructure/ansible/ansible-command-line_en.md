---
title: "III-A-13 Ansible CLI"
permalink: infra/ansible/ansible_command_line_en
---

[[ansible-command-line_zh|III-A-13 中文版]] · [[infrastructure/ansible/index|III-A Ansible]] · [[ansible-overview_en|III-A-01 Ansible Overview]]

This page is a cheat sheet. It lists the `ansible-playbook` options you'll use every day and the other `ansible-*` commands. It also gives a safe order of steps for rolling out any change, and the habits that keep a project from surprising you. It follows panels P and Q of the poster.

![III-A-07 Panels P and Q of the poster: command line cheat sheet and good habits](ansible_summary_a3_page2.svg)

## 1. ansible-playbook options

`ansible-playbook site.yml` plus:

| Option | Effect |
|---|---|
| `-i inventory/hosts.yml` | Choose the inventory ([[ansible-inventory-and-connections_en\|III-A-03 inventory]]) |
| `-l worker01` (`--limit`) | Only run on these machines or groups ([[ansible-inventory-and-connections_en#2. Host patterns\|III-A-03 host patterns]]) |
| `-t rdma` · `--skip-tags slow` | Run or skip tagged tasks |
| `-e key=value` · `-e @vars.yml` | Extra variables; these beat every other source |
| `-C` (`--check`) · `-D` (`--diff`) | Practice run that changes nothing; show before and after ([[ansible-play-execution-and-results_en#7. Check mode and diff\|III-A-06 check mode]]) |
| `--list-hosts` · `--list-tasks` | Show what would run, change nothing |
| `--step` · `--start-at-task "name"` | Ask before each task; start from a given task |
| `-b` · `-K` · `-u admin` · `-k` | Become root; ask for the sudo password; log in as this user; ask for the SSH password |
| `-f 20` · `-v` … `-vvvv` | How many machines to work on at once; print more detail |

## 2. The other commands

| Command | Use |
|---|---|
| `ansible HOSTS -m MODULE -a "k=v"` | A quick one-off: run one module without a playbook |
| `ansible-inventory --graph` \| `--list` | Show the machines, groups and their variables |
| `ansible-config dump --only-changed` | Show the settings you changed from the defaults ([[ansible-configuration_en#4. Inspecting the configuration\|III-A-10 configuration]]) |
| `ansible-galaxy collection list` | Show installed collections; also `install`, `role init` ([[ansible-collections_en#5. Installing collections and roles\|III-A-12 installing]]) |
| `ansible-doc FQCN` | Read the help for a module or keyword ([[ansible-modules_en#6. Reading module docs with ansible-doc\|III-A-05 ansible-doc]]) |
| `ansible-vault …` | Work with encrypted variable files ([[ansible-variables-jinja2-and-vault_en#5. Secrets with Ansible Vault\|III-A-09 Vault]]) |
| `ansible-console` · `ansible-pull` | An interactive Ansible prompt; a machine downloads a Git repo and runs it on itself |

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

- Give every task a name, and write modules by their full name (FQCN, such as `ansible.builtin.copy`).
- Prefer modules that describe the result you want over `command` and `shell`.
- Put quotes around `"{{ var }}"` and file permissions such as `"0644"`; write yes/no values as `true` / `false`.
- Keep passwords in Vault; fix collection versions in `requirements.yml`.
- Try a change on one machine first (`--limit`), then roll it out a few at a time with `serial`.
- Keep the project in Git and run it twice: the second run should report `changed=0`, meaning there was nothing left to do.
