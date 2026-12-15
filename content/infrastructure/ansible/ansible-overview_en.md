---
title: "III-A-01 Ansible Overview"
permalink: infra/ansible/ansible_overview_en
---

[[ansible-overview_zh|III-A-01 中文版]] · [[infrastructure/ansible/index|III-A Ansible]]

Setting up ten servers by hand means typing the same commands ten times, and making ten chances for a mistake. **Ansible** sets up many machines from one computer, the **control node**. You write down in YAML how each machine should end up, and Ansible sends small programs (**modules**) to the machines over SSH, runs them and collects the results. This page explains how the pieces fit together and where each one is covered in detail. It also maps every panel of the two-page **Ansible Usage Summary** poster to the note that explains it.

![III-A-02 Ansible Usage Summary, page 1: panels A–E](ansible_summary_a3_page1.svg)

## 1. How Ansible works

Panel A of the poster shows the whole system: **one control node pushes work to many managed nodes**.

**The control node** is the computer you run Ansible on (Linux, macOS or WSL). Only it needs `ansible-core` and Python installed; on Ubuntu, see [[ubuntu-pipx-python-applications_en#3. Install Ansible with pipx|VII-D-02 install Ansible with pipx]]. Everything it works from is plain text files, kept in Git:

| Input | Holds | Detail |
|---|---|---|
| `ansible.cfg` | Settings: default inventory, login user, how many machines at once, becoming root, where roles are, SSH options | [[ansible-configuration_en\|III-A-10 Configuration]] |
| `inventory/` | WHO: the machines (hosts) and groups, plus variables in `group_vars/` and `host_vars/` | [[ansible-inventory-and-connections_en\|III-A-03 Inventory]] |
| `playbook.yml` | WHAT: plays that give machines a list of tasks; each task calls one module | [[ansible-playbook-anatomy_en\|III-A-04 Playbook anatomy]] |
| `roles/` | Reusable bundles of tasks, handlers, templates, files and default variables | [[ansible-roles_en\|III-A-11 Roles]] |
| collections | Packages of modules and plugins: `ansible.builtin`, `ansible.posix`, `kubernetes.core` … | [[ansible-collections_en\|III-A-12 Collections]] |
| vault files | Encrypted variables (secrets), only decrypted in memory while running | [[ansible-variables-jinja2-and-vault_en#5. Secrets with Ansible Vault\|III-A-09 Vault]] |

For a quick one-off, you can run a single module without a playbook: `ansible kube_node -m ansible.builtin.ping`.

**The main command, `ansible-playbook`, works step by step** (numbers ① to ⑦ on the poster):

1. Load the **settings**: `ansible.cfg`, environment variables, command-line options.
2. Build the **inventory** and combine the **variables** for every machine.
3. Read the **playbook**; for each **play**, turn `hosts:` into a list of machines.
4. **Collect facts** about each machine with the `setup` module (unless `gather_facts: false`).
5. For each **task**, on each machine (5 at a time by default, called **forks**): fill in the settings with Jinja2, check `when`, send the module.
6. Collect a **result in JSON** from each machine (ok, changed or failed); handle `register` and `notify`.
7. Run any **handlers** that were notified, then print the **PLAY RECAP** summary.

**The managed machines** only need SSH and Python. The module's code and its settings travel over SSH (the default), running as root with `become` (sudo) if asked. On every machine the module (1) compares how things are with how they should be, (2) changes only what's different and (3) reports back in JSON: ok, changed, failed, skipped or unreachable. Then its temporary files are deleted: nothing stays installed and nothing keeps running in the background. That's what the poster's three labels mean: **agentless** (nothing to install on the machines), **push model** (the control node sends the work out) and **idempotent** (running it again changes nothing that's already right).

## 2. The building blocks

Ansible has several related building blocks, and each one solves **a different problem**:

| Concept | What it is | What it does | Programming analogy |
|---|---|---|---|
| **Module** | A tool that does one kind of job | Does the work (install a package, copy a file, set up a device) | A function |
| **Task** | One use of a module, with its settings | Describes one thing you want done | Calling a function |
| **Role** | A reusable, organized set of tasks and the files they need | Carries out a whole setup job | A reusable component |
| **Collection** | A named package of Ansible content, with a version | Bundles and shares modules, roles, plugins and more | A library or package |
| **Playbook** | A YAML file made of plays | Picks machines and brings tasks and roles together | The main program |

**The key relationship:**

> **Playbooks use roles and tasks → tasks call modules → collections package roles, modules, and plugins.**

Modules and roles can come from **different collections**. A role does **not** have to be inside a collection, and a playbook does **not** have to use roles.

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

**Note the dotted lines:** they mean "is packaged in" and "is found through", not "runs". A collection itself never runs anything.

## 3. What executes where

Collections are **stored on the control node**. Ansible reads the playbooks and roles there and works out which modules and plugins they mean. For ordinary Linux machines, it usually goes like this:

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

**But:** not every module runs on the managed machine. Many network modules run on the **control node** and talk to switches and routers through their command line, NETCONF or the maker's API. Local actions, tasks handed to another machine (delegated) and plugins each run in their own way too ([[ansible-inventory-and-connections_en#5. Connections and transport|III-A-03 connections]]).

Who's responsible for what:

| Layer | Examples | Responsibility |
|---|---|---|
| Coordination | Playbook, play, order of tasks | Which machines get which jobs |
| Reuse | Role | How a multi-step setup is organized |
| Work | Module | What to do or change |
| Packaging and naming | Collection | Where related Ansible content is bundled |
| Transport | SSH, network command line, NETCONF, web API | How the work reaches the machines |
| Managed system | Ubuntu machine, Ethernet switch, storage device | Where the changes actually happen |

## 4. Map of the poster

The poster is two A3 pages, with the same colours on both: **1 Metadata** (grey), **2 Operation: module + parameters** (blue), **3 Execution: keywords** (orange), **4 Capabilities: ATTRIBUTES** (purple), plus **Inventory**, **Variables** and **Secrets**. It matches the ansible-core 2.21 documentation as I checked it on 2026-11-13; run `ansible --version` to see which version you have.

![III-A-07 Ansible Usage Summary, page 2: panels F–Q](ansible_summary_a3_page2.svg)

| Panel | Topic | Explained in |
|---|---|---|
| A | How Ansible works | this note, section 1 |
| B | Inventory | [[ansible-inventory-and-connections_en\|III-A-03 Inventory and Connections]] |
| C | Playbook anatomy, keyword levels | [[ansible-playbook-anatomy_en\|III-A-04 Playbook Anatomy]] |
| D | The four-part model; module attributes | [[ansible-playbook-anatomy_en#3. The four-part model\|III-A-04 Playbook Anatomy]]; [[ansible-modules_en#7. Attributes: what a module supports\|III-A-05 Modules]] |
| E | A run, step by step | [[ansible-play-execution-and-results_en\|III-A-06 Play Execution and Results]] |
| F, G, H | Built-in modules, high-value modules, `ansible-doc` | [[ansible-modules_en\|III-A-05 Modules]] |
| I, J | Task keywords; block, rescue, always | [[ansible-task-keywords-and-error-handling_en\|III-A-08 Task Keywords and Error Handling]] |
| K, L, M | Variables, Jinja2, Vault | [[ansible-variables-jinja2-and-vault_en\|III-A-09 Variables, Jinja2 and Vault]] |
| N | `ansible.cfg` | [[ansible-configuration_en\|III-A-10 Configuration]] |
| O | Roles, includes, collections | [[ansible-roles_en\|III-A-11 Roles]]; [[ansible-collections_en\|III-A-12 Collections]] |
| P, Q | Command line, good habits | [[ansible-command-line_en\|III-A-13 Command Line]] |

Both pages are also in one PDF for printing: [[ansible_summary.pdf|III-A-14 ansible_summary.pdf]].

## 5. Reading order

1. [[ansible-inventory-and-connections_en|III-A-03 Inventory and Connections]]: which machines, and how Ansible reaches them.
2. [[ansible-playbook-anatomy_en|III-A-04 Playbook Anatomy]]: what a playbook contains, and the four kinds of lines in a task.
3. [[ansible-modules_en|III-A-05 Modules]]: the tools that tasks use.
4. [[ansible-play-execution-and-results_en|III-A-06 Play Execution and Results]]: what happens when the playbook runs.
5. [[ansible-task-keywords-and-error-handling_en|III-A-08 Task Keywords and Error Handling]]: controlling when, how and as which user tasks run.
6. [[ansible-variables-jinja2-and-vault_en|III-A-09 Variables, Jinja2 and Vault]]: data that's different for each machine, and secrets.
7. [[ansible-configuration_en|III-A-10 Configuration]]: `ansible.cfg` and which setting wins.
8. [[ansible-roles_en|III-A-11 Roles]]: reusable workflows.
9. [[ansible-collections_en|III-A-12 Collections]]: packaging, installing and combining content.
10. [[ansible-command-line_en|III-A-13 Command Line]]: the commands and a safe routine for every change.

SSH keys for the control node are prepared in [[ssh-key-mesh-for-ansible-and-hpc_en|VI-D-03 SSH Key Mesh for Ansible and HPC]]. Helm releases can be driven from Ansible too: [[helm-automation-with-ansible_en|III-D-09 Helm Automation with Ansible]], part of the [[helm-overview_en|III-D-01 Helm notes]].

## 6. When to create each building block

| You need to… | Create/use… | Reason |
|---|---|---|
| Install a package or set up a service once | **Task + an existing module** | The smallest useful building block |
| Repeat a multi-step setup on many servers | **Role** | Reuse the steps, variables, handlers and templates |
| Do something no existing module can | **Your own module** | Adds a new, clearly defined job |
| Share several related roles or modules between projects | **Collection** | A name, version numbers, dependencies, publishing |
| Apply roles to chosen groups of machines, in order | **Playbook** | Coordinates the whole setup |

A suggested order for learning:

1. **Modules:** what goes in, what comes out, idempotence and full names (FQCNs).
2. **Tasks and playbooks:** `hosts`, `become`, the inventory, `when`, `register` and handlers.
3. **Roles:** turn repeated tasks into reusable pieces.
4. **Collections:** install what you need, understand namespaces and package your own content.
5. **Putting it together:** role dependencies, `include_role`, `import_role` and testing.

## 7. Common misunderstandings

Each line gives the correction; the link leads to the detail.

| Belief | Correction |
|---|---|
| "A role is just a big module." | Not really. A **module does one job**; a **role coordinates many tasks** and brings the files they need ([[ansible-roles_en#1. What a role is\|III-A-11 roles]]). |
| "A collection runs the role." | No. A **collection only packages and names content**; Ansible runs the tasks that the playbook or roles point to (section 2). |
| "Every role must be in a collection." | No. Roles on their own are fine and very common ([[ansible-collections_en#3. Are collections mandatory?\|III-A-12 collections]]). |
| "A module can only be used by roles from its own collection." | No. A role can use a module from any collection that's installed and works with your versions, best written with its full name ([[ansible-collections_en#6. Combining content across collections\|III-A-12 combining]]). |
| "The `collections:` keyword installs collections." | No. It only says where to look up short names; `ansible-galaxy` installs things ([[ansible-collections_en#4. Name resolution: FQCN or collections keyword\|III-A-12 name resolution]]). |
| "Installing a collection installs everything it needs to run." | Not necessarily. Packages on the target machines, Python libraries, vendor toolkits and logins may need setting up separately ([[ansible-collections_en#5. Installing collections and roles\|III-A-12 installing]]). |
| "Modules always run over SSH on the managed Linux machines." | No. Connection plugins, delegation, local tasks and network modules allow several ways of running (section 3). |

## 8. Quick reference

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

**In one sentence:** **modules do the jobs; roles organize the jobs; collections package reusable Ansible content; playbooks put it all to work across your machines.**

The diagrams in these notes are written in Mermaid, a text format for diagrams, so you can still edit them as text; Quartz and Obsidian draw them.
