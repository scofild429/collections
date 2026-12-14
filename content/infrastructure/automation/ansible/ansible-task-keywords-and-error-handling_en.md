---
title: "III.A.08 Ansible Task Keywords and Error Handling"
permalink: infra/ansible/ansible_task_keywords_and_error_handling_en
---

[[ansible-task-keywords-and-error-handling_zh|III.A.08 中文版]] · [[infrastructure/automation/ansible/index|III.A.00 Ansible]] · [[ansible-overview_en|III.A.01 Ansible Overview]]

Task keywords are part 3 of the [[ansible-playbook-anatomy_en#3. The four-part model|III.A.04 four-part model]]: they decide on which hosts, when, how, as whom a task runs and what happens with its result. This note lists all 42 task keywords by purpose (panel I of the poster) and shows how to handle failures with `block`, `rescue` and `always` (panel J). Which keywords are also valid on plays and blocks is in [[ansible-playbook-anatomy_en#2. Which keyword is valid at which level|III.A.04 keyword levels]].

![III.A.07 Panels I and J of the poster: task keywords and error handling](ansible_summary_a3_page2.svg)

## 1. Task keywords by purpose

Check any keyword with `ansible-doc -t keyword KEYWORD`.

### 1.1 Describe the task and feed the module

7 keywords.

| Keyword | Meaning |
|---|---|
| `name` | Label in the output; target of `--start-at-task` |
| `action` | Alternative way to state the module |
| `args` | Module parameters as a separate mapping |
| `local_action` | `action` combined with `delegate_to: localhost` |
| `collections` | Search path for short module names |
| `module_defaults` | Default parameters for chosen modules |
| `vars` | Variables scoped to this task |

### 1.2 Conditions and outcomes

8 keywords.

| Keyword | Meaning |
|---|---|
| `when` | Run only if the expression is true |
| `changed_when` | Redefine when the task counts as changed |
| `failed_when` | Redefine when the task counts as failed |
| `ignore_errors` | Continue after a failure (counted as ignored) |
| `ignore_unreachable` | Continue after an unreachable host |
| `any_errors_fatal` | One host fails: the play stops for all hosts |
| `check_mode` | Force (`true`) or exempt (`false`) dry-run here |
| `diff` | Show before and after for this task |

### 1.3 Loops, retries, timing and parallelism

11 keywords.

| Keyword | Meaning |
|---|---|
| `loop` | Repeat per list entry; the entry is `item` |
| `loop_control` | `label`, `loop_var`, `index_var`, `pause`, `extended` |
| `with_<lookup>` | Older loop form: `with_items`, `with_fileglob` … |
| `until` | Retry until the expression is true |
| `retries` | Maximum retries for `until` (default 3) |
| `delay` | Seconds between retries (default 5) |
| `async` | Run in the background; maximum runtime in seconds |
| `poll` | Seconds between checks; `0` = start and move on |
| `run_once` | Run on one host only for the whole batch |
| `throttle` | Limit how many hosts run this task at once |
| `timeout` | Abort the task action after N seconds |

### 1.4 Connection, privileges and delegation

11 keywords.

| Keyword | Meaning |
|---|---|
| `become` | Switch privilege escalation on (default: sudo) |
| `become_user` | User to become (default: root) |
| `become_method` | `sudo`, `su`, `doas` … |
| `become_flags` | Extra flags for the become program |
| `become_exe` | Path of the become executable |
| `remote_user` | The user that logs in |
| `connection` | Connection plugin: `ssh`, `local` … |
| `port` | Port of the connection |
| `delegate_to` | Run this task on another host, e.g. `localhost` |
| `delegate_facts` | Assign gathered facts to the delegated host |
| `environment` | Environment variables for the module run |

### 1.5 Results, handlers, selection and debugging

5 keywords.

| Keyword | Meaning |
|---|---|
| `register` | Save the task result in a variable |
| `notify` | Trigger handlers when the task reports changed |
| `tags` | Labels for `--tags` and `--skip-tags` |
| `no_log` | Hide arguments and results (secrets) |
| `debugger` | Open the task debugger: `on_failed`, `always` … |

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

- `rescue:` runs only if a task in `block:` failed. A failure it handles is counted as **rescued** in the recap ([[ansible-play-execution-and-results_en#5. Result states and the play recap|III.A.06 result states]]).
- `always:` runs whether the block succeeded or failed.
- Keywords on the block (`become` here, also `when` and `tags`) apply to every task inside.

## 3. Other failure controls

| Control | Effect |
|---|---|
| `failed_when:` | Your own failure rule, e.g. `r.rc not in [0, 2]` |
| `changed_when: false` | For read-only commands, so reruns stay clean |
| `ignore_errors: true` | Carry on; the failure is counted as ignored |
| `any_errors_fatal: true` | The first failure stops the play on every host |
| `max_fail_percentage` | Play level: tolerated share of failed hosts per batch |
| `force_handlers: true` | Run notified handlers even after a failure |
| `ansible.builtin.meta` | `flush_handlers`, `end_play`, `end_host`, `clear_host_errors` |
| `fail`, `assert` | Modules that raise your own errors |
