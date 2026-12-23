---
title: "VI-D SSH"
permalink: infra/ssh_freeipa_and_kubernetes/index
cssclasses: [reading-index]
---

Distinguish the key that identifies a host from the key that identifies a user. Then configure a Linux client and server or distribute keys across an Ansible and HPC environment.

- **[[ssh-host-and-user-keys_en|VI-D-01 Host and User Keys]]** — Identify the host and the user in an SSH login. Compare SSH certificates and the use of keys in a FreeIPA domain, then see how SSH differs from [[tls-handshake-and-verification_en|VI-B-01 TLS]].
- **[[linux-ssh-client-and-server_en|VI-D-02 Client and Server]]** — Configure keys, host aliases and the agent, then review how to harden `sshd`. For centrally managed users and keys, see [[security/freeipa/index|VI-E FreeIPA]].
- **[[ssh-key-mesh-for-ansible-and-hpc_en|VI-D-03 SSH Key Mesh]]** — Distribute host and user keys for an Ansible controller and a compute cluster. For playbooks, see [[ansible-inventory-and-connections_en|III-A-03 Ansible inventory and connections]].
