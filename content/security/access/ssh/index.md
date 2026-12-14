---
title: "VI.D.00 SSH"
cssclasses: [reading-index]
---

Distinguish the key that identifies a host from the key that identifies a user. Then configure a Linux client and server or distribute keys across an Ansible and HPC environment.

- **[[ssh-host-and-user-keys_en|VI.D.01 SSH Host and User Keys]]** — Identify the host and the user in an SSH login. Compare SSH certificates and the use of keys in a FreeIPA domain.
- **[[linux-ssh-client-and-server_en|VI.D.02 SSH Client and Server]]** — Configure keys, host aliases and the agent, then review how to harden `sshd`. For centrally managed users and keys, see [[security/access/freeipa/index|VI.E.00 FreeIPA]].
- **[[ssh-key-mesh-for-ansible-and-hpc_en|VI.D.03 SSH Key Mesh for Ansible and HPC]]** — Distribute host and user keys for an Ansible controller and a compute cluster. For playbooks, see [[ansible-inventory-and-connections_en|III.A.03 Ansible inventory and connections]].
