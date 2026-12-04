---
title: "Ansible"
---

# Ansible

## Configuration selection and precedence

### Which configuration file is loaded?

Ansible searches in this order and uses the **first file found**, rather than merging the files:

1. The path specified by `ANSIBLE_CONFIG`, if set.
2. `ansible.cfg` in the current working directory.
3. `~/.ansible.cfg`.
4. `/etc/ansible/ansible.cfg`.

Do not assume that setting `ANSIBLE_CONFIG` to a missing file guarantees use of that configuration; verify the selected file with `ansible --version`. Automatic loading from a world-writable current directory is restricted. See [configuration-file discovery](https://docs.ansible.com/ansible/latest/reference_appendices/config.html).

```bash
ANSIBLE_CONFIG=/work/ansible.cfg ansible-playbook -i inventory.ini site.yml
```

The paths above are placeholders for an existing project.

### Which setting wins?

The broad categories, from lower to higher precedence, are:

| Category | Examples |
|---|---|
| Configuration | Selected `ansible.cfg`, then a supported environment override |
| Command-line options | `-u deploy` |
| Playbook keywords | `remote_user: deploy` |
| Variables | Inventory `ansible_user`, play/task variables, extra variables |
| Direct assignment | Options passed directly to a module or plugin where applicable |

This is not a rule that every parameter supports every source. Consult the setting/plugin documentation. Within variables there is a separate precedence hierarchy; `-e` extra variables have the highest variable precedence. An environment variable is not universally the highest-priority setting.

For example, `ansible_user` from inventory can override `-u`, and `-e ansible_user=deploy` overrides other definitions of that variable. A module argument such as `path` is a directly assigned option; its Jinja expression may still resolve a variable. See [Ansible precedence rules](https://docs.ansible.com/ansible/latest/reference_appendices/general_precedence.html).

### Inspect configuration

```bash
ansible --version                   # Version and selected config file
ansible-config list                 # Settings, supported sources, defaults
ansible-config view                 # Contents of the selected config file
ansible-config dump                 # Effective configuration settings
ansible-config dump --only-changed  # Settings changed from defaults
```

`view` requires a selected configuration file. `dump` is not a report of every resolved host/task variable in a playbook.


### Role layout

```text
roles/webserver/
├── tasks/main.yml
├── defaults/main.yml
├── vars/main.yml
├── handlers/main.yml
├── templates/
├── files/
└── meta/main.yml
```

Include only the directories needed. `defaults/main.yml` supplies easily overridden defaults; `vars/main.yml` has higher precedence. These are not interchangeable places for user configuration. See [Ansible roles](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse_roles.html).

## Three ways to use a role

These are alternative plays. Each assumes an existing local `webserver` role and an inventory group named `webservers`. Replace `webserver` with an installed role FQCN when using collection content.

### Play-level `roles`

```yaml
- name: Configure web servers
  hosts: webservers
  roles:
    - role: webserver
      vars:
        webserver_port: 8080
```

### Dynamic `include_role`

The role is included when execution reaches this task. Conditions and loops on the include control whether/how it is included; options intended for its child tasks may need `apply`.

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

### Static `import_role`

The role's tasks are expanded during playbook parsing and execute at this position in the task list. Conditions and tags on an import are applied to the imported tasks; imports and includes therefore behave differently.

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

## Play execution order

The usual successful sequence is:

1. Fact gathering, if enabled.
2. `pre_tasks`, then their notified handlers.
3. Play-level `roles`, with dependencies processed before dependent roles.
4. `tasks`, including any roles imported/included there.
5. Handlers notified by roles/tasks.
6. `post_tasks`, then their notified handlers.

Handlers can also run earlier with `meta: flush_handlers`. Conditions, tags, failures, and duplicate-role rules affect what actually runs. This is a play structure, not a guarantee that every host completes every role before any host starts ordinary tasks: `serial` batches and [execution strategy](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_strategies.html) matter. See [role execution order](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse_roles.html#using-roles-at-the-play-level).

## SSH and file transfer

Ansible's connection plugin controls transport. For `ansible.builtin.ssh`, the default transfer method is `smart`: try SFTP, then SCP, then a piped transfer. It is more precise to say “SFTP is tried first” than “Ansible always uses SFTP.” SSH also executes remote commands; file transfer is only one part of the connection workflow.

To select SFTP explicitly in `ansible.cfg`:

```ini
[ssh_connection]
transfer_method = sftp
```

Legacy SCP can be selected with `transfer_method = scp`; the documented OpenSSH 9+ compatibility setting is `scp_extra_args = -O`. Use this only when the legacy protocol is actually required. See [SSH connection options](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/ssh_connection.html).



---

# Ansible Modules, Roles, and Collections

*A structured guide to their purposes, relationships, interoperability, and practical use.*

## 1. Executive summary

Ansible uses several related building blocks, but they solve **different problems**:

| Concept | What it is | What it does | Programming analogy |
|---|---|---|---|
| **Module** | A unit of functionality | Performs an operation (install package, copy file, configure a device) | Function / API operation |
| **Task** | A call to a module, with arguments and other task settings | Describes one desired action | Function call |
| **Role** | A reusable, structured group of tasks and supporting content | Implements a configuration workflow | Reusable application component |
| **Collection** | A named, versioned package of Ansible content | Groups and distributes modules, roles, plugins, and more | Library / package |
| **Playbook** | A YAML orchestration document containing plays | Selects hosts and brings tasks/roles together | Main program / orchestration |

**The key relationship:**

> **Playbooks use roles and tasks → tasks call modules → collections package roles, modules, and plugins.**

Modules and roles can come from **different collections**. A role does **not** need to be inside a collection, and a playbook does **not** need to use roles.

### 1.1 Big-picture diagram

```mermaid
flowchart TD
    P["Playbook"] --> R["Role"]
    P --> T1["Direct task"]
    R --> T2["Role task"]
    T1 --> M1["Module invocation"]
    T2 --> M2["Module invocation"]
    C["Collection: namespace.collection"] -. "can package" .-> R
    C -. "can provide" .-> M1
    C -. "can provide" .-> M2
```

**Important:** The dotted lines mean *packaging and name resolution*, not execution. A collection itself is **not** an executable workflow.

---

## 2. Modules: individual operations

A **module** performs a particular operation. Ansible runs it as part of a **task**.

Examples:

| Module (FQCN) | Purpose | Source |
|---|---|---|
| `ansible.builtin.apt` | Install or remove packages on Debian/Ubuntu | Built in with `ansible-core` |
| `ansible.builtin.copy` | Copy content/files to managed nodes | Built in with `ansible-core` |
| `ansible.builtin.template` | Render Jinja2 templates | Built in with `ansible-core` |
| `ansible.builtin.service` | Manage services | Built in with `ansible-core` |
| `community.general.ufw` | Manage UFW firewall rules | `community.general` collection |
| `ansible.posix.firewalld` | Manage firewalld | `ansible.posix` collection |

### 2.1 A task invokes a module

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

Interpretation:

- `- name: Ensure Nginx is installed` is the **task name**.
- `ansible.builtin.apt` is the **module** selected by that task.
- `name`, `state`, and `update_cache` are **module arguments**.
- `become: true` is a **play setting** enabling privilege escalation (typically `sudo`).

Modules are commonly designed to be **idempotent**: if the host already matches the requested state, repeated runs generally do not make unnecessary changes. This is a design goal, not a guarantee for every module or every command.

### 2.2 Fully Qualified Collection Name (FQCN)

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

You might see the short name `apt:` instead of `ansible.builtin.apt:`. Both can work, but **FQCNs are preferred in reusable projects**, particularly when third-party collections could define similarly named modules.

---

## 3. Roles: reusable workflows

A **role** groups tasks with variables, handlers, templates, static files, and metadata to solve a larger configuration problem.

For example, a `webserver` role might:

1. Install Nginx.
2. Generate configuration files.
3. Configure firewall access.
4. Start and enable the service.
5. Restart Nginx when configuration changes.

### 3.1 Typical standalone role structure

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
| `tasks/` | Ordered tasks executed by the role |
| `handlers/` | Tasks triggered by `notify`, such as restarting a service |
| `defaults/` | Low-precedence defaults intended for customization |
| `vars/` | Role variables; generally higher precedence than defaults |
| `templates/` | Jinja2 templates for generating configuration |
| `files/` | Static files used by tasks |
| `meta/` | Role metadata, dependencies, and optional collection search configuration |

You can omit directories that you do not need.

### 3.2 Example role implementation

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

### 3.3 Roles may reuse other roles

Inside a role's tasks:

```yaml
- name: Set up monitoring
  ansible.builtin.include_role:
    name: mylab.infrastructure.monitoring
```

Two common approaches:

- **`ansible.builtin.import_role`**: static import, processed when Ansible parses the playbook.
- **`ansible.builtin.include_role`**: dynamic inclusion, processed during execution.

Roles can also declare dependencies in `meta/main.yml`. These mechanisms have different execution and variable-handling details; choose them deliberately.

---

## 4. Collections: namespaced packages

A **collection** packages Ansible content for installation, versioning, and reuse. It can include **roles, modules, filters, lookups, inventory plugins, playbooks, and other supported components**.

Example collection name:

```text
mylab.infrastructure
```

A collection source tree can look like this:

```text
mylab-infrastructure/
├── galaxy.yml
├── README.md
├── roles/
│   ├── webserver/
│   │   ├── tasks/main.yml
│   │   └── handlers/main.yml
│   ├── database/
│   └── monitoring/
├── plugins/
│   ├── modules/
│   │   ├── inspect_network.py
│   │   └── configure_rdma.py
│   ├── filter/
│   └── inventory/
└── playbooks/
```

After installation under a collection search path, the directory hierarchy is conventionally:

```text
ansible_collections/
└── mylab/
    └── infrastructure/
        ├── roles/
        ├── plugins/
        └── ...
```

The names `inspect_network` and `configure_rdma` are **hypothetical custom modules**, not modules guaranteed to exist in Ansible.

### 4.1 Fully qualified names within a collection

| Content | Fully qualified name |
|---|---|
| Collection itself | `mylab.infrastructure` |
| Webserver role | `mylab.infrastructure.webserver` |
| Monitoring role | `mylab.infrastructure.monitoring` |
| Custom network-inspection module | `mylab.infrastructure.inspect_network` |
| Custom RDMA module | `mylab.infrastructure.configure_rdma` |

For roles and modules, these names follow the pattern `namespace.collection.item`.

### 4.2 Are collections mandatory?

**No.** You can write a standalone role in a project's `roles/` directory. You can also load custom modules from configured local module paths such as a project's `library/` directory.

Collections become particularly useful when you want to **version, share, and distribute** related content consistently across projects or teams.

---

## 5. Cross-usage and interoperability

### 5.1 What combinations are possible?

| Combination | Supported? | Example |
|---|---|---|
| Playbook → module | Yes | Task calls `ansible.builtin.apt` directly |
| Playbook → role | Yes | `roles: [mylab.infrastructure.webserver]` |
| Role → module | Yes | Role task calls `community.general.ufw` |
| Role A → Role B | Yes | `include_role` / `import_role` / role dependencies |
| Role in collection A → module in collection B | Yes | `mylab.hpc.rdma_setup` calls `ansible.builtin.apt` |
| Role in collection A → role in collection B | Yes | `include_role` with the other role's FQCN |
| Collection → collection dependency | Yes | Declare dependency in `galaxy.yml` |
| Module → role | Not the normal supported pattern | Modules perform operations; orchestration belongs in tasks/roles/playbooks |

### 5.2 A role can consume modules from multiple collections

```yaml
# roles/webserver/tasks/main.yml
---
- name: Install Nginx using a built-in module
  ansible.builtin.apt:
    name: nginx
    state: present

- name: Configure firewall using a community module
  community.general.ufw:
    rule: allow
    port: "80"
    proto: tcp
```

The role need not belong to either module's collection. **The referenced collections still have to be available on the control node**, and the modules' host-side requirements must be satisfied.

### 5.3 A role can invoke a role from another collection

```yaml
---
- name: Run a monitoring role
  ansible.builtin.include_role:
    name: anotherteam.monitoring.agent
```

This cross-collection invocation requires `anotherteam.monitoring` to be installed or otherwise resolvable. The name is hypothetical.

### 5.4 A playbook can combine many collections

```yaml
---
- name: Prepare servers
  hosts: servers
  become: true

  roles:
    - mylab.infrastructure.webserver
    - mylab.infrastructure.monitoring

  tasks:
    - name: Install iperf3
      ansible.builtin.apt:
        name: iperf3
        state: present

    - name: Allow iperf3's default TCP port
      community.general.ufw:
        rule: allow
        port: "5201"
        proto: tcp
```

**Execution-order detail:** In a play, ordinary `roles:` entries generally run **before** ordinary `tasks:`. For explicit control of ordering among tasks, use `include_role` or `import_role` in `tasks:`. The broader play order is usually `pre_tasks` → roles → tasks → `post_tasks` (with handler execution governed by notification/flush behavior).

### 5.5 Cross-collection relationship diagram

```mermaid
flowchart LR
    P["Playbook"] --> RA["mylab.hpc.rdma_setup role"]
    P --> T["Direct task"]
    RA --> A["ansible.builtin.apt"]
    RA --> U["community.general.ufw"]
    RA --> RB["anotherteam.monitoring.agent role"]
    T --> S["ansible.builtin.service"]
```

**Point:** A role can use modules and roles published by other namespaces, as long as those dependencies are installed and compatible.

---

## 6. Name resolution: FQCNs vs `collections:`

### 6.1 Explicit FQCN (recommended)

```yaml
- name: Allow HTTP
  community.general.ufw:
    rule: allow
    port: "80"
```

There is no ambiguity about where `ufw` comes from.

### 6.2 Collection search list for short names

```yaml
---
- name: Configure firewall
  hosts: servers
  collections:
    - community.general

  tasks:
    - name: Allow HTTP
      ufw:
        rule: allow
        port: "80"
```

`collections:` affects **how Ansible resolves short names**. It does **not** install collections.

A particularly important rule:

> A play's `collections:` search list is **not automatically inherited** by tasks within roles invoked by that play.

A role can declare its own search list in `meta/main.yml` when appropriate:

```yaml
---
collections:
  - community.general
  - ansible.posix
```

Roles inside a collection automatically have their own collection in the search context. To avoid surprises, **prefer FQCNs for modules, roles, and plugins** in shared automation.

---

## 7. Installation, dependencies, and distribution

The primary CLI is **`ansible-galaxy`**.

### 7.1 Install collections

```bash
ansible-galaxy collection install community.general
ansible-galaxy collection install ansible.posix
ansible-galaxy collection list
```

### 7.2 Install standalone roles

```bash
ansible-galaxy role install geerlingguy.nginx
ansible-galaxy role list
```

Be aware of the naming difference:

- `geerlingguy.nginx`: often a **traditional Galaxy role** name (`author.role`).
- `mylab.infrastructure.webserver`: a **role inside a collection** (`namespace.collection.role`).

### 7.3 Declare dependencies in a requirements file

`requirements.yml`:

```yaml
---
collections:
  - name: community.general
  - name: ansible.posix

roles:
  - name: geerlingguy.nginx
```

Install from the requirements file:

```bash
ansible-galaxy install -r requirements.yml
```

For reproducibility, **pin and test versions** compatible with your Ansible Core release and target platforms. Collections can also declare other **collection dependencies** in their `galaxy.yml` metadata.

> **Dependency distinction:** Installing a collection does not necessarily install external Python packages, OS packages, vendor SDKs, or other prerequisites needed to execute its modules.

---

## 8. What executes where?

A collection is **stored on the control node**. Ansible reads playbooks and roles there and resolves the needed module and plugin names.

For conventional Linux targets, a common execution path is:

```mermaid
sequenceDiagram
    participant U as Administrator
    participant C as Ansible control node
    participant H as Managed Linux host
    U->>C: ansible-playbook site.yml
    C->>C: Parse playbook and load roles
    C->>C: Resolve modules and collections
    C->>H: Connect (often SSH)
    C->>H: Run module with task arguments
    H-->>C: Return results (changed, failed, data)
    C-->>U: Display recap
```

**Caveat:** Not every module executes on the managed host. Many network automation modules run on the **control node** and communicate with switches/routers using CLI, NETCONF, or vendor APIs. Local actions, delegated tasks, and plugins also have their own execution models.

### 8.1 Different layers of responsibility

| Layer | Examples | Responsibility |
|---|---|---|
| Orchestration | Playbook, play, task ordering | Which hosts and workflows to configure |
| Reuse | Role | How a multi-step setup is organized |
| Operation | Module | Which action or state change to perform |
| Distribution/name resolution | Collection | Where related Ansible content is packaged |
| Transport | SSH, network CLI, NETCONF, HTTP API | How actions reach managed systems |
| Managed system | Ubuntu host, Ethernet switch, storage device | Where configuration/observations take effect |

---

## 9. Practical HPC / RoCE example

Suppose an HPC environment has Ubuntu compute nodes, RDMA-capable NICs (RNICs), and Ethernet switches supporting RoCE.

You could **design** a collection called `mylab.hpc`:

```text
mylab-hpc/
├── galaxy.yml
├── roles/
│   ├── node_base/
│   │   └── tasks/main.yml
│   ├── rdma_setup/
│   │   └── tasks/main.yml
│   ├── network_test/
│   │   └── tasks/main.yml
│   └── switch_config/
│       └── tasks/main.yml
└── plugins/
    └── modules/
        ├── inspect_rnic.py
        └── inspect_roce.py
```

These role and custom module names are **illustrative**, not an existing published collection.

| Goal | Role | Possible Ansible building blocks |
|---|---|---|
| Base setup | `mylab.hpc.node_base` | `apt`, `copy`, `service` |
| RDMA software setup | `mylab.hpc.rdma_setup` | `apt`, `template`, custom inspection modules |
| Network testing | `mylab.hpc.network_test` | `command`, registered results, assertions |
| Switch configuration | `mylab.hpc.switch_config` | Vendor-supported collections, APIs, network modules |

A playbook might be:

```yaml
---
- name: Configure HPC compute nodes
  hosts: hpc_nodes
  become: true
  roles:
    - mylab.hpc.node_base
    - mylab.hpc.rdma_setup
    - mylab.hpc.network_test

- name: Configure RoCE switches
  hosts: switches
  roles:
    - mylab.hpc.switch_config
```

Conceptual workflow:

```mermaid
flowchart TD
    P["HPC provisioning playbook"] --> H["Compute-node play"]
    P --> S["Switch play"]
    H --> B["node_base role"]
    H --> R["rdma_setup role"]
    H --> N["network_test role"]
    S --> SC["switch_config role"]
    B --> OS["Linux package/file/service modules"]
    R --> RDMA["RDMA configuration and inspection"]
    N --> TEST["iperf3 and RDMA validation tasks"]
    SC --> V["Vendor CLI, NETCONF, or API modules"]
```

**Networking caution:** RoCE requires hardware and network-specific support. Configuring PFC, ECN, QoS, and switch buffers is vendor- and operating-system-dependent. A regular Linux package module does not configure switch ASICs. Use compatible vendor modules or supported interfaces; do not assume every Ethernet switch exposes the same automation API.

---

## 10. Common misunderstandings

**“A role is just a big module.”**  
Not exactly. A **module performs an operation**, while a **role orchestrates tasks** and provides configuration resources.

**“A collection executes the role.”**  
No. A **collection packages and names content**. Ansible executes tasks referenced by the playbook or roles.

**“Every role must be in a collection.”**  
No. Standalone roles are valid and widely used.

**“A module can only be used from its own collection's roles.”**  
No. A role can call a module from any installed/resolvable compatible collection, preferably by FQCN.

**“The `collections:` keyword installs collections.”**  
No. It defines a short-name search context; use `ansible-galaxy` to install content.

**“Installing a collection installs all runtime dependencies.”**  
Not necessarily. Target-side packages, Python libraries, SDKs, and credentials can require separate setup.

**“Modules always execute over SSH on managed Linux machines.”**  
No. Connection plugins, delegation, local tasks, and network modules support several execution patterns.

---

## 11. When should I create each one?

| You need to… | Create/use… | Reason |
|---|---|---|
| Install a package or configure a service once | **Task + existing module** | Smallest useful building block |
| Repeat a multi-step configuration on many servers | **Role** | Reuse workflow, variables, handlers, templates |
| Implement an operation that no existing module supports | **Custom module** | Exposes a new well-defined operation |
| Distribute several related roles/modules across projects | **Collection** | Namespace, versioning, dependencies, publication |
| Apply roles to selected groups of hosts in order | **Playbook** | Infrastructure orchestration |

### Suggested learning sequence

1. **Modules:** learn inputs, outputs, idempotence, and FQCNs.
2. **Tasks and playbooks:** learn `hosts`, `become`, inventory, `when`, `register`, and handlers.
3. **Roles:** factor repeated tasks into reusable components.
4. **Collections:** install dependencies, understand namespaces, and package custom automation.
5. **Advanced composition:** role dependencies, `include_role`, `import_role`, and testing.

---

## 12. Quick reference

```text
Module:      ansible.builtin.apt
Task:        - name: Install a package
               ansible.builtin.apt: ...
Role:        mylab.infrastructure.webserver
Collection:  mylab.infrastructure
Playbook:    site.yml

PLAYBOOK
  ├── calls ROLE(s)
  │     └── runs TASK(s)
  │            └── invoke MODULE(s)
  └── can run TASK(s) directly

COLLECTION = a package/namespace that can provide ROLES + MODULES + PLUGINS
```

**One-sentence takeaway:** **Modules do operations; roles organize operations; collections package reusable Ansible content; playbooks orchestrate it across hosts.**

---

## 13. Official references

- [Ansible — Working with playbooks](https://docs.ansible.com/ansible/latest/playbook_guide/index.html)
- [Ansible — Reusing roles](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse_roles.html)
- [Ansible — Using collections in a playbook](https://docs.ansible.com/ansible/latest/collections_guide/collections_using_playbooks.html)
- [Ansible — Developing collections](https://docs.ansible.com/ansible/latest/dev_guide/developing_collections.html)
- [Ansible — Module index](https://docs.ansible.com/ansible/latest/collections/index_module.html)
- [Ansible — Galaxy user guide](https://docs.ansible.com/ansible/latest/galaxy/user_guide.html)

*Diagrams are written in Mermaid, so they remain editable in Markdown. Editors such as Obsidian and many GitHub Markdown views render Mermaid directly; plain-text editors will display their source code.*