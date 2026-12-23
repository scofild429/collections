---
title: "III-A-11 Ansible Roles"
permalink: infra/ansible/ansible_roles_en
---

[[ansible-roles_zh|III-A-11 中文版]] · [[infrastructure/ansible/index|III-A Ansible]] · [[ansible-overview_en|III-A-01 Ansible Overview]]

A **role** is a ready-made bundle for one job, such as "set up a web server": the tasks plus the variables, handlers, templates and files they need. Like a recipe you can reuse in any meal, a role can be used by many plays and projects.

This page covers how a role's folders are laid out, the three ways to use a role in a play, how importing differs from including, a complete example role and roles that use other roles. It follows the role half of panel O of the poster; packaging roles into collections is in [[ansible-collections_en|III-A-12 Collections]].

![III-A-07 Panel O of the poster: roles, includes and collections](ansible_summary_a3_page2.svg)

## 1. What a role is

A **role** groups tasks with variables, handlers, templates, plain files and some information about itself, to handle a bigger setup job. A module does one thing; a role coordinates many tasks. For example, a `webserver` role might:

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
| `tasks/` | The role's tasks, in order; it starts with `tasks/main.yml` |
| `handlers/` | Tasks called by `notify`, such as restarting a service |
| `defaults/` | Default values meant to be changed by users (the weakest, easy to replace) |
| `vars/` | The role's own variables; usually beat defaults (values that shouldn't change) |
| `templates/` | Jinja2 templates (`.j2`) for the `template` module |
| `files/` | Plain files used by tasks such as `copy` and `script` |
| `meta/` | Information about the role, what it depends on and where to look up collections |

Only create the folders you need. `defaults/main.yml` holds defaults that are easy to replace; `vars/main.yml` is stronger. So they're not two places for the same thing ([[ansible-variables-jinja2-and-vault_en#2. Variable precedence|III-A-09 levels 1 and 5]]). Create the folders for a new role with `ansible-galaxy role init hpc_node`. See [Ansible roles](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse_roles.html).

## 3. Three ways to use a role

These are three different plays, pick one. Each assumes you have a `webserver` role in your project and an inventory group called `webservers`. If the role comes from a collection, use its full name (FQCN) instead of `webserver`.

**`roles` on the play.** Roles listed here run before the play's ordinary `tasks:` ([[ansible-play-execution-and-results_en#1. Order inside one play|III-A-06 order inside one play]]).

```yaml
- name: Configure web servers
  hosts: webservers
  roles:
    - role: webserver
      vars:
        webserver_port: 8080
```

**`include_role`, decided while running.** The role is pulled in when the run reaches this task. Conditions and loops on it decide whether, and how often, it's pulled in. Settings meant for the role's own tasks may need `apply`.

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

**`import_role`, decided in advance.** The role's tasks are copied in when Ansible first reads the playbook, and run at this spot in the task list. Conditions and tags on an import are copied onto every task it brings in, which is why imports and includes behave differently.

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
| Worked out | When Ansible first reads the playbook | When the run reaches the task |
| `when`, `tags` | Copied onto every imported task | Apply only to the include itself |
| `loop` | Not possible | Possible |
| `--list-tasks` | Shows the tasks | Can't see inside |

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

**What this example role needs:** a working `templates/nginx.conf.j2` file, the `community.general` collection installed, and UFW on the managed machine if you keep that task. Installing and setting up UFW is a separate job; opening a port doesn't switch the firewall on.

**What changed?** The playbook now just names one reusable role, and the role takes care of the individual steps.

## 6. Roles that reuse other roles

Inside a role's tasks:

```yaml
- name: Set up monitoring
  ansible.builtin.include_role:
    name: mylab.infrastructure.monitoring
```

Two common approaches:

- **`ansible.builtin.import_role`**: copied in when Ansible first reads the playbook.
- **`ansible.builtin.include_role`**: pulled in while the playbook runs.

A role can also list other roles it needs in `meta/main.yml`; those run first. Each of these ways runs things at different times and treats variables a bit differently, so choose on purpose. Calling a role from another collection is covered in [[ansible-collections_en#6. Combining content across collections|III-A-12 combining collections]].

See [Ansible — Reusing roles](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse_roles.html).
