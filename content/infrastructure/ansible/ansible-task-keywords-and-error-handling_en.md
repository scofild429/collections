---
title: "III-A-08 Keywords and Errors"
permalink: infra/ansible/ansible_task_keywords_and_error_handling_en
---

[[ansible-task-keywords-and-error-handling_zh|III-A-08 中文版]] · [[infrastructure/ansible/index|III-A Ansible]] · [[ansible-overview_en|III-A-01 Ansible Overview]]

Besides saying *what* to do, a task can say on which machines, when, how and as which user it runs, and what to do with its result. Those extra settings are **task keywords**, part 3 of the [[ansible-playbook-anatomy_en#3. The four-part model|III-A-04 four-part model]].

This page lists all 42 task keywords grouped by what they're for (panel I of the poster), and shows how to deal with failures using `block`, `rescue` and `always` (panel J). Which keywords are also valid on plays and blocks is in [[ansible-playbook-anatomy_en#2. Which keyword is valid at which level|III-A-04 keyword levels]].

![III-A-07 Panels I and J of the poster: task keywords and error handling](ansible_summary_a3_page2.svg)

## 1. Task keywords by purpose

Look up any keyword with `ansible-doc -t keyword KEYWORD`.

### 1.1 Describe the task and feed the module

7 keywords.

| Keyword | Meaning |
|---|---|
| `name` | The label shown in the output; what `--start-at-task` looks for |
| `action` | Another way to name the module |
| `args` | The module's settings, written as a separate block |
| `local_action` | `action` plus `delegate_to: localhost` |
| `collections` | Where to look up short module names |
| `module_defaults` | Default settings for chosen modules |
| `vars` | Variables that only exist in this task |

### 1.2 Conditions and outcomes

8 keywords.

| Keyword | Meaning |
|---|---|
| `when` | Run only if the expression is true |
| `changed_when` | Redefine when the task counts as changed |
| `failed_when` | Redefine when the task counts as failed |
| `ignore_errors` | Continue after a failure (counted as ignored) |
| `ignore_unreachable` | Carry on when a machine can't be reached |
| `any_errors_fatal` | If one machine fails, the play stops for all of them |
| `check_mode` | Always do a practice run here (`true`), or never (`false`) |
| `diff` | Show before and after for this task |

### 1.3 Loops, retries, timing and parallelism

11 keywords.

| Keyword | Meaning |
|---|---|
| `loop` | Repeat for each entry in a list; the current entry is `item` |
| `loop_control` | `label`, `loop_var`, `index_var`, `pause`, `extended` |
| `with_<lookup>` | Older loop form: `with_items`, `with_fileglob` … |
| `until` | Retry until the expression is true |
| `retries` | Maximum retries for `until` (default 3) |
| `delay` | Seconds between retries (default 5) |
| `async` | Run in the background; the most seconds it may take |
| `poll` | Seconds between checks on it; `0` = start it and move on |
| `run_once` | Run on just one machine for the whole batch |
| `throttle` | Limit how many machines run this task at the same time |
| `timeout` | Give up on the task after N seconds |

### 1.4 Connection, privileges and delegation

11 keywords.

| Keyword | Meaning |
|---|---|
| `become` | Run as another user, usually root (with sudo by default) |
| `become_user` | Which user to become (default: root) |
| `become_method` | `sudo`, `su`, `doas` … |
| `become_flags` | Extra options for that program |
| `become_exe` | Where that program is |
| `remote_user` | The user that logs in |
| `connection` | How to connect: `ssh`, `local` … |
| `port` | Which port to connect to |
| `delegate_to` | Run this task on a different machine, for example `localhost` |
| `delegate_facts` | Store collected facts under that other machine |
| `environment` | Environment variables while the module runs |

### 1.5 Results, handlers, selection and debugging

5 keywords.

| Keyword | Meaning |
|---|---|
| `register` | Save the task's result in a variable |
| `notify` | Call handlers when the task reports changed |
| `tags` | Labels for `--tags` and `--skip-tags` |
| `no_log` | Hide the settings and results (for secrets) |
| `debugger` | Open the step-by-step debugger: `on_failed`, `always` … |

## 2. Error handling with block, rescue and always

```yaml
- name: Upgrade with a way back
  block:
    - name: Run the upgrade
      ansible.builtin.command: /opt/upgrade.sh
  rescue:                       # only if a task in block failed
    - name: Roll back
      ansible.builtin.command: /opt/rollback.sh
  always:                       # in every case
    - name: Report
      ansible.builtin.debug: {msg: "upgrade step finished"}
  become: true                  # applies to all tasks inside
```

This works like *try / catch / finally* in programming.

- `rescue:` only runs if a task in `block:` failed. A failure it deals with is counted as **rescued** in the recap ([[ansible-play-execution-and-results_en#5. Result states and the play recap|III-A-06 result states]]).
- `always:` runs whether the block worked or failed.
- Keywords set on the block (`become` here, and also `when` and `tags`) apply to every task inside it.

## 3. Other failure controls

| Control | Effect |
|---|---|
| `failed_when:` | Your own rule for what counts as failure, for example `r.rc not in [0, 2]` |
| `changed_when: false` | For commands that only look, so a second run still shows nothing changed |
| `ignore_errors: true` | Carry on; the failure is counted as ignored |
| `any_errors_fatal: true` | The first failure stops the play on every machine |
| `max_fail_percentage` | On a play: how many machines per batch may fail, as a percentage, before stopping |
| `force_handlers: true` | Run notified handlers even after a failure |
| `ansible.builtin.meta` | `flush_handlers`, `end_play`, `end_host`, `clear_host_errors` |
| `fail`, `assert` | Modules that stop with your own error message |
