---
title: "III.A.06 Ansible Play Execution and Results"
permalink: infra/ansible/ansible_play_execution_and_results_en
---

[[ansible-play-execution-and-results_zh|III.A.06 中文版]] · [[infrastructure/automation/ansible/index|III.A.00 Ansible]] · [[ansible-overview_en|III.A.01 Ansible Overview]]

What the engine does when you run a playbook: the order of the sections inside one play, when handlers run, how hosts are processed in parallel, the path one task takes on one host, and what the result states in the PLAY RECAP mean. It follows panel E of the poster. The structure being executed is described in [[ansible-playbook-anatomy_en|III.A.04 Playbook Anatomy]].

![III.A.02 Panel E of the poster: a run, step by step](ansible_summary_a3_page1.svg)

## 1. Order inside one play

```mermaid
flowchart TD
    F["Gather facts (implicit setup)"] --> PRE["pre_tasks:"] --> H1["flush handlers"]
    H1 --> R["roles: in the listed order"] --> T["tasks: from top to bottom"] --> H2["flush handlers"]
    H2 --> POST["post_tasks:"] --> H3["flush handlers"] --> N["next play, or PLAY RECAP"]
```

The usual successful sequence is:

1. Fact gathering, if enabled.
2. `pre_tasks`, then their notified handlers.
3. Play-level `roles`, with dependencies processed before dependent roles.
4. `tasks`, including any roles imported/included there.
5. Handlers notified by roles/tasks.
6. `post_tasks`, then their notified handlers.

Conditions, tags, failures, and duplicate-role rules affect what actually runs. This is a play structure, not a guarantee that every host completes every role before any host starts ordinary tasks: `serial` batches and the [execution strategy](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_strategies.html) matter (section 3). Because play-level `roles:` run before `tasks:`, use `include_role` or `import_role` inside `tasks:` when a role must run at a particular point ([[ansible-roles_en#3. Three ways to use a role|III.A.11 three ways to use a role]]). See [role execution order](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse_roles.html#using-roles-at-the-play-level).

## 2. Handlers

- Handlers run at the **flush points** shown above, in the order they are **defined** (not the order they were notified), **once each**, however many tasks notified them.
- Only a task that reports **changed** notifies its handler.
- Flush early with `ansible.builtin.meta: flush_handlers`.
- If a host fails, its pending handlers do not run unless `force_handlers: true` ([[ansible-task-keywords-and-error-handling_en#3. Other failure controls|III.A.08 failure controls]]).

## 3. Strategy, serial and throttling

| Setting | Effect |
|---|---|
| default `strategy: linear` | A task finishes on **all** hosts (5 forks at a time) before the next task starts |
| `strategy: free` | Each host runs ahead at its own pace |
| `serial: 2` | Runs the **whole play** on 2 hosts at a time (rolling update) |
| `throttle` | Caps how many hosts run one task at once |
| `run_once` | Runs a task on a single host for the whole batch |
| forks (`-f 20`, `ansible.cfg`) | How many hosts are contacted in parallel |

A host that fails a task **leaves the play**; the other hosts carry on.

## 4. One task on one host

```mermaid
flowchart TD
    A["Template the arguments: variables + Jinja2"] --> W{"when: true?"}
    W -- no --> S["skipped"]
    W -- yes --> L["loop given? repeat the steps below for each item"]
    L --> C["Connect as remote_user, then become (or delegate_to another host)"]
    C --> M["Run the MODULE with its PARAMETERS (--check: only predict)"]
    M --> J["Result JSON → changed_when / failed_when → register"]
    J --> OK["ok: nothing had to change"]
    J --> CH["changed: notify → handlers"]
    J --> FL["failed: until retries → rescue or ignore_errors, else the host leaves the play"]
```

The keywords used on this path (`when`, `loop`, `become`, `delegate_to`, `changed_when`, `failed_when`, `register`, `until`, `retries`) are described in [[ansible-task-keywords-and-error-handling_en|III.A.08 Task Keywords and Error Handling]].

## 5. Result states and the play recap

The result states are also the PLAY RECAP counters:

| State | Meaning |
|---|---|
| **ok** | Succeeded; the host was already in the wanted state |
| **changed** | Succeeded and modified the host; this is what triggers `notify` |
| **skipped** | Not run: `when` was false, or the module lacks check-mode support |
| **failed** | Error; the host is dropped from the rest of the play |
| **unreachable** | No connection: SSH, authentication or Python problem |
| **rescued** | A failure that a `rescue:` section caught |
| **ignored** | A failure allowed by `ignore_errors: true` |

```text
worker01 : ok=5  changed=2  unreachable=0  failed=0
           skipped=1  rescued=0  ignored=0
```

## 6. Idempotency

You describe the **wanted state**, and modules change only what differs, so a playbook is safe to run again. A healthy second run reports `changed=0`.

Modules are commonly designed to be idempotent: if the host already matches the requested state, repeated runs generally do not make unnecessary changes. This is a design goal, not a guarantee for every module or every command (`command` and `shell` always report changed unless you add `creates:`, `removes:` or `changed_when:`; see [[ansible-modules_en#5. command or shell|III.A.05 command or shell]]).

## 7. Check mode and diff

Check mode (`--check`) walks the same path, but modules only **predict**. Tasks whose module lacks check-mode support are skipped, and later tasks may depend on changes that were never made, so it is a **preview, not a proof**. `--diff` adds before and after text and can expose secrets. Whether a module supports check mode and diff is listed in its [[ansible-modules_en#7. Attributes: what a module supports|III.A.05 attributes]].
