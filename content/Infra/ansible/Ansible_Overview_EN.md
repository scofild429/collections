---
title: "Ansible Overview"
---

# Ansible Overview

中文版：[[Ansible_Overview_ZH]]

Ansible configures many machines from one control node. You describe the wanted state in YAML, and Ansible pushes small programs (modules) over SSH, runs them, and collects the results. This note explains how the pieces fit together and where each one is explained in detail. It also maps every panel of the two-page **Ansible Usage Summary** poster to the note that explains it.

![Ansible Usage Summary, page 1: panels A–E](ansible_summary_A3_page1.svg)

## 1. How Ansible works

Panel A of the poster shows the whole system: **one control node pushes work to many managed nodes**.

**The control node** is where you run Ansible (Linux, macOS or WSL). Only it needs `ansible-core` and Python installed; on Ubuntu, [[Ubuntu_pipx_Python_Applications_EN#3. Install Ansible with pipx|install Ansible with pipx]]. Its project inputs are plain text files, kept in Git:

| Input | Holds | Detail |
|---|---|---|
| `ansible.cfg` | Settings: default inventory, remote user, forks, become, roles path, SSH options | [[Ansible_Configuration_EN\|Configuration]] |
| `inventory/` | WHO: hosts and groups, plus variables in `group_vars/` and `host_vars/` | [[Ansible_Inventory_and_Connections_EN\|Inventory]] |
| `playbook.yml` | WHAT: plays that map hosts to tasks; each task calls one module | [[Ansible_Playbook_Anatomy_EN\|Playbook anatomy]] |
| `roles/` | Reusable bundles of tasks, handlers, templates, files and default variables | [[Ansible_Roles_EN\|Roles]] |
| collections | Packaged modules and plugins: `ansible.builtin`, `ansible.posix`, `kubernetes.core` … | [[Ansible_Collections_EN\|Collections]] |
| vault files | Encrypted variables (secrets), decrypted only in memory during the run | [[Ansible_Variables_Jinja2_and_Vault_EN#5. Secrets with Ansible Vault\|Vault]] |

Without a playbook you can run one module ad hoc: `ansible kube_node -m ansible.builtin.ping`.

**The engine, `ansible-playbook`, works step by step** (numbers ① to ⑦ on the poster):

1. Load **settings**: `ansible.cfg`, environment, CLI flags.
2. Build the **inventory** and merge the **variables** of every host.
3. Parse the **playbook**; for each **play**, resolve `hosts:` into a host list.
4. **Gather facts** with the `setup` module (unless `gather_facts: false`).
5. For each **task**, on each host (5 **forks** in parallel by default): template the arguments with Jinja2, test `when`, send the module.
6. Collect a **JSON result** per host (ok, changed or failed); apply `register` and `notify`.
7. Run the notified **handlers**, then print the **PLAY RECAP**.

**The managed nodes** need only SSH and Python. The module code and its arguments travel over SSH (the default connection), with `become` (sudo) if requested. On every node the module (1) compares the current state with the wanted state, (2) changes only what differs and (3) returns JSON: ok, changed, failed, skipped or unreachable. Its temporary files are then removed: nothing stays installed and no agent keeps running. That is what the poster's three labels mean: **agentless**, **push model**, **idempotent**.

## 2. The building blocks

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

## 3. What executes where

A collection is **stored on the control node**. Ansible reads playbooks and roles there and resolves the needed module and plugin names. For conventional Linux targets, a common execution path is:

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

**Caveat:** Not every module executes on the managed host. Many network automation modules run on the **control node** and talk to switches and routers over CLI, NETCONF or vendor APIs. Local actions, delegated tasks and plugins also have their own execution models ([[Ansible_Inventory_and_Connections_EN#5. Connections and transport|connections]]).

The layers of responsibility:

| Layer | Examples | Responsibility |
|---|---|---|
| Orchestration | Playbook, play, task ordering | Which hosts and workflows to configure |
| Reuse | Role | How a multi-step setup is organized |
| Operation | Module | Which action or state change to perform |
| Distribution/name resolution | Collection | Where related Ansible content is packaged |
| Transport | SSH, network CLI, NETCONF, HTTP API | How actions reach managed systems |
| Managed system | Ubuntu host, Ethernet switch, storage device | Where configuration/observations take effect |

## 4. Map of the poster

The poster is two A3 pages. Its colour code is the same on both: **1 Metadata** (grey), **2 Operation: module + parameters** (blue), **3 Execution: keywords** (orange), **4 Capabilities: ATTRIBUTES** (purple), plus **Inventory**, **Variables** and **Secrets**. It reflects the ansible-core 2.21 documentation as checked on 2026-11-13; run `ansible --version` to see what you have.

![Ansible Usage Summary, page 2: panels F–Q](ansible_summary_A3_page2.svg)

| Panel | Topic | Explained in |
|---|---|---|
| A | How Ansible works | this note, section 1 |
| B | Inventory | [[Ansible_Inventory_and_Connections_EN\|Inventory and Connections]] |
| C | Playbook anatomy, keyword levels | [[Ansible_Playbook_Anatomy_EN\|Playbook Anatomy]] |
| D | The four-part model; module attributes | [[Ansible_Playbook_Anatomy_EN#3. The four-part model\|Playbook Anatomy]]; [[Ansible_Modules_EN#7. Attributes: what a module supports\|Modules]] |
| E | A run, step by step | [[Ansible_Play_Execution_and_Results_EN\|Play Execution and Results]] |
| F, G, H | Built-in modules, high-value modules, `ansible-doc` | [[Ansible_Modules_EN\|Modules]] |
| I, J | Task keywords; block, rescue, always | [[Ansible_Task_Keywords_and_Error_Handling_EN\|Task Keywords and Error Handling]] |
| K, L, M | Variables, Jinja2, Vault | [[Ansible_Variables_Jinja2_and_Vault_EN\|Variables, Jinja2 and Vault]] |
| N | `ansible.cfg` | [[Ansible_Configuration_EN\|Configuration]] |
| O | Roles, includes, collections | [[Ansible_Roles_EN\|Roles]]; [[Ansible_Collections_EN\|Collections]] |
| P, Q | Command line, good habits | [[Ansible_Command_Line_EN\|Command Line]] |

Both pages are also in one PDF for printing: [[ansible_summary.pdf]].

## 5. Reading order

1. [[Ansible_Inventory_and_Connections_EN|Inventory and Connections]]: which hosts, and how Ansible reaches them.
2. [[Ansible_Playbook_Anatomy_EN|Playbook Anatomy]]: what a playbook contains, and the four kinds of lines in a task.
3. [[Ansible_Modules_EN|Modules]]: the operations tasks call.
4. [[Ansible_Play_Execution_and_Results_EN|Play Execution and Results]]: what happens when the playbook runs.
5. [[Ansible_Task_Keywords_and_Error_Handling_EN|Task Keywords and Error Handling]]: controlling when, how and as whom tasks run.
6. [[Ansible_Variables_Jinja2_and_Vault_EN|Variables, Jinja2 and Vault]]: data that differs per host, and secrets.
7. [[Ansible_Configuration_EN|Configuration]]: `ansible.cfg` and which setting wins.
8. [[Ansible_Roles_EN|Roles]]: reusable workflows.
9. [[Ansible_Collections_EN|Collections]]: packaging, installing and combining content.
10. [[Ansible_Command_Line_EN|Command Line]]: the commands and a safe routine for every change.

SSH keys for the control node are prepared in [[SSH_Key_Mesh_for_Ansible_and_HPC_EN|SSH Key Mesh for Ansible and HPC]]. Helm releases can be driven from Ansible too: [[Helm_Automation_with_Ansible_EN|Helm Automation with Ansible]], part of the [[Helm_Overview_EN|Helm notes]].

## 6. When to create each building block

| You need to… | Create/use… | Reason |
|---|---|---|
| Install a package or configure a service once | **Task + existing module** | Smallest useful building block |
| Repeat a multi-step configuration on many servers | **Role** | Reuse workflow, variables, handlers, templates |
| Implement an operation that no existing module supports | **Custom module** | Exposes a new well-defined operation |
| Distribute several related roles/modules across projects | **Collection** | Namespace, versioning, dependencies, publication |
| Apply roles to selected groups of hosts in order | **Playbook** | Infrastructure orchestration |

Suggested learning sequence:

1. **Modules:** learn inputs, outputs, idempotence, and FQCNs.
2. **Tasks and playbooks:** learn `hosts`, `become`, inventory, `when`, `register`, and handlers.
3. **Roles:** factor repeated tasks into reusable components.
4. **Collections:** install dependencies, understand namespaces, and package custom automation.
5. **Advanced composition:** role dependencies, `include_role`, `import_role`, and testing.

## 7. Common misunderstandings

Each line gives the correction; the link leads to the detail.

| Belief | Correction |
|---|---|
| "A role is just a big module." | Not exactly. A **module performs an operation**; a **role orchestrates tasks** and provides configuration resources ([[Ansible_Roles_EN#1. What a role is\|roles]]). |
| "A collection executes the role." | No. A **collection packages and names content**; Ansible executes tasks referenced by the playbook or roles (section 2). |
| "Every role must be in a collection." | No. Standalone roles are valid and widely used ([[Ansible_Collections_EN#3. Are collections mandatory?\|collections]]). |
| "A module can only be used from its own collection's roles." | No. A role can call a module from any installed, resolvable, compatible collection, preferably by FQCN ([[Ansible_Collections_EN#6. Combining content across collections\|combining]]). |
| "The `collections:` keyword installs collections." | No. It defines a short-name search context; `ansible-galaxy` installs content ([[Ansible_Collections_EN#4. Name resolution: FQCN or collections keyword\|name resolution]]). |
| "Installing a collection installs all runtime dependencies." | Not necessarily. Target-side packages, Python libraries, SDKs and credentials can need separate setup ([[Ansible_Collections_EN#5. Installing collections and roles\|installing]]). |
| "Modules always execute over SSH on managed Linux machines." | No. Connection plugins, delegation, local tasks and network modules support several execution patterns (section 3). |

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

**One-sentence takeaway:** **Modules do operations; roles organize operations; collections package reusable Ansible content; playbooks orchestrate it across hosts.**

The diagrams in these notes are written in Mermaid, so they stay editable as text; Quartz and Obsidian render them.
