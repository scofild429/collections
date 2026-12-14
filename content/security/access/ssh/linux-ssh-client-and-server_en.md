---
title: "VI.D.02 SSH Client and Server"
permalink: notes/linux_handbook/linux_ssh_client_and_server_en
---

[[linux-ssh-client-and-server_zh|VI.D.02 中文版]] · [[security/access/ssh/index|VI.D.00 SSH]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

Day-to-day SSH on Ubuntu: key-based login, short host aliases, the agent, hardening `sshd`, and how I once got a GWDG cloud VM. Why SSH has host keys and user keys, and how SSH certificates work, is explained in [[ssh-host-and-user-keys_en|VI.D.01 SSH Host and User Keys]].

## 1. Keys and passwordless login

```bash
ssh-keygen -t ed25519 -C "LABEL"         # keep the default path unless a key exists; use a passphrase
ssh-copy-id user@host                    # append your public key to the server's authorized_keys
ssh user@host                            # now logs in with the key
```

- `ssh-copy-id localhost` installs your key for logging into **your own machine** as the current user, which tools that SSH to `localhost` need (e.g. Hadoop, some MPI setups).
- Key login fails silently if permissions are too open: `chmod 700 ~/.ssh` and `chmod 600 ~/.ssh/authorized_keys ~/.ssh/id_ed25519`.
- For scripts, use keys with `ssh-agent`, never a literal password.
- For a whole cluster, where every node must log in to every other node, distribute the keys with Ansible as in [[ssh-key-mesh-for-ansible-and-hpc_en|VI.D.03 SSH Key Mesh for Ansible and HPC]].

## 2. Client config: short host names

`~/.ssh/config`:

```text
Host gwdg
    HostName 203.0.113.10
    User cloud
    IdentityFile ~/.ssh/id_ed25519
```

Now `ssh gwdg` is enough, and `scp`/`rsync`/Git use the same alias.

## 3. SSH agent

GNOME already runs an agent. Elsewhere:

```bash
eval "$(ssh-agent -s)"                   # start one only if `ssh-add -l` can't connect
ssh-add ~/.ssh/id_ed25519                # unlock the key once per session
```

## 4. Server hardening

Put settings in a drop-in file such as `/etc/ssh/sshd_config.d/10-local.conf`:

```text
PasswordAuthentication no
PermitRootLogin prohibit-password
# AllowUsers alice bob        # if present, ONLY these users may log in
```

```mermaid
flowchart LR
  D1["sshd_config.d/10-local.conf"] --> D2["sshd_config.d/50-cloud-init.conf"] --> MAIN["/etc/ssh/sshd_config"]
  D1 -.->|"first value read wins"| WIN["Effective setting"]
```

- For each setting **the first value read wins**, and drop-ins are read in name order before the main file. Name yours with a low number so it beats e.g. `50-cloud-init.conf`.
- Log in as a normal user and use `sudo`; root SSH login is rarely needed. `prohibit-password` allows root only with a key; `no` blocks it.
- ⚠️ Test before applying, and **keep your current session open** while you test a new connection:

```bash
sudo sshd -t                              # syntax check; silent = OK
sudo systemctl reload ssh
```

- Ubuntu starts sshd through **socket activation** (`ssh.socket`). After changing `Port` or `ListenAddress`, run `sudo systemctl daemon-reload && sudo systemctl restart ssh.socket`.
- If UFW is active, allow SSH before enabling it: [[linux-firewall-ufw-and-firewalld_en#2. UFW|IV.G.02 Firewall §2]].

## 5. Example: GWDG cloud server (historical)

**(personal)** How I got a GWDG cloud VM. Not re-checked against GWDG's current service; confirm with GWDG before following.

1. Email support@gwdg.de from the university address to request cloud-server access.
2. GWDG website → Cloud Server → Self-service → Create Instance.
3. Open the VNC console to activate the account; save the password.
4. Connect: `ssh cloud@IP` (or the `Host gwdg` entry from §2).
