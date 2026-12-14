---
title: "III.A.11 Ansible 角色"
unlisted: true
permalink: infra/ansible/ansible_roles_zh
---

[[ansible-roles_en|III.A.11 English]] · [[infrastructure/automation/ansible/index|III.A.00 Ansible]] · [[ansible-overview_zh|III.A.01 Ansible 总览]]

角色把一套多步骤配置（任务，加上它们需要的变量、handler、模板和文件）打包起来，让许多 play 和项目都能复用。本篇介绍角色目录结构、在 play 中调用角色的三种方式、静态导入与动态包含的区别、一个完整的示例角色，以及复用其他角色的角色。对应海报面板 O 中关于角色的一半；把角色打包进集合见 [[ansible-collections_zh|III.A.12 集合]]。

![III.A.07 海报面板 O：角色、include 与集合（英文）](ansible_summary_a3_page2.svg)

## 1. 什么是角色

**角色**把任务与变量、handler、模板、静态文件和元数据组合在一起，解决一个较大的配置问题。模块执行一个操作；角色编排许多任务。例如，一个 `webserver` 角色可能会：

1. 安装 Nginx。
2. 生成配置文件。
3. 配置防火墙放行。
4. 启动服务并设为开机自启。
5. 配置变化时重启 Nginx。

## 2. 角色目录结构

独立角色放在项目的 `roles/` 目录中：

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

| 角色目录 | 典型用途 |
|---|---|
| `tasks/` | 角色按顺序执行的任务；`tasks/main.yml` 是入口 |
| `handlers/` | 由 `notify` 触发的任务，例如重启服务 |
| `defaults/` | 低优先级的默认值，供使用者定制（容易覆盖） |
| `vars/` | 角色变量；一般比 defaults 优先级高（不应被改动的值） |
| `templates/` | 供 `template` 模块使用的 Jinja2 模板（`.j2`） |
| `files/` | 供 `copy`、`script` 等任务使用的静态文件 |
| `meta/` | 角色元数据、依赖，以及可选的集合搜索配置 |

只建需要的目录。`defaults/main.yml` 提供容易覆盖的默认值；`vars/main.yml` 优先级更高。两者不能互换着用来放用户配置（[[ansible-variables-jinja2-and-vault_zh#2. 变量优先级|III.A.09 第 1 级与第 5 级]]）。用 `ansible-galaxy role init hpc_node` 生成新角色的骨架。参见 [Ansible roles](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse_roles.html)。

## 3. 使用角色的三种方式

下面是三种可替换的 play 写法。每种都假设本地已有 `webserver` 角色，清单中有名为 `webservers` 的组。使用集合中的内容时，把 `webserver` 换成已安装角色的 FQCN。

**Play 级别的 `roles`。**Play 级别的角色在 play 的普通 `tasks:` 之前运行（[[ansible-play-execution-and-results_zh#1. 一个 play 内的执行顺序|III.A.06 一个 play 内的执行顺序]]）。

```yaml
- name: Configure web servers
  hosts: webservers
  roles:
    - role: webserver
      vars:
        webserver_port: 8080
```

**动态 `include_role`。**执行到这个任务时才包含角色。include 上的条件和循环决定是否包含、怎样包含；要作用于其子任务的选项可能需要 `apply`。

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

参见 [`include_role`](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/include_role_module.html)。

**静态 `import_role`。**角色的任务在解析 playbook 时展开，并在任务列表中的这个位置执行。import 上的条件和标签会应用到被导入的每个任务上；因此 import 和 include 的行为不同。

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

参见 [`import_role`](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/import_role_module.html)。

## 4. 静态导入还是动态包含

同样的规则适用于任务（`import_tasks` / `include_tasks`）和角色（`import_role` / `include_role`）：

| | `import_*`（静态） | `include_*`（动态） |
|---|---|---|
| 解析时机 | 解析 playbook 时 | 运行到该任务时 |
| `when`、`tags` | 复制到每个被导入的任务上 | 只作用于 include 本身 |
| `loop` | 不可以 | 可以 |
| `--list-tasks` | 能列出其中的任务 | 看不到内部 |

## 5. 示例：webserver 角色

`roles/webserver/defaults/main.yml`：

```yaml
---
webserver_package: nginx
webserver_port: 80
```

`roles/webserver/tasks/main.yml`：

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

`roles/webserver/handlers/main.yml`：

```yaml
---
- name: Restart Nginx
  ansible.builtin.service:
    name: nginx
    state: restarted
```

`site.yml`：

```yaml
---
- name: Configure web servers
  hosts: webservers
  become: true

  roles:
    - webserver
```

**这个示例角色的前提：**提供一个有效的 `templates/nginx.conf.j2` 文件，安装 `community.general` 集合；如果用到 UFW 任务，确保受管主机上有 UFW。安装和配置 UFW 是另一回事；放行端口本身并不会启用防火墙。

**有什么变化？**Playbook 现在只引用一个可复用的角色，具体的模块调用由角色负责。

## 6. 复用其他角色的角色

在角色的任务中：

```yaml
- name: Set up monitoring
  ansible.builtin.include_role:
    name: mylab.infrastructure.monitoring
```

两种常见做法：

- **`ansible.builtin.import_role`**：静态导入，在 Ansible 解析 playbook 时处理。
- **`ansible.builtin.include_role`**：动态包含，在执行过程中处理。

角色也可以在 `meta/main.yml` 中声明依赖；依赖在需要它的角色之前运行。这几种机制在执行方式和变量处理上各有细节差异，要有意识地选择。调用另一个集合中的角色，见 [[ansible-collections_zh#6. 跨集合组合内容|III.A.12 跨集合组合]]。

参见 [Ansible — Reusing roles](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse_roles.html)。
