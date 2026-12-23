---
title: "III-A-12 Ansible Collections"
permalink: infra/ansible/ansible_collections_en
---

[[ansible-collections_zh|III-A-12 中文版]] · [[infrastructure/ansible/index|III-A Ansible]] · [[ansible-overview_en|III-A-01 Ansible Overview]]

A **collection** is a package of Ansible add-ons, such as roles, modules and plugins, shipped together under one name (`namespace.collection`) with a version number. It's how people share Ansible content, much like an app bundle.

This page covers what a collection contains, how its contents are named, how Ansible works out short names, how to install collections and roles with `ansible-galaxy`, how pieces from different collections fit together, and an example design for an HPC collection. It follows the collection half of panel O of the poster.

![III-A-07 Panel O of the poster: roles, includes and collections](ansible_summary_a3_page2.svg)

## 1. What a collection is

A **collection** bundles Ansible content so it can be installed, versioned and reused. It can include **roles, modules, filters, lookups, inventory plugins, playbooks and other parts**. `ansible-core` only comes with `ansible.builtin`; everything else is installed from Galaxy (Ansible's public library) or somewhere else (section 5).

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

Once installed in a folder where Ansible looks for collections, the layout is usually:

```text
ansible_collections/
└── mylab/
    └── infrastructure/
        ├── roles/
        ├── plugins/
        └── ...
```

`inspect_network` and `configure_rdma` are **made-up custom modules** for this example; they don't exist in Ansible.

## 2. Fully qualified names inside a collection

| Content | Fully qualified name |
|---|---|
| Collection itself | `mylab.infrastructure` |
| Webserver role | `mylab.infrastructure.webserver` |
| Monitoring role | `mylab.infrastructure.monitoring` |
| Custom network-inspection module | `mylab.infrastructure.inspect_network` |
| Custom RDMA module | `mylab.infrastructure.configure_rdma` |

For roles and modules, these names follow the pattern `namespace.collection.item` (the module form is explained in [[ansible-modules_en#2. Fully qualified collection names|III-A-05 FQCN]]).

## 3. Are collections mandatory?

**No.** You can write a role on its own in a project's `roles/` folder ([[ansible-roles_en#2. Role directory layout|III-A-11 role layout]]). You can also load your own modules from local folders, such as a project's `library/` folder.

Collections really pay off when you want to **give versions to, share and hand out** related content in the same way across projects or teams.

## 4. Name resolution: FQCN or collections keyword

**Explicit FQCN (recommended):**

```yaml
- name: Allow HTTP
  community.general.ufw:
    rule: allow
    port: "80"
```

There's no doubt about where `ufw` comes from.

**A list of collections to search for short names:**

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

`collections:` only changes **where Ansible looks up short names**. It does **not** install anything.

One rule that catches people out:

> A play's `collections:` list is **not passed down** to the tasks inside roles that the play uses.

A role can declare its own search list in `meta/main.yml` when appropriate:

```yaml
---
collections:
  - community.general
  - ansible.posix
```

Roles inside a collection automatically search their own collection. To avoid surprises, **use full names (FQCNs) for modules, roles and plugins** in anything you share.

## 5. Installing collections and roles

The main command is **`ansible-galaxy`**.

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

Watch the difference in names:

- `geerlingguy.nginx`: usually an **old-style Galaxy role** (`author.role`).
- `mylab.infrastructure.webserver`: a **role inside a collection** (`namespace.collection.role`).

List what your project needs in a requirements file, `requirements.yml`:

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
| `kubernetes.core` | `k8s`, `k8s_info`, `helm` ([[helm-automation-with-ansible_en\|III-D-09 Helm automation]]) |

To get the same result every time, **fix the versions and test them** with your Ansible Core version and your target systems. A collection can also list other collections it needs, in its `galaxy.yml` file.

> **Watch out:** installing a collection doesn't necessarily install the Python packages, system packages, vendor toolkits or anything else its modules need to run.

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
| Module → role | Not the normal way | Modules do single jobs; coordinating jobs belongs in tasks, roles and playbooks |

**A role can use modules from several collections:**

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

The role doesn't have to belong to either module's collection. **Those collections still have to be installed on the control machine**, and whatever the modules need on the managed machines has to be there too.

**A role can call a role from another collection:**

```yaml
---
- name: Run a monitoring role
  ansible.builtin.include_role:
    name: anotherteam.monitoring.agent
```

For this to work, `anotherteam.monitoring` has to be installed (or findable some other way). The name is made up.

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

Here the two roles run before the two tasks, because play-level `roles:` run before `tasks:` ([[ansible-play-execution-and-results_en#1. Order inside one play|III-A-06 order inside one play]]).

```mermaid
flowchart LR
    P["Playbook"] --> RA["mylab.hpc.rdma_setup role"]
    P --> T["Direct task"]
    RA --> A["ansible.builtin.apt"]
    RA --> U["community.general.ufw"]
    RA --> RB["anotherteam.monitoring.agent role"]
    T --> S["ansible.builtin.service"]
```

**The point:** a role can use modules and roles published by others, as long as they're installed and work with your versions.

## 7. Designing a collection: an HPC and RoCE example

Say you run an HPC cluster: Ubuntu compute machines, network cards that support RDMA (fast direct memory transfers; such cards are called RNICs) and Ethernet switches that support RoCE (RDMA over Ethernet). You could **design** a collection called `mylab.hpc`:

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

These role and module names are **examples**; no such collection has been published.

| Goal | Role | Ansible pieces it might use |
|---|---|---|
| Basic setup | `mylab.hpc.node_base` | `apt`, `copy`, `service` |
| RDMA software setup | `mylab.hpc.rdma_setup` | `apt`, `template`, your own checking modules |
| Network testing | `mylab.hpc.network_test` | `command`, saved results, assertions |
| Switch settings | `mylab.hpc.switch_config` | The switch maker's collections, APIs, network modules |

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

How it fits together:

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

**A word of caution on networking:** RoCE needs support from the hardware and the network itself. How you set up PFC, ECN, QoS and switch buffers depends on the switch maker and its operating system. A normal Linux package module can't configure a switch's chips. Use modules or interfaces the switch maker supports, and don't assume every Ethernet switch can be automated the same way. The settings that must agree between hosts and switches are listed in [[roce-configuration-and-troubleshooting_en#4. Settings that must agree|IV-L-06 RoCE settings that must agree]].

## 8. References

- [Ansible — Using collections in a playbook](https://docs.ansible.com/ansible/latest/collections_guide/collections_using_playbooks.html)
- [Ansible — Developing collections](https://docs.ansible.com/ansible/latest/dev_guide/developing_collections.html)
- [Ansible — Galaxy user guide](https://docs.ansible.com/ansible/latest/galaxy/user_guide.html)
