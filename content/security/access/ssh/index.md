---
title: "SSH"
---

Distinguish the key that identifies a host from the key that identifies a user. Then configure a Linux client and server or distribute keys across an Ansible and HPC environment.

1. [[ssh-host-and-user-keys_en|SSH Host and User Keys]] — the two identities in every SSH login, plus SSH certificates and SSH in a FreeIPA domain.
2. [[linux-ssh-client-and-server_en|SSH Client and Server]] — keys, host aliases, the agent, and hardening `sshd`.
3. [[ssh-key-mesh-for-ansible-and-hpc_en|SSH Key Mesh for Ansible and HPC]] — distributes host and user keys for an Ansible controller and a cluster.

## Related

For centrally managed users and keys, see [[security/access/freeipa/index|FreeIPA]]. For playbooks, see [[ansible-inventory-and-connections_en|Ansible inventory and connections]].
