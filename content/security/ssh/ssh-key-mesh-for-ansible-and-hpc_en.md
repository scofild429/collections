---
title: "VI-D-03 SSH Key Mesh"
aliases:
  - SSH mesh
permalink: infra/ssh_freeipa_and_kubernetes/ssh_key_mesh_for_ansible_and_hpc_en
---

[[ssh-key-mesh-for-ansible-and-hpc_zh|VI-D-03 中文版]] · [[security/ssh/index|VI-D SSH]] · [[identity-and-pki-overview_en|VI-A-01 Identity and PKI Overview]]

A small computing cluster usually needs two kinds of SSH trust. The Ansible controller (the machine that runs setup scripts) logs in to every node as an administrator, and a shared cluster account logs in from every node to every other node, which programs like MPI and job launchers need.

This page plans out those keys, counts how many key pairs you end up with, shows how to set up the first trust safely without ever switching off the "is this really the right server?" check (host-key checking), and gives a tested Ansible playbook that's safe to run again and again (**idempotent**).

The SSH mechanics (host keys, user keys, `known_hosts`, `authorized_keys`) are in [[ssh-host-and-user-keys_en|VI-D-01 SSH: Host Keys, User Keys and SSH Certificates]]; setting up key login by hand for a single machine is in [[linux-ssh-client-and-server_en#1. Keys and passwordless login|VI-D-02 SSH Client and Server, section 1]].

In a FreeIPA domain much of this comes for free: machines that have joined get each other's host keys from IdM, and IdM users can log in with Kerberos tickets ([[ssh-host-and-user-keys_en#8. SSH in a FreeIPA domain|VI-D-01 SSH in a FreeIPA domain]]). The mesh below is for clusters, or local service accounts, that IdM doesn't manage.

![VI-A-03 Panels ④ (key architecture) and ⑤ (Ansible phases) of the poster](cryptography_ssh_workflow_a3.svg)

## 1. Three independent key roles

| Role | Private key held by | Public key installed in | Purpose |
|---|---|---|---|
| **C**: controller admin user key | The administrator account on the controller (passphrase + agent) | The admin account's `authorized_keys` on every node | Ansible and admin work, controller → node |
| **U1–U3**: cluster-user key of each node | The cluster account on that node only | The cluster account's `authorized_keys` on the **other** nodes | Node ↔ node SSH (MPI, starting jobs) |
| **H1–H3**: host key of each node | `sshd` on that node (only root can read it) | `known_hosts` of every machine that connects to the node: the controller, the other nodes, administrators' laptops | Prove each node is really that node |

The controller only needs its own host key if it runs `sshd` (most Linux machines do), and only needs more user keys if you want more separate identities.

## 2. How many key pairs?

```text
Controller:  admin user key pair C           (+ its own host keys if it runs sshd)
Node01:      cluster-user key pair U1  +  host key pair(s) H1
Node02:      cluster-user key pair U2  +  host key pair(s) H2
Node03:      cluster-user key pair U3  +  host key pair(s) H3
```

| Assumption | Count |
|---|---|
| Minimal model (one host key per node, controller without sshd) | 1 + 3 + 3 = **7** |
| Realistic default install (`ssh-keygen -A` → RSA + ECDSA + Ed25519 per node) | 1 + 3 + 3×3 = **13** |
| … and the controller also runs sshd | 13 + 3 = **16** |

For trust you only need to hand out **one** host-key type per node (Ed25519 below), as long as the connecting side prefers that type. OpenSSH's default order puts Ed25519 first (`ssh -G` shows it).

```text
             Controller (C)
           ┌──────┼──────┐   admin logins: C → Node01, Node02, Node03
           ▼      ▼      ▼
        Node01 ◄──────► Node02
           ▲  ╲        ╱  ▲
           │   ╲      ╱   │   peer mesh: each node ↔ each other node (6 directed links)
           │    ▼    ▼    │
           └──► Node03 ◄──┘
```

## 3. Who trusts what

| Machine | Cluster user's `authorized_keys` | Admin user's `authorized_keys` | Trusted host keys (`/etc/ssh/ssh_known_hosts`) |
|---|---|---|---|
| Controller | not needed for outgoing SSH | — | H1, H2, H3 (installed during bootstrap) |
| Node01 | U2, U3 (with `from=`) | C | H2, H3 |
| Node02 | U1, U3 | C | H1, H3 |
| Node03 | U1, U2 | C | H1, H2 |

U and H only mean **public** keys here. Details that matter:

- **Every nickname needs an entry.** `known_hosts` is matched against the name actually typed. If jobs connect to `node01`, `node01.cluster.local`, `10.0.0.11` or a fast-network name such as `node01-ib`, all of them must be listed: `node01,node01.cluster.local,10.0.0.11 ssh-ed25519 AAAA…`.
- **Host trust applies to the whole machine, so put it in `/etc/ssh/ssh_known_hosts`.** Every account on the node (cluster user, admins, services) then trusts the other nodes, and nobody's personal file needs editing.
- **Connecting to yourself:** some job launchers SSH to their own host name. If yours does, add the node's own U to its own `authorized_keys` and its own H to its own known hosts.
- If the administrator and cluster accounts are deliberately the same, their entries sit side by side; keeping the roles apart limits the damage if one key leaks.

## 4. Phase 0: bootstrap trust

Ansible's `host_key_checking` is **on by default and must stay on**. Before the playbook can run:

1. **H1–H3 are trusted on the controller.** Get each fingerprint (a short summary of the key) from a **source you can trust**: the install or cloud-init log, the separate management console, or a host key you made in advance and put on the machine yourself. Compare it with `ssh-keyscan … | ssh-keygen -lf -`, and only then add it to the controller's `known_hosts`.
2. **C is allowed into each node's admin account**, put there when the machine is installed (kickstart, cloud-init `ssh_authorized_keys`) or with a one-time `ssh-copy-id` over a password login whose host key you checked in step 1.

From then on **both sides of every Ansible connection have proved who they are**: the node proved H*i* and the controller proved C. So reading `/etc/ssh/ssh_host_ed25519_key.pub` *through Ansible* is a **trustworthy** way to collect host keys, safer than letting nodes `ssh-keyscan` each other (which anyone in the middle could fake). That's why phase B below collects identities over Ansible.

## 5. Phases A–D: collect identities first, install trust second

```text
Phase 0  Bootstrap (section 4): controller trusts H1–H3; C authorized on the nodes.

Phase A  Prepare accounts and keys
  A1/A2  cluster group and user with FIXED GID/UID on every node; generate Ui (never overwrite)
  A3     host keys Hi exist (ssh-keygen -A only if missing)

Phase B  Collect and validate identities
  B1/B2  read Hi.pub and Ui.pub over the authenticated Ansible connection
  B3     validate: correct key type, public-key material only
  B4     publish   ssh_mesh_identity = {host, aliases, host_key, user_key}
  B5     cluster-wide checks: every node reported; no duplicated host or user keys (cloned image, shared home)

Phase C  Apply trust (consumes ssh_mesh_identity of the PEERS)
  C1     /etc/ssh/ssh_known_hosts: managed block with every peer's aliases + Hj
  C2     cluster user's authorized_keys: every peer's Uj with from="cluster network"
         (other entries are preserved: not exclusive)

Phase D  Verify
  D1     as the cluster user: ssh -o BatchMode=yes -o StrictHostKeyChecking=yes peer true
  D2     host_key_checking is still enabled on the controller
         (controller → node admin login is proven by Ansible having connected at all)
```

Publishing (B4) **doesn't install trust** yet. Keeping "collect", "check" and "install" as separate steps means a bad identity stops the run at B3 or B5, before any node trusts it.

## 6. Reference playbook

Layout:

```text
inventory.ini
group_vars/cluster.yml
ssh_mesh.yml
```

`inventory.ini`:

```ini
[cluster]
node01 ansible_host=10.0.0.11
node02 ansible_host=10.0.0.12
node03 ansible_host=10.0.0.13

[cluster:vars]
ansible_user=admin
```

`group_vars/cluster.yml`:

```yaml
---
# Defaults for the SSH mesh; override per host in host_vars/ if needed.
mesh_user: cluster
mesh_uid: 2001
mesh_gid: 2001
mesh_key_file: .ssh/id_ed25519                   # relative to the user's home
mesh_host_key_file: /etc/ssh/ssh_host_ed25519_key.pub
mesh_known_hosts_file: /etc/ssh/ssh_known_hosts  # system-wide host trust
mesh_authorized_keys_file: ""                    # "" = the user's ~/.ssh/authorized_keys
mesh_source_network: 10.0.0.0/24                 # where peer logins may come from
mesh_aliases: "{{ [inventory_hostname, ansible_host | default(inventory_hostname)] | unique }}"
mesh_peers: "{{ groups['cluster'] | reject('equalto', inventory_hostname) | list }}"   # keeps inventory order (idempotent)
```

`ssh_mesh.yml`:

```yaml
---
# Reference implementation of the four phases (A–D) of the SSH mesh.
# Prerequisite (bootstrap, outside this playbook): the controller can already
# log in to every node as the admin user with key C, and the controller's
# known_hosts already contains H1–H3 verified out of band. Ansible keeps
# host_key_checking enabled (its default), so it never connects to an
# unverified node.
- name: SSH mesh between cluster nodes
  hosts: cluster
  become: true
  # Variables: group_vars/cluster.yml
  tasks:
    # ---------------- Phase A: prepare accounts and keys ----------------
    - name: "A1 | Cluster group with a fixed GID"
      ansible.builtin.group:
        name: "{{ mesh_user }}"
        gid: "{{ mesh_gid }}"
      tags: [phase_a]

    - name: "A2 | Cluster user with a fixed UID and its own Ed25519 key pair (Ui)"
      ansible.builtin.user:
        name: "{{ mesh_user }}"
        uid: "{{ mesh_uid }}"
        group: "{{ mesh_user }}"
        generate_ssh_key: true          # never overwrites an existing key
        ssh_key_type: ed25519
        ssh_key_file: "{{ mesh_key_file }}"
        ssh_key_comment: "{{ mesh_user }}@{{ inventory_hostname }}"
      register: mesh_account
      tags: [phase_a, always]           # later phases need mesh_account

    - name: "A3 | Server host keys (Hi) exist"
      ansible.builtin.command: ssh-keygen -A
      args:
        creates: "{{ mesh_host_key_file | regex_replace('\\.pub$', '') }}"
      tags: [phase_a]

    # ---------------- Phase B: collect and validate identities ----------------
    - name: "B1 | Read the host public key over the authenticated admin connection"
      ansible.builtin.slurp:
        src: "{{ mesh_host_key_file }}"
      register: mesh_host_pub_raw
      tags: [phase_b, phase_c]

    - name: "B2 | Read the cluster-user public key"
      ansible.builtin.slurp:
        src: "{{ mesh_account.ssh_key_file }}.pub"
      register: mesh_user_pub_raw
      tags: [phase_b, phase_c]

    - name: "B3 | Validate both keys: Ed25519, public-key format only"
      ansible.builtin.assert:
        that:
          - (mesh_host_pub_raw.content | b64decode).split() | length >= 2
          - (mesh_host_pub_raw.content | b64decode).split()[0] == 'ssh-ed25519'
          - (mesh_user_pub_raw.content | b64decode).split()[0] == 'ssh-ed25519'
          - "'PRIVATE KEY' not in (mesh_host_pub_raw.content | b64decode)"
          - "'PRIVATE KEY' not in (mesh_user_pub_raw.content | b64decode)"
        fail_msg: "Unexpected key material on {{ inventory_hostname }}"
        quiet: true
      tags: [phase_b, phase_c]

    - name: "B4 | Publish this node's identity as ssh_mesh_identity"
      ansible.builtin.set_fact:
        ssh_mesh_identity:
          host: "{{ inventory_hostname }}"
          aliases: "{{ mesh_aliases }}"
          host_key: "{{ ((mesh_host_pub_raw.content | b64decode).split())[0:2] | join(' ') }}"
          user_key: "{{ (mesh_user_pub_raw.content | b64decode) | trim }}"
      tags: [phase_b, phase_c]

    - name: "B5 | Every node published an identity and no two nodes share a host key"
      ansible.builtin.assert:
        that:
          - groups['cluster'] | map('extract', hostvars, 'ssh_mesh_identity') | select('defined') | list | length == groups['cluster'] | length
          - groups['cluster'] | map('extract', hostvars, ['ssh_mesh_identity', 'host_key']) | unique | length == groups['cluster'] | length
          - groups['cluster'] | map('extract', hostvars, ['ssh_mesh_identity', 'user_key']) | unique | length == groups['cluster'] | length
        fail_msg: "Missing identity or duplicated key (cloned image?). Regenerate before continuing."
        quiet: true
      run_once: true
      tags: [phase_b, phase_c]

    # ---------------- Phase C: apply trust ----------------
    - name: "C1 | Trust peer host keys system-wide (managed block; other lines preserved)"
      ansible.builtin.blockinfile:
        path: "{{ mesh_known_hosts_file }}"
        create: true
        mode: "0644"
        marker: "# {mark} ANSIBLE MANAGED BLOCK: ssh mesh host keys"
        block: |
          {% for peer in mesh_peers %}
          {{ hostvars[peer].ssh_mesh_identity.aliases | join(',') }} {{ hostvars[peer].ssh_mesh_identity.host_key }}
          {% endfor %}
      tags: [phase_c]

    - name: "C2 | Authorize peer cluster-user keys, restricted to the cluster network"
      ansible.posix.authorized_key:
        user: "{{ mesh_user }}"
        path: "{{ mesh_authorized_keys_file or omit }}"
        key: "{{ hostvars[item].ssh_mesh_identity.user_key }}"
        key_options: 'from="{{ mesh_source_network }}",no-agent-forwarding,no-X11-forwarding'
        state: present                 # not exclusive: other authorized entries survive
      loop: "{{ mesh_peers }}"
      tags: [phase_c]

    # ---------------- Phase D: verify ----------------
    - name: "D1 | Node-to-node login works non-interactively with strict host-key checking"
      ansible.builtin.command: >-
        ssh -o BatchMode=yes -o StrictHostKeyChecking=yes -o IdentitiesOnly=yes
        -i {{ mesh_account.ssh_key_file }} {{ item }} true
      become_user: "{{ mesh_user }}"
      loop: "{{ mesh_peers }}"
      changed_when: false
      tags: [phase_d]

    - name: "D2 | Host-key checking is still enabled on the controller"
      ansible.builtin.assert:
        that:
          - lookup('ansible.builtin.config', 'HOST_KEY_CHECKING') | bool
        fail_msg: "host_key_checking was disabled; re-enable it instead of bypassing trust"
        quiet: true
      run_once: true
      delegate_to: localhost
      become: false
      tags: [phase_d]
```

```bash
ansible-playbook -i inventory.ini ssh_mesh.yml --check --diff   # preview
ansible-playbook -i inventory.ini ssh_mesh.yml                  # apply A–D
ansible-playbook -i inventory.ini ssh_mesh.yml --tags phase_c   # re-apply trust only (B runs too: it is tagged phase_c)
```

Tested on three simulated nodes: phases A–C worked, four more runs reported `changed=0` (nothing to change, so it's safe to re-run), a **host key copied on purpose to two nodes** was caught at B5, and D2 failed when `ANSIBLE_HOST_KEY_CHECKING=False` was set. The resulting block on node01:

```text
# BEGIN ANSIBLE MANAGED BLOCK: ssh mesh host keys
node02,10.0.0.12 ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIGko9Lb5…
node03,10.0.0.13 ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIPJcX01r…
# END ANSIBLE MANAGED BLOCK: ssh mesh host keys
```

## 7. Three Ansible pitfalls

Each of these broke an earlier draft of the playbook:

1. **`vars:` set in the play beat the inventory and `host_vars`.** Defaults placed in the play quietly ignored settings for individual hosts. Defaults belong in `group_vars/` (or role `defaults/`).
2. **`--skip-tags` skips a task if *any* of its tags is skipped.** A2 saves `mesh_account`, which later phases need, so it's tagged `always`.
3. **The `difference` filter returns its result in random order** (it goes through a Python `set`). Building `mesh_peers` with it rewrote the `known_hosts` block in a different order on every run and reported `changed`. `reject('equalto', …)` keeps the inventory order.

## 8. UID/GID and shared home directories

- **The same user and group ID numbers (UID/GID)** on every node matter for shared file systems (NFS, Lustre, GPFS, CephFS) and for knowing whose job is whose. They do **not** let anyone log in over SSH. In a FreeIPA domain IdM hands out these numbers ([[freeipa-users-groups-and-policy_en|VI-E-06 users and groups]]).
- **If home folders are shared** (NFS `/home`), `~cluster/.ssh/` is **one** folder for all nodes:
  - Every node making its own key would fight over the same `id_ed25519`, so separate user keys per node are impossible. B5 fails on duplicate user keys, which is the warning you want.
  - The usual design is then **one** cluster-user key pair, made once, whose public key is in the shared `authorized_keys`. Or use host-based login ([[ssh-host-and-user-keys_en#6. Alternatives common in HPC|VI-D-01 alternatives]]).
  - Host keys stay separate per node either way, because `/etc/ssh` is local; keep host trust in the local `/etc/ssh/ssh_known_hosts`.

## 9. Verifying and troubleshooting

D1 is the real test: the cluster user logs in from each node to each other node with `BatchMode=yes` and `StrictHostKeyChecking=yes`, so any missing key or nickname fails straight away instead of asking a question. For failing logins use the symptom table in [[ssh-host-and-user-keys_en#7. Troubleshooting|VI-D-01 SSH troubleshooting]]; the most common mesh problems are a nickname missing from the managed `known_hosts` block, a `from=` network that doesn't match the network connection actually used, and wrong permissions on the cluster user's home folder.

## 10. Summary

```text
Bootstrap  controller trusts H1–H3 (fingerprints verified out of band); C authorized on the nodes
Collect    read Hi and Ui over the authenticated Ansible connection; validate; publish
Check      every node reported; no duplicated keys (cloned image, shared home)
Install    peers' host keys → /etc/ssh/ssh_known_hosts; peers' user keys → authorized_keys with from=
Verify     BatchMode + strict host-key checking from every node to every peer
```
