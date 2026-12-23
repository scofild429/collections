---
title: "III-A-11 Ansible 角色"
unlisted: true
permalink: infra/ansible/ansible_roles_zh
---

[[ansible-roles_en|III-A-11 English]] · [[infrastructure/ansible/index|III-A Ansible]] · [[ansible-overview_zh|III-A-01 Ansible 总览]]

**角色**（role）是为一项工作准备好的一整包东西，比如“搭一台网站服务器”：任务，加上它们需要的变量、handler、模板和文件。就像一份菜谱可以用在很多顿饭里，一个角色也可以被很多 play 和项目使用。

这一篇讲角色的文件夹怎样排布、在 play 里用角色的三种方式、导入（import）和包含（include）有什么不同、一个完整的示例角色，以及使用其他角色的角色。这一篇对应海报面板 O 中关于角色的那一半；把角色打包进集合见 [[ansible-collections_zh|III-A-12 集合]]。

![III-A-07 海报面板 O：角色、include 与集合（英文）](ansible_summary_a3_page2.svg)

## 1. 什么是角色

**角色** 把任务和变量、handler、模板、普通文件以及关于它自己的一些信息放在一起，用来完成一项较大的配置工作。一个模块做一件事；一个角色把许多任务组织起来。例如，一个 `webserver` 角色可能会：

1. 安装 Nginx。
2. 生成配置文件。
3. 在防火墙上放行。
4. 启动服务并设为开机自启。
5. 配置变化时重启 Nginx。

## 2. 角色目录结构

独立的角色放在项目的 `roles/` 文件夹里：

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

| 角色文件夹 | 典型用途 |
|---|---|
| `tasks/` | 角色的任务，按顺序执行；从 `tasks/main.yml` 开始 |
| `handlers/` | 由 `notify` 触发的任务，例如重启服务 |
| `defaults/` | 留给使用者改的默认值（最弱，很容易替换） |
| `vars/` | 角色自己的变量；一般优先于 defaults（不该被改的值） |
| `templates/` | 供 `template` 模块使用的 Jinja2 模板（`.j2`） |
| `files/` | 供 `copy`、`script` 等任务使用的普通文件 |
| `meta/` | 关于角色的信息、它依赖什么，以及去哪里找集合 |

只建你需要的文件夹。`defaults/main.yml` 放容易替换的默认值；`vars/main.yml` 的优先级更高。所以两者不是放同一种东西的两个地方（[[ansible-variables-jinja2-and-vault_zh#2. 变量优先级|III-A-09 第 1 级与第 5 级]]）。用 `ansible-galaxy role init hpc_node` 给新角色建好文件夹。参见 [Ansible roles](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse_roles.html)。

## 3. 使用角色的三种方式

下面是三个不同的 play，选一个用。每个都假设你的项目里有 `webserver` 角色，清单里有一个叫 `webservers` 的组。如果角色来自一个集合，就用它的全名（FQCN）代替 `webserver`。

**写在 play 上的 `roles`。**列在这里的角色，在 play 的普通 `tasks:` 之前运行（[[ansible-play-execution-and-results_zh#1. 一个 play 内的执行顺序|III-A-06 一个 play 内的执行顺序]]）。

```yaml
- name: Configure web servers
  hosts: webservers
  roles:
    - role: webserver
      vars:
        webserver_port: 8080
```

**`include_role`，运行时决定。**运行到这个任务时才把角色拉进来。它上面的条件和循环决定拉不拉、拉几次。如果想让某些设置作用到角色自己的任务上，可能需要 `apply`。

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

**`import_role`，事先决定。**Ansible 第一次读 playbook 时，就把角色的任务复制进来，并在任务列表的这个位置运行。import 上的条件和标签会复制到它带进来的每个任务上，这就是 import 和 include 表现不同的原因。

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
| 什么时候确定 | Ansible 第一次读 playbook 时 | 运行到这个任务时 |
| `when`、`tags` | 复制到每个导入的任务上 | 只作用于 include 本身 |
| `loop` | 不行 | 可以 |
| `--list-tasks` | 能显示里面的任务 | 看不到里面 |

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

**这个示例角色需要什么：**一个能用的 `templates/nginx.conf.j2` 文件，装好 `community.general` 集合；如果你保留 UFW 那个任务，受管机器上还要有 UFW。安装和设置 UFW 是另一件事；放行一个端口并不会把防火墙打开。

**有什么变化？**playbook 现在只需写出一个可复用角色的名字，具体的每一步由角色负责。

## 6. 复用其他角色的角色

在角色的任务里：

```yaml
- name: Set up monitoring
  ansible.builtin.include_role:
    name: mylab.infrastructure.monitoring
```

两种常见做法：

- **`ansible.builtin.import_role`**：在 Ansible 第一次读 playbook 时复制进来。
- **`ansible.builtin.include_role`**：在 playbook 运行过程中拉进来。

一个角色也可以在 `meta/main.yml` 里列出它需要的其他角色；那些角色先运行。这几种方式运行的时机不同，处理变量的方式也略有差别，所以要想清楚再选。调用另一个集合里的角色，见 [[ansible-collections_zh#6. 跨集合组合内容|III-A-12 跨集合组合]]。

参见 [Ansible — Reusing roles](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse_roles.html)。
