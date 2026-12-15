---
title: "III-A-03 Ansible Inventory"
permalink: infra/ansible/ansible_inventory_and_connections_en
---

[[ansible-inventory-and-connections_zh|III-A-03 中文版]] · [[infrastructure/ansible/index|III-A Ansible]] · [[ansible-overview_en|III-A-01 Ansible Overview]]

The **inventory** is Ansible's address book. It says **which machines get managed** (the **hosts**), which groups they belong to and what variables go with them. Every play's `hosts:` line and every `--limit` on the command line picks machines from it. This page covers the inventory file, the patterns for picking hosts, the variable files that sit next to it and how Ansible then connects to each machine. It follows panel B of the poster.

![III-A-02 Panel B of the poster: inventory, host patterns and connection variables](ansible_summary_a3_page1.svg)

## 1. Inventory: who gets managed

Here's an inventory file in YAML. The groups match the managed machines drawn in panel A (`cp01` in `kube_control_plane`, the workers in `kube_node`):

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

- `all` contains every host; `children` puts groups inside groups.
- A host can have its own variables (`ansible_host` above); a group's `vars:` apply to every host in it.
- The file can be **YAML or INI**.

See what Ansible actually made of it:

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
| `worker*` | every host whose name starts with `worker` |
| `a:b` | in a or in b |
| `a:&b` | in both a and b |
| `a:!b` | in a but not in b |
| `kube_node[0]` | the first host of the group |

## 3. Variables beside the inventory

Ansible reads files next to the inventory **by their name**: the file name must match a group or host name.

| File | Applies to |
|---|---|
| `group_vars/all.yml` | every host |
| `group_vars/kube_node.yml` | that group |
| `host_vars/worker01.yml` | that host |

Where these sources sit in the precedence order is in [[ansible-variables-jinja2-and-vault_en#2. Variable precedence|III-A-09 variable precedence]] (levels 2 and 4).

**Connection variables** tell Ansible how to reach a machine: `ansible_host`, `ansible_user`, `ansible_port`, `ansible_connection`, `ansible_python_interpreter`.

## 4. Dynamic and implicit inventory

- **Dynamic inventory:** instead of a fixed file, an inventory plugin builds the list of machines each time Ansible runs, by asking a cloud provider, Kubernetes or an asset database (CMDB).
- **Groups and hosts you get for free:** the groups `all` and `ungrouped` always exist, and `localhost` exists even if you don't list it.

## 5. Connections and transport

How Ansible reaches a machine is decided by its **connection plugin**. For Linux machines the default is `ansible.builtin.ssh`: the module's code and its arguments travel over SSH, and the result (as JSON) comes back the same way (panel A). There are other plugins (`local`, network device command lines, NETCONF, web APIs), and many network modules run on the control machine and talk to the device from there. You choose a plugin with the `ansible_connection` variable or the `connection` keyword ([[ansible-task-keywords-and-error-handling_en#1.4 Connection, privileges and delegation|III-A-08 connection keywords]]).

A managed machine only needs SSH and Python; you don't install any Ansible software on it. The SSH keys that let one control machine log in to many others, and the host keys it has to trust, are set up in [[ssh-key-mesh-for-ansible-and-hpc_en|VI-D-03 SSH Key Mesh for Ansible and HPC]].

## 6. SSH file transfer

SSH runs the remote commands too; copying files is only one part of the job. For `ansible.builtin.ssh`, the default way to copy files is `smart`: try SFTP, then SCP, then sending the file through the SSH connection itself. So "Ansible tries SFTP first" is right; "Ansible always uses SFTP" isn't.

To select SFTP explicitly in `ansible.cfg`:

```ini
[ssh_connection]
transfer_method = sftp
```

You can choose old-style SCP with `transfer_method = scp`; with OpenSSH 9 and later, the documented setting for this is `scp_extra_args = -O`. Only do this when you really need the old method. See [SSH connection options](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/ssh_connection.html).
