---
title: "III.A.11 Ansible Roles"
permalink: infra/ansible/ansible_roles_en
---

[[ansible-roles_zh|III.A.11 中文版]] · [[infrastructure/automation/ansible/index|III.A.00 Ansible]] · [[ansible-overview_en|III.A.01 Ansible Overview]]

A role packages a multi-step configuration (tasks plus the variables, handlers, templates and files they need) so many plays and projects can reuse it. This note covers the role directory layout, the three ways to call a role from a play, the difference between static imports and dynamic includes, a complete example role, and roles that use other roles. It follows the role half of panel O of the poster; packaging roles into collections is in [[ansible-collections_en|III.A.12 Collections]].

![III.A.07 Panel O of the poster: roles, includes and collections](ansible_summary_a3_page2.svg)

## 1. What a role is

A **role** groups tasks with variables, handlers, templates, static files, and metadata to solve a larger configuration problem. A module performs one operation; a role orchestrates many tasks. For example, a `webserver` role might:

1. Install Nginx.
2. Generate configuration files.
3. Configure firewall access.
4. Start and enable the service.
5. Restart Nginx when configuration changes.

## 2. Role directory layout

A standalone role lives in the project's `roles/` directory:

```text
project/
├── inventory.ini
├── site.yml
└── roles/
    └── webserver/
        ├── tasks/
        │   └── main.yml
        ├── handlers/
        │   └── main.yml
        ├── defaults/
        │   └── main.yml
        ├── vars/
        │   └── main.yml
        ├── templates/
        │   └── nginx.conf.j2
        ├── files/
        └── meta/
            └── main.yml
```

| Role directory | Typical use |
|---|---|
| `tasks/` | Ordered tasks executed by the role; `tasks/main.yml` is the entry point |
| `handlers/` | Tasks triggered by `notify`, such as restarting a service |
| `defaults/` | Low-precedence defaults intended for customization (easy to override) |
| `vars/` | Role variables; generally higher precedence than defaults (values that should not change) |
| `templates/` | Jinja2 templates (`.j2`) for the `template` module |
| `files/` | Static files used by tasks such as `copy` and `script` |
| `meta/` | Role metadata, dependencies, and optional collection search configuration |

Include only the directories needed. `defaults/main.yml` supplies easily overridden defaults; `vars/main.yml` has higher precedence. These are not interchangeable places for user configuration ([[ansible-variables-jinja2-and-vault_en#2. Variable precedence|III.A.09 levels 1 and 5]]). Scaffold a new role with `ansible-galaxy role init hpc_node`. See [Ansible roles](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse_roles.html).

## 3. Three ways to use a role

These are alternative plays. Each assumes an existing local `webserver` role and an inventory group named `webservers`. Replace `webserver` with an installed role FQCN when using collection content.

**Play-level `roles`.** Play-level roles run before the play's ordinary `tasks:` ([[ansible-play-execution-and-results_en#1. Order inside one play|III.A.06 order inside one play]]).

```yaml
- name: Configure web servers
  hosts: webservers
  roles:
    - role: webserver
      vars:
        webserver_port: 8080
```

**Dynamic `include_role`.** The role is included when execution reaches this task. Conditions and loops on the include control whether/how it is included; options intended for its child tasks may need `apply`.

```yaml
- name: Include a role at a chosen point
  hosts: webservers
  tasks:
    - name: Run the webserver role
      ansible.builtin.include_role:
        name: webserver
      vars:
        webserver_port: 8080
```

See [`include_role`](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/include_role_module.html).

**Static `import_role`.** The role's tasks are expanded during playbook parsing and execute at this position in the task list. Conditions and tags on an import are applied to the imported tasks; imports and includes therefore behave differently.

```yaml
- name: Import a role at a chosen point
  hosts: webservers
  tasks:
    - name: Import the webserver role
      ansible.builtin.import_role:
        name: webserver
      vars:
        webserver_port: 8080
```

See [`import_role`](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/import_role_module.html).

## 4. Static import or dynamic include

The same rules apply to tasks (`import_tasks` / `include_tasks`) and roles (`import_role` / `include_role`):

| | `import_*` (static) | `include_*` (dynamic) |
|---|---|---|
| Resolved | When the playbook is parsed | When the run reaches the task |
| `when`, `tags` | Copied onto every imported task | Apply to the include itself |
| `loop` | Not possible | Possible |
| `--list-tasks` | Shows the tasks | Cannot see inside |

## 5. Example: a webserver role

`roles/webserver/defaults/main.yml`:

```yaml
---
webserver_package: nginx
webserver_port: 80
```

`roles/webserver/tasks/main.yml`:

```yaml
---
- name: Install Nginx
  ansible.builtin.apt:
    name: "{{ webserver_package }}"
    state: present
    update_cache: true

- name: Render Nginx configuration
  ansible.builtin.template:
    src: nginx.conf.j2
    dest: /etc/nginx/nginx.conf
    mode: "0644"
  notify: Restart Nginx

- name: Allow HTTP traffic
  community.general.ufw:
    rule: allow
    port: "{{ webserver_port }}"
    proto: tcp

- name: Ensure Nginx is running
  ansible.builtin.service:
    name: nginx
    state: started
    enabled: true
```

`roles/webserver/handlers/main.yml`:

```yaml
---
- name: Restart Nginx
  ansible.builtin.service:
    name: nginx
    state: restarted
```

`site.yml`:

```yaml
---
- name: Configure web servers
  hosts: webservers
  become: true

  roles:
    - webserver
```

**Prerequisites for this illustrative role:** provide a valid `templates/nginx.conf.j2` file, install the `community.general` collection, and ensure the managed host has UFW if you use that task. Installing/configuring UFW is a separate concern; opening a port does not by itself enable the firewall.

**What changed?** The playbook now references one reusable role, while the role manages the individual module calls.

## 6. Roles that reuse other roles

Inside a role's tasks:

```yaml
- name: Set up monitoring
  ansible.builtin.include_role:
    name: mylab.infrastructure.monitoring
```

Two common approaches:

- **`ansible.builtin.import_role`**: static import, processed when Ansible parses the playbook.
- **`ansible.builtin.include_role`**: dynamic inclusion, processed during execution.

Roles can also declare dependencies in `meta/main.yml`; dependencies run before the role that needs them. These mechanisms have different execution and variable-handling details; choose them deliberately. Calling a role from another collection is covered in [[ansible-collections_en#6. Combining content across collections|III.A.12 combining collections]].

See [Ansible — Reusing roles](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse_roles.html).
