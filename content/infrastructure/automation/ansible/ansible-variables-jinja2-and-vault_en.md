---
title: "III.A.09 Ansible Variables, Jinja2 and Vault"
permalink: infra/ansible/ansible_variables_jinja2_and_vault_en
---

[[ansible-variables-jinja2-and-vault_zh|III.A.09 中文版]] · [[infrastructure/automation/ansible/index|III.A.00 Ansible]] · [[ansible-overview_en|III.A.01 Ansible Overview]]

Variables carry the data that differs per host; Jinja2 turns them into module parameters, conditions and configuration files; Ansible Vault keeps the secret ones encrypted. This note covers where variables come from and which source wins, the kinds you will meet, the Jinja2 syntax you need, and the Vault workflow. It follows panels K, L and M of the poster (the DATA column) and the variable strip at the bottom of panel C.

![III.A.07 Panels K–M of the poster: variables, Jinja2 templating and Ansible Vault](ansible_summary_a3_page2.svg)

## 1. How variables connect the pieces

A variable is a name whose value may differ per host. Use it as `{{ name }}`. The same name can be set in several places; the strongest source wins (section 2).

```mermaid
flowchart LR
    S["Sources: inventory variables, play and role variables, facts, registered results"] --> J["rendered by Jinja2: {{ name }}"]
    J --> U["Used in: module parameters, when and until conditions, template files"]
```

## 2. Variable precedence

From weakest (1) to strongest (10):

| Level | Source |
|---:|---|
| 10 | `-e` / `--extra-vars` on the command line: always wins |
| 9 | Parameters passed to a role or to `include_*` |
| 8 | `set_fact` values and `register` results |
| 7 | `include_vars` |
| 6 | Task `vars:`, then block `vars:` |
| 5 | Role `vars/main.yml` |
| 4 | Play `vars_files:`, then `vars_prompt:`, then `vars:` |
| 3 | Host facts gathered by `setup` |
| 2 | Inventory: `host_vars/`, then `group_vars/<group>`, then `group_vars/all` |
| 1 | Role `defaults/main.yml`: the weakest, meant to be overridden |

Consequences:

- Put defaults in role `defaults/` or `group_vars/`, not in play `vars:` (level 4), which would silently override per-host values from the inventory (level 2). This exact mistake is pitfall 1 in [[ssh-key-mesh-for-ansible-and-hpc_en#7. Three Ansible pitfalls|VI.D.03 Three Ansible pitfalls]].
- Variable precedence is a separate hierarchy from configuration settings; how the two interact is in [[ansible-configuration_en#2. Which setting wins|III.A.10 which setting wins]].

## 3. Kinds of variables

| Kind | Where it comes from |
|---|---|
| **Inventory** | `group_vars/`, `host_vars/`, or inline in the inventory file: settings per group or host ([[ansible-inventory-and-connections_en#3. Variables beside the inventory\|III.A.03 inventory]]) |
| **Play, role** | `vars:`, `vars_files:`, role `defaults/` and `vars/` |
| **Facts** | Found by `setup`: `ansible_facts['os_family']`, `['distribution']`, `['default_ipv4']['address']`, `['processor_vcpus']`, `['memtotal_mb']` |
| **Registered** | `register: r` gives `r.rc`, `r.stdout`, `r.stdout_lines`, `r.changed`, `r.failed` |
| **Magic** | `inventory_hostname`, `hostvars`, `groups`, `group_names`, `ansible_play_hosts`, `ansible_check_mode`, `playbook_dir`, `role_path` |
| **Loop** | `item`, or the name chosen with `loop_control.loop_var` |

Another host's data: `hostvars['cp01']['ansible_facts']['hostname']`.

## 4. Jinja2 templating

| Topic | Rule |
|---|---|
| **Syntax** | `{{ expr }}` prints a value. Template files also use `{% if %}`, `{% for %}` and `{# comment #}` |
| **Quoting** | A YAML value that starts with `{{` needs quotes: `dest: "{{ dir }}/app.conf"`. `when:`, `until:` and `that:` take a bare expression, without braces |
| **Filters** | `value \| filter`: `default('x')`, `mandatory`, `int`, `bool`, `lower`, `join(',')`, `length`, `unique`, `sort`, `map(attribute='name')`, `selectattr('state', 'eq', 'up')`, `combine(d)`, `dict2items`, `to_json`, `to_nice_yaml`, `from_json`, `b64decode`, `regex_replace(a, b)`, `basename` |
| **Tests** | `value is test`: `defined`, `none`, `succeeded`, `failed`, `changed`, `skipped`, `match('re')`; also `x in list` |
| **Lookups** | Read data **on the controller**: `lookup('ansible.builtin.env', 'HOME')`, `lookup('ansible.builtin.file', 'key.pub')`, `query('ansible.builtin.fileglob', '*.conf')` |

A template file, rendered per host by the `template` module:

```jinja
{# templates/chrony.conf.j2, rendered per host by template #}
{% for server in ntp_servers %}
server {{ server }} iburst
{% endfor %}
```

## 5. Secrets with Ansible Vault

| Command | Effect |
|---|---|
| `ansible-vault create secrets.yml` | New encrypted file |
| `ansible-vault edit secrets.yml` | Edit in place; `view` only shows it |
| `ansible-vault encrypt secrets.yml` | Encrypt an existing file; also `decrypt`, `rekey` |
| `ansible-vault encrypt_string` | Encrypt one value to paste into YAML |
| `ansible-playbook … --ask-vault-pass` | Or `--vault-password-file FILE` |

**Pattern:** `vars.yml` holds `db_pass: "{{ vault_db_pass }}"`; the encrypted `vault.yml` beside it defines `vault_db_pass`. Readers see which variables exist without decrypting anything.

Vault files are decrypted only in memory during the run. Add `no_log: true` to tasks that handle secrets; `--diff` and `-v` can print them.
