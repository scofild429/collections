---
title: "III-A-06 Play Execution"
permalink: infra/ansible/ansible_play_execution_and_results_en
---

[[ansible-play-execution-and-results_zh|III-A-06 中文版]] · [[infrastructure/ansible/index|III-A Ansible]] · [[ansible-overview_en|III-A-01 Ansible Overview]]

This page explains what Ansible does when you run a playbook. It covers the order of the sections inside one play, when handlers run, how many machines are worked on at once, what happens to one task on one machine and what the results in the final PLAY RECAP mean. It follows panel E of the poster. The structure being executed is described in [[ansible-playbook-anatomy_en|III-A-04 Playbook Anatomy]].

![III-A-02 Panel E of the poster: a run, step by step](ansible_summary_a3_page1.svg)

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

Conditions, tags, failures and the rules for roles listed twice all affect what actually runs. This is the layout of a play. It doesn't promise that every machine finishes every role before any machine starts the ordinary tasks: `serial` batches and the [execution strategy](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_strategies.html) matter too (section 3). Because `roles:` at play level run before `tasks:`, use `include_role` or `import_role` inside `tasks:` when a role has to run at a particular point ([[ansible-roles_en#3. Three ways to use a role|III-A-11 three ways to use a role]]). See [role execution order](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse_roles.html#using-roles-at-the-play-level).

## 2. Handlers

A **handler** is a task that only runs when something else asks for it (**notifies** it), typically "restart the service after its config file changed".

- Handlers run at the points marked above (**flush points**), in the order they're **written** (not the order they were notified), and **only once each**, however many tasks notified them.
- Only a task that reports **changed** notifies its handler.
- To run them earlier, use `ansible.builtin.meta: flush_handlers`.
- If a machine fails, its waiting handlers don't run unless `force_handlers: true` ([[ansible-task-keywords-and-error-handling_en#3. Other failure controls|III-A-08 failure controls]]).

## 3. Strategy, serial and throttling

| Setting | Effect |
|---|---|
| default `strategy: linear` | A task finishes on **all** machines (5 at a time) before the next task starts |
| `strategy: free` | Each machine goes ahead at its own speed |
| `serial: 2` | Runs the **whole play** on 2 machines at a time (a rolling update) |
| `throttle` | Limits how many machines run one task at the same time |
| `run_once` | Runs a task on just one machine for the whole batch |
| forks (`-f 20`, `ansible.cfg`) | How many machines Ansible talks to at the same time |

A machine that fails a task **drops out of the play**; the others carry on.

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

The keywords used on this path (`when`, `loop`, `become`, `delegate_to`, `changed_when`, `failed_when`, `register`, `until`, `retries`) are described in [[ansible-task-keywords-and-error-handling_en|III-A-08 Task Keywords and Error Handling]].

## 5. Result states and the play recap

The result states are also the PLAY RECAP counters:

| State | Meaning |
|---|---|
| **ok** | Worked; the machine was already as wanted |
| **changed** | Worked and changed the machine; this is what triggers `notify` |
| **skipped** | Not run: `when` was false, or the module can't do a practice run (check mode) |
| **failed** | Error; the machine is dropped from the rest of the play |
| **unreachable** | Couldn't connect: a problem with SSH, logging in or Python |
| **rescued** | A failure that a `rescue:` section caught |
| **ignored** | A failure allowed by `ignore_errors: true` |

```text
worker01 : ok=5  changed=2  unreachable=0  failed=0
           skipped=1  rescued=0  ignored=0
```

## 6. Idempotency

**Idempotent** means doing it twice has the same effect as doing it once, like pressing a lift button that's already lit. You describe **how things should end up**, and modules only change what's different, so a playbook is safe to run again. A healthy second run reports `changed=0`.

Most modules are built this way: if the machine already looks the way you asked, running again changes nothing. That's a design goal, though, not a promise for every module or command (`command` and `shell` always report changed unless you add `creates:`, `removes:` or `changed_when:`; see [[ansible-modules_en#5. command or shell|III-A-05 command or shell]]).

## 7. Check mode and diff

Check mode (`--check`) goes through the same steps, but modules only **predict** what they would do. Tasks whose module can't predict are skipped, and later tasks may depend on changes that were never made. So it's a **preview, not a proof**. `--diff` adds the before and after text, which can reveal secrets. Whether a module supports check mode and diff is listed in its [[ansible-modules_en#7. Attributes: what a module supports|III-A-05 attributes]].
