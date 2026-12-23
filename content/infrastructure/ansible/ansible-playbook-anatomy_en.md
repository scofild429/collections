---
title: "III-A-04 Playbook Anatomy"
permalink: infra/ansible/ansible_playbook_anatomy_en
---

[[ansible-playbook-anatomy_zh|III-A-04 中文版]] · [[infrastructure/ansible/index|III-A Ansible]] · [[ansible-overview_en|III-A-01 Ansible Overview]]

A **playbook** is a YAML file that tells Ansible what to do, step by step. Not every line in it plays the same role, though.

This page shows what sits inside what (playbook → play → block → task), which keywords are allowed at which level, and a **four-part model** that sorts every line of a task into one of four kinds: a label, the work itself, how it runs, or what the module can do. It follows panels C and D of the poster. What happens when the playbook runs is in [[ansible-play-execution-and-results_en|III-A-06 Play Execution and Results]].

![III-A-02 Panels C and D of the poster: playbook anatomy and the four-part model](ansible_summary_a3_page1.svg)

## 1. Containment: playbook, play, block, task

```mermaid
flowchart TD
    PB["PLAYBOOK site.yml<br/>a YAML list of plays, run top to bottom"] --> P1["PLAY: hosts → ordered list of work"]
    PB --> P2["PLAY 2 …"]
    P1 --> K["play keywords: defaults for everything inside"]
    P1 --> PRE["pre_tasks"]
    P1 --> R["roles"]
    P1 --> T["tasks"]
    P1 --> POST["post_tasks"]
    P1 --> H["handlers"]
    T --> B["BLOCK (optional): block / rescue / always"]
    B --> TK["TASK: exactly one module call"]
```

| Level | What it is |
|---|---|
| **Playbook** (`site.yml`) | A YAML list of plays, run from top to bottom |
| **Play** | Says which machines get which list of work, for example `- name: Prepare HPC workers` |
| Play keywords | *Where* and *how*: `hosts`, `become`, `gather_facts`, `vars`, `vars_files`, `serial`, `strategy`, `environment`, `tags`. They become the defaults for everything in the play |
| `pre_tasks:` | Tasks that have to run before the roles |
| `roles:` | Each role = a bundle of tasks + handlers + templates + files + default variables ([[ansible-roles_en\|III-A-11 Roles]]) |
| `tasks:` | The main list, run in order on every host of the play |
| **Block** (optional) | `block:` groups tasks so they share `when`, `become`, `tags`; `rescue:` only runs if the block fails, `always:` runs every time ([[ansible-task-keywords-and-error-handling_en#2. Error handling with block, rescue and always\|III-A-08 error handling]]) |
| **Task** | Calls exactly one module; tasks run strictly in order |
| `post_tasks:` | Tasks that run after the main list |
| `handlers:` | Tasks that only run when a task that **changed** something notifies them; once, at the next flush point |

The task drawn in panel C, with its handler:

```yaml
- name: Deploy chrony config
  ansible.builtin.template:
    src: chrony.conf.j2
    dest: /etc/chrony.conf
  become: true
  tags: [time]
  notify: Restart chronyd

# in the play's handlers:
- name: Restart chronyd
  ansible.builtin.systemd_service: {name: chronyd, state: restarted}
```

## 2. Which keyword is valid at which level

| Valid on | Keywords |
|---|---|
| **Play only** | `hosts`, `gather_facts`, `serial`, `strategy`, `order`, `roles`, `pre_tasks`, `tasks`, `post_tasks`, `handlers`, `vars_files`, `vars_prompt`, `max_fail_percentage`, `force_handlers` |
| **Block only** | `block`, `rescue`, `always` |
| **Task only** | the module itself, `args`, `loop`, `loop_control`, `until`, `retries`, `delay`, `register`, `changed_when`, `failed_when`, `async`, `poll` |
| **Play, block, task** | `name`, `become`, `vars`, `tags`, `environment`, `check_mode`, `diff`, `no_log`, `ignore_errors`, `any_errors_fatal`, `run_once`, `throttle`, `timeout`, `connection`, `remote_user`, `module_defaults` |
| **Not on a play** | `when`, `delegate_to`: allowed on roles, blocks and tasks |

A value set on a play, role or block is the **default** for every task inside it; a value on the task itself wins. `when` and `tags` on a block or role are copied onto each task inside. What each task keyword does is listed in [[ansible-task-keywords-and-error-handling_en#1. Task keywords by purpose|III-A-08 task keywords]].

## 3. The four-part model

Sort every line you write by the question it answers:

| Part | Question it answers | What you write in YAML | Where it lives |
|---|---|---|---|
| **1 Metadata** (label) | What's this play or task called? | `name:` | A keyword that's only a label. It shows in the output; `notify` and `--start-at-task` look for it |
| **2 Operation** (the work) | What should be done, with which inputs? | `ansible.builtin.package:` with `name`, `state`, `use` | The **module** and its **parameters**, indented under the module |
| **3 Execution** (how it runs) | On which machines, when, how, as which user, and what happens to the result? | `hosts`, `become`, `when`, `loop`, `register`, `notify`, `tags`, `check_mode`, `diff` | Play, block and task **keywords**, lined up with the module name |
| **4 Capabilities** (what's possible) | Does this module support the feature I want? | Nothing. You read `check_mode`, `diff_mode`, `async`, `platform` … | Module docs: `ansible-doc MODULE`, section **ATTRIBUTES** ([[ansible-modules_en#7. Attributes: what a module supports\|III-A-05 attributes]]) |

The four parts are a way of sorting lines in your head, not four sections in the file. The file's real structure is what's shown in section 1.

## 4. One task, colour-coded

```yaml
- name: Install admin tools                    # 1 label for humans and logs
  ansible.builtin.package:                     # 2 module as FQCN: namespace.collection.module
    name: "{{ admin_packages }}"               # 2 parameter: which packages (a templated variable)
    state: present                             # 2 parameter: wanted state: present, absent or latest
  become: true                                 # 3 keyword: run with privilege escalation (sudo)
  when: ansible_facts['os_family'] == 'Debian' # 3 keyword: only on Debian and Ubuntu hosts
  register: pkg_result                         # 3 keyword: keep the result as a variable
  tags: [packages]                             # 3 keyword: select with --tags packages
```

An **operation** is a module plus the values of its parameters. `state:` usually says how things should end up: `present` / `absent` / `latest` for packages, `directory` / `link` / `absent` for files, `started` / `stopped` / `restarted` for services. The module name is an FQCN (`ansible.builtin.package` = namespace . collection . module; see [[ansible-modules_en#2. Fully qualified collection names|III-A-05 FQCN]]).

## 5. A worked example

`install.yml`:

```yaml
---
- name: Install an HTTP server
  hosts: webservers
  become: true

  tasks:
    - name: Ensure Nginx is installed
      ansible.builtin.apt:
        name: nginx
        state: present
        update_cache: true
```

Run it with:

```bash
ansible-playbook -i inventory.ini install.yml
```

How to read it:

- `- name: Ensure Nginx is installed` is the **task name** (part 1).
- `ansible.builtin.apt` is the **module** the task uses (part 2).
- `name`, `state` and `update_cache` are the module's **settings** (part 2).
- `become: true` is a **play setting** that runs things as root, usually with `sudo` (part 3, passed down to the task).

## 6. Easily confused pairs

| These look alike | But |
|---|---|
| `name:` on a task / `name:` under `package:` | a label (1) / the package name (2) |
| `check_mode: true` on a task / `check_mode` in the docs | a keyword (3) / an attribute (4) |
| `register` / `set_fact` | a keyword that saves a task's result / a module that creates variables |
| `when` / `assert` | a keyword that skips a task / a module that fails when its test is false |
| `until` + `retries` / `wait_for` | keywords that repeat a task / a module that waits for a port or file |
| `tags:` / `--tags` | labels tasks in YAML / picks the labelled tasks on the command line |
| `notify:` / `handlers:` | names a handler / where that handler is written |

**Indentation tells you which is which:** parameters sit *under* the module, keywords line up *with* it.

See [Ansible — Working with playbooks](https://docs.ansible.com/ansible/latest/playbook_guide/index.html).
