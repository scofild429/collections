---
title: "III.A.12 Ansible Collections"
permalink: infra/ansible/ansible_collections_en
---

[[ansible-collections_zh|III.A.12 中文版]] · [[infrastructure/automation/ansible/index|III.A.00 Ansible]] · [[ansible-overview_en|III.A.01 Ansible Overview]]

A collection is a named, versioned package of Ansible content: roles, modules and plugins under one `namespace.collection` name. This note covers what a collection contains, how its content is named, how Ansible resolves short names, how to install collections and roles with `ansible-galaxy`, how content from different collections combines, and a worked design for an HPC collection. It follows the collection half of panel O of the poster.

![III.A.07 Panel O of the poster: roles, includes and collections](ansible_summary_a3_page2.svg)

## 1. What a collection is

A **collection** packages Ansible content for installation, versioning, and reuse. It can include **roles, modules, filters, lookups, inventory plugins, playbooks, and other supported components**. `ansible-core` ships only `ansible.builtin`; everything else is installed from Galaxy or another source (section 5).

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

## 2. Fully qualified names inside a collection

| Content | Fully qualified name |
|---|---|
| Collection itself | `mylab.infrastructure` |
| Webserver role | `mylab.infrastructure.webserver` |
| Monitoring role | `mylab.infrastructure.monitoring` |
| Custom network-inspection module | `mylab.infrastructure.inspect_network` |
| Custom RDMA module | `mylab.infrastructure.configure_rdma` |

For roles and modules, these names follow the pattern `namespace.collection.item` (the module form is explained in [[ansible-modules_en#2. Fully qualified collection names|III.A.05 FQCN]]).

## 3. Are collections mandatory?

**No.** You can write a standalone role in a project's `roles/` directory ([[ansible-roles_en#2. Role directory layout|III.A.11 role layout]]). You can also load custom modules from configured local module paths such as a project's `library/` directory.

Collections become particularly useful when you want to **version, share, and distribute** related content consistently across projects or teams.

## 4. Name resolution: FQCN or collections keyword

**Explicit FQCN (recommended):**

```yaml
- name: Allow HTTP
  community.general.ufw:
    rule: allow
    port: "80"
```

There is no ambiguity about where `ufw` comes from.

**Collection search list for short names:**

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

## 5. Installing collections and roles

The primary CLI is **`ansible-galaxy`**.

Install collections:

```bash
ansible-galaxy collection install community.general
ansible-galaxy collection install ansible.posix
ansible-galaxy collection list
```

Install standalone roles:

```bash
ansible-galaxy role install geerlingguy.nginx
ansible-galaxy role list
```

Be aware of the naming difference:

- `geerlingguy.nginx`: often a **traditional Galaxy role** name (`author.role`).
- `mylab.infrastructure.webserver`: a **role inside a collection** (`namespace.collection.role`).

Declare dependencies in a requirements file, `requirements.yml`:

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

Panel O's version installs three collections with `ansible-galaxy collection install -r requirements.yml`. They cover most HPC and Kubernetes work:

| Collection | Useful modules |
|---|---|
| `ansible.posix` | `sysctl`, `mount`, `authorized_key`, `firewalld` |
| `community.general` | `modprobe`, `timezone`, `nmcli`, `lvol` |
| `kubernetes.core` | `k8s`, `k8s_info`, `helm` ([[helm-automation-with-ansible_en\|III.D.09 Helm automation]]) |

For reproducibility, **pin and test versions** compatible with your Ansible Core release and target platforms. Collections can also declare other **collection dependencies** in their `galaxy.yml` metadata.

> **Dependency distinction:** Installing a collection does not necessarily install external Python packages, OS packages, vendor SDKs, or other prerequisites needed to execute its modules.

## 6. Combining content across collections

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

**A role can consume modules from multiple collections:**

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

**A role can invoke a role from another collection:**

```yaml
---
- name: Run a monitoring role
  ansible.builtin.include_role:
    name: anotherteam.monitoring.agent
```

This cross-collection invocation requires `anotherteam.monitoring` to be installed or otherwise resolvable. The name is hypothetical.

**A playbook can combine many collections:**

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

Here the two roles run before the two tasks, because play-level `roles:` run before `tasks:` ([[ansible-play-execution-and-results_en#1. Order inside one play|III.A.06 order inside one play]]).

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

## 7. Designing a collection: an HPC and RoCE example

Suppose an HPC environment has Ubuntu compute nodes, RDMA-capable NICs (RNICs), and Ethernet switches supporting RoCE. You could **design** a collection called `mylab.hpc`:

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

**Networking caution:** RoCE requires hardware and network-specific support. Configuring PFC, ECN, QoS, and switch buffers is vendor- and operating-system-dependent. A regular Linux package module does not configure switch ASICs. Use compatible vendor modules or supported interfaces; do not assume every Ethernet switch exposes the same automation API. The settings that must agree between hosts and switches are listed in [[roce-configuration-and-troubleshooting_en#4. Settings that must agree|IV.K.06 RoCE settings that must agree]].

## 8. References

- [Ansible — Using collections in a playbook](https://docs.ansible.com/ansible/latest/collections_guide/collections_using_playbooks.html)
- [Ansible — Developing collections](https://docs.ansible.com/ansible/latest/dev_guide/developing_collections.html)
- [Ansible — Galaxy user guide](https://docs.ansible.com/ansible/latest/galaxy/user_guide.html)
