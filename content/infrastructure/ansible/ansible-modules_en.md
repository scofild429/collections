---
title: "III-A-05 Ansible Modules"
permalink: infra/ansible/ansible_modules_en
---

[[ansible-modules_zh|III-A-05 中文版]] · [[infrastructure/ansible/index|III-A Ansible]] · [[ansible-overview_en|III-A-01 Ansible Overview]]

A **module** is the piece that does the actual work: install a package, write a file from a template, restart a service. Think of modules as the tools in Ansible's toolbox; every task picks exactly one.

This page covers how modules are named, the built-in ones grouped by job, the dozen worth learning first, how to read a module's help with `ansible-doc` and the ATTRIBUTES section that says what a module can and can't do. It follows panels F, G and H on page 2 of the poster and the attribute table in panel D.

![III-A-07 Panels F–H of the poster: modules, high-value modules and ansible-doc](ansible_summary_a3_page2.svg)

## 1. What a module is

A **module** does one particular job; Ansible runs it as part of a **task** ([[ansible-playbook-anatomy_en#3. The four-part model|III-A-04 part 2, the operation]]). Examples:

| Module (FQCN) | Purpose | Source |
|---|---|---|
| `ansible.builtin.apt` | Install or remove packages on Debian/Ubuntu | Built in with `ansible-core` |
| `ansible.builtin.copy` | Copy files or text to the managed machines | Built in with `ansible-core` |
| `ansible.builtin.template` | Fill in Jinja2 templates and write the result | Built in with `ansible-core` |
| `ansible.builtin.service` | Manage services | Built in with `ansible-core` |
| `community.general.ufw` | Manage UFW firewall rules | `community.general` collection |
| `ansible.posix.firewalld` | Manage firewalld | `ansible.posix` collection |

On the managed machine, a module compares how things are with how they should be, changes only what's different and reports back in JSON ([[ansible-play-execution-and-results_en#6. Idempotency|III-A-06 idempotency]]).

## 2. Fully qualified collection names

The general format for modules is:

```text
namespace.collection.module
```

Example:

```text
ansible.builtin.apt
   │       │    └── module name
   │       └─────── collection name
   └─────────────── namespace
```

You might see the short name `apt:` instead of `ansible.builtin.apt:`. Both can work, but **use the full name (FQCN) in projects you'll reuse**, especially when collections from other people might have modules with similar names. The FQCN is also the name you give to `ansible-doc`. How Ansible works out what a short name means is in [[ansible-collections_en#4. Name resolution: FQCN or collections keyword|III-A-12 name resolution]].

## 3. The built-in modules by category

Panel F groups the 70 modules of `ansible.builtin` (shown without the `ansible.builtin.` prefix). **Bold** = learn these first; `*` = on its way out (deprecated).

| Category | Count | Modules |
|---|---:|---|
| Packages and repositories | 13 | **package**, **apt**, **dnf**, dnf5, pip, package_facts, deb822_repository, apt_repository\*, apt_key\*, debconf, dpkg_selections, rpm_key, yum_repository |
| Files and content | 16 | **copy**, **template**, **file**, **lineinfile**, **blockinfile**, **stat**, get_url, fetch, unarchive, git, find, replace, assemble, slurp, tempfile, subversion |
| Commands and waiting | 11 | **command**, **shell**, **reboot**, **wait_for**, script, raw, expect, wait_for_connection, cron, async_status, pause |
| System, users, services | 11 | **systemd_service**, **user**, **group**, service, sysvinit, hostname, service_facts, mount_facts, getent, iptables, known_hosts |
| Facts, variables, control | 13 | **setup**, **debug**, **set_fact**, **assert**, gather_facts, fail, ping, include_vars, group_by, add_host, meta, set_stats, validate_argument_spec |
| Composition | 5 | import_playbook, import_tasks, include_tasks, import_role, include_role |
| Web and APIs | 1 | **uri** |

Count the ones you have: `ansible-doc -t module -l | grep -c '^ansible\.builtin\.'`

## 4. High-value modules

Panel G: what you want to do, the module for it and the parameters you'll set most often.

| Goal | Module | Key parameters |
|---|---|---|
| Packages, any distro | `package` | name, state, use |
| Packages on Ubuntu | `apt` | name, state, update_cache |
| Packages on Rocky, RHEL | `dnf` | name, state, enablerepo |
| Copy a file or inline text | `copy` | src or content, dest, mode |
| Render a Jinja2 template | `template` | src, dest, validate |
| Directories, links, modes | `file` | path, state, mode, owner |
| Ensure one line in a file | `lineinfile` | path, regexp, line |
| Manage a marked block | `blockinfile` | path, block, marker |
| Run a program, no shell | `command` | cmd or argv, chdir, creates |
| Run pipes and redirects | `shell` | cmd, chdir, executable |
| systemd units | `systemd_service` | name, state, enabled |
| Users and groups | `user`, `group` | name, state, uid, groups |
| Gather facts on demand | `setup` | gather_subset, filter |
| Inspect a path | `stat` | path, follow |
| Check a condition | `assert` | that, fail_msg |
| Print a value | `debug` | msg, var |
| Download a file | `get_url` | url, dest, checksum, mode |
| Call an HTTP API | `uri` | url, method, status_code, body |
| Reboot and reconnect | `reboot` | reboot_timeout, test_command |
| Wait for a port or file | `wait_for` | host, port, path, timeout |

## 5. command or shell

Use `command` by default. Only use `shell` when you need shell features: pipes (`|`), redirects (`>`) or wildcards (`*`). Neither one knows whether its work is already done, so each run reports a change; add `creates:` / `removes:` or `changed_when:`. A module made for the job is almost always the better choice.

## 6. Reading module docs with ansible-doc

Panel H:

| Command | Shows |
|---|---|
| `ansible-doc -t module -l` | every module you have installed |
| `ansible-doc ansible.builtin.package` | the full page; `/` searches, `q` quits |
| `ansible-doc -s FQCN` | the parameters as a ready-to-paste YAML snippet |
| `ansible-doc -j FQCN` | the same help as JSON |
| `ansible-doc -t keyword register` | a playbook keyword, not a module |
| `ansible-doc -t lookup -l` | other kinds of plugin: `lookup`, `filter`, `test` … |

The sections of a module's page, and the question each answers:

| Section | Question |
|---|---|
| SYNOPSIS | What does the module do? |
| REQUIREMENTS | What has to be installed already, on the control machine or the target? |
| PARAMETERS (OPTIONS) | Which inputs? For each, read `type`, `required`, `default`, `choices`, `aliases`, `elements` |
| ATTRIBUTES | What can it do (part 4)? Check mode, diff, async, platform |
| NOTES | What to watch out for? Version and platform limits |
| EXAMPLES | What does working YAML look like? |
| RETURN VALUES | Which fields can I read after `register`? |

Never assume two modules handle a parameter the same way just because the name looks familiar.

## 7. Attributes: what a module supports

Attributes are **things you read about a module, not YAML you write** (part 4 of the [[ansible-playbook-anatomy_en#3. The four-part model|III-A-04 four-part model]]). Panel D shows them for `ansible.builtin.package`:

| Attribute in the docs | Support for `package` | How you use the feature (part 3) |
|---|---|---|
| `check_mode` | N/A: depends on the package tool underneath (`apt`, `dnf` … support it) | `--check` on the command line, or the task keyword `check_mode: true` |
| `diff_mode` | N/A: depends on the package tool underneath | `--diff` on the command line, or the task keyword `diff: true` |
| `async` | full | task keywords `async:` and `poll:` |
| `action` | full: part of it runs on the control machine | happens by itself, nothing to write |
| `bypass_host_loop` | none: it runs once per machine, as usual | not the same thing as `run_once` |
| `platform` | all, as far as the package tool it finds allows | aim at the right machines: inventory groups, `when` on facts |

Support levels: **full** yes · **partial** yes, with limits · **none** no · **N/A** no simple yes or no; read the description.

See [Ansible — Module index](https://docs.ansible.com/ansible/latest/collections/index_module.html).
