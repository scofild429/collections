---
title: "III.A.03 Ansible Inventory and Connections"
permalink: infra/ansible/ansible_inventory_and_connections_en
---

[[ansible-inventory-and-connections_zh|III.A.03 中文版]] · [[infrastructure/automation/ansible/index|III.A.00 Ansible]] · [[ansible-overview_en|III.A.01 Ansible Overview]]

The inventory says **who gets managed**: hosts, the groups they belong to and the variables attached to them. Every play's `hosts:` line and every `--limit` on the command line selects from it. This note covers the inventory file, host patterns, the variable files that sit beside it, and how Ansible then reaches each host. It follows panel B of the poster.

![III.A.02 Panel B of the poster: inventory, host patterns and connection variables](ansible_summary_a3_page1.svg)

## 1. Inventory: who gets managed

An inventory file in YAML. The groups match the managed nodes drawn in panel A (`cp01` in `kube_control_plane`, the workers in `kube_node`):

```yaml
# inventory/hosts.yml
all:
  children:
    kube_control_plane:
      hosts:
        cp01:
          ansible_host: 10.0.0.11
    kube_node:
      hosts:
        worker01:
        worker02:
      vars:
        ansible_user: admin
```

- `all` contains every host; `children` nests groups.
- A host entry can carry variables (`ansible_host` above); a group's `vars:` apply to all its hosts.
- The file may be **YAML or INI**.

Inspect what Ansible actually built:

```bash
ansible-inventory -i inventory/hosts.yml --graph   # the group/host tree
ansible-inventory -i inventory/hosts.yml --list    # JSON with every variable
```

## 2. Host patterns

The same patterns work in a play's `hosts:` and in the CLI option `--limit`:

| Pattern | Selects |
|---|---|
| `all` | every host |
| `kube_node` | a group |
| `worker01` | one host |
| `worker*` | wildcard |
| `a:b` | a or b |
| `a:&b` | a and b |
| `a:!b` | a but not b |
| `kube_node[0]` | the first host of the group |

## 3. Variables beside the inventory

Files next to the inventory are **loaded by name**: the file name must match a group or host name.

| File | Applies to |
|---|---|
| `group_vars/all.yml` | every host |
| `group_vars/kube_node.yml` | that group |
| `host_vars/worker01.yml` | that host |

Where these sources sit in the precedence order is in [[ansible-variables-jinja2-and-vault_en#2. Variable precedence|III.A.09 variable precedence]] (levels 2 and 4).

**Connection variables** tell Ansible how to reach a host: `ansible_host`, `ansible_user`, `ansible_port`, `ansible_connection`, `ansible_python_interpreter`.

## 4. Dynamic and implicit inventory

- **Dynamic inventory:** inventory plugins build the host list at run time from a cloud API, Kubernetes or a CMDB, instead of a static file.
- **Implicit groups and hosts:** the groups `all` and `ungrouped` always exist, and `localhost` exists without being listed.

## 5. Connections and transport

Ansible's **connection plugin** controls transport. The default for Linux hosts is `ansible.builtin.ssh`: the module code and its arguments travel over SSH, and the JSON result comes back the same way (panel A). Other plugins exist (`local`, network CLI, NETCONF, HTTP APIs), and many network modules run on the control node and talk to the device from there. You pick a plugin with the `ansible_connection` variable or the `connection` keyword ([[ansible-task-keywords-and-error-handling_en#1.4 Connection, privileges and delegation|III.A.08 connection keywords]]).

The managed node needs only SSH and Python; no agent is installed. The SSH keys that let a control node log in to many nodes, and the host keys it must trust, are set up in [[ssh-key-mesh-for-ansible-and-hpc_en|VI.D.03 SSH Key Mesh for Ansible and HPC]].

## 6. SSH file transfer

SSH also executes the remote commands; file transfer is only one part of the connection workflow. For `ansible.builtin.ssh`, the default transfer method is `smart`: try SFTP, then SCP, then a piped transfer. It is more precise to say "SFTP is tried first" than "Ansible always uses SFTP."

To select SFTP explicitly in `ansible.cfg`:

```ini
[ssh_connection]
transfer_method = sftp
```

Legacy SCP can be selected with `transfer_method = scp`; the documented OpenSSH 9+ compatibility setting is `scp_extra_args = -O`. Use this only when the legacy protocol is actually required. See [SSH connection options](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/ssh_connection.html).
