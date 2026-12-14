---
title: "VI.D.01 SSH: Host Keys, User Keys and SSH Certificates"
aliases:
  - SSH
permalink: infra/ssh_freeipa_and_kubernetes/ssh_host_and_user_keys_en
---

[[ssh-host-and-user-keys_zh|VI.D.01 中文版]] · [[security/access/ssh/index|VI.D.00 SSH]] · [[identity-and-pki-overview_en|VI.A.01 Identity and PKI Overview]]

SSH authenticates **two different things with two different key pairs**: the server (host key) and the user (user key, password or Kerberos ticket). This note explains how an SSH session is established, how each side is trusted, how `known_hosts` and `authorized_keys` differ, the alternatives used in HPC (host-based authentication, Kerberos, SSH certificates), and how to troubleshoot. Distributing keys across a cluster with Ansible is in [[ssh-key-mesh-for-ansible-and-hpc_en|VI.D.03 SSH Key Mesh for Ansible and HPC]]; the primitives are in [[cryptography-fundamentals_en|VI.A.02 Cryptography Fundamentals]]. Everyday client and server setup on one machine (key login, host aliases, the agent, `sshd` hardening) is in [[linux-ssh-client-and-server_en|VI.D.02 SSH Client and Server]].

![VI.A.03 Panel ⑥ (SSH, two identities) and panel ⑨ (SSH certificates, troubleshooting) of the poster](cryptography_ssh_workflow_a3.svg)

## 1. Two identities

```text
SSH client                                                     SSH server
  user private key  (~/.ssh/id_ed25519)                          host private key (/etc/ssh/ssh_host_*_key)
  known_hosts       (trusted HOST public keys)                   authorized_keys  (allowed USER public keys, per account)

  ① TCP connect, version strings, KEXINIT (algorithm negotiation)
  ② ephemeral key exchange (mlkem768x25519 / curve25519) ─────► │
    │◄──── server's ephemeral share + HOST PUBLIC KEY + SIGNATURE over exchange hash H
  ③ client: verify the signature, look up the host key in known_hosts ✔ (else abort/prompt)
  ④ NEWKEYS ═════════════ transport ENCRYPTED from here on (AEAD session keys) ═════════════
  ⑤ user auth (inside encryption): sign(session-id ‖ request) with the USER PRIVATE KEY ─►
    │                                     server: is the key in authorized_keys for this user? signature valid?
  ⑥ channels: shell / exec / sftp / port forwards, all under session keys
```

## 2. Session establishment, step by step

1. **TCP** connection (port 22 by default).
2. **Version exchange** (`SSH-2.0-OpenSSH_10.2…`) and `SSH_MSG_KEXINIT`. Each side lists its key-exchange, host-key, cipher and MAC algorithms; the first mutually supported entry wins. OpenSSH also advertises `kex-strict-*`, the "strict KEX" countermeasure against the Terrapin attack (CVE-2023-48795; OpenSSH ≥ 9.6).
3. **Ephemeral key exchange.** OpenSSH 10.2 prefers **`mlkem768x25519-sha256`** (hybrid post-quantum), then `sntrup761x25519-sha512`, then `curve25519-sha256` (`ssh -G host | grep kexalgorithms` shows the order). The client sends its ephemeral share. The server replies with its share, **its host public key `K_S`** and a **signature over the exchange hash `H`**. `H` covers the version strings, both KEXINITs, `K_S`, both ephemeral shares and the shared secret. The first `H` becomes the **session identifier**.
4. **Host authentication.** The client verifies the signature with `K_S` and checks that `K_S` is trusted *for the name it dialled* (`known_hosts`, `ssh_known_hosts`, an `@cert-authority` line, SSHFP, or IdM through SSSD). A mismatch aborts the connection (section 3).
5. **`SSH_MSG_NEWKEYS`**: both sides derive symmetric keys from the shared secret and `H`. Default ciphers are ChaCha20-Poly1305 and AES-GCM. **Everything from here on is encrypted.**
6. **User authentication** (`ssh-userauth`). For a public key, the client may first ask whether the key would be acceptable, then signs `session identifier ‖ user ‖ service ‖ key` with the user private key. The session identifier is unique, so the signature cannot be replayed into another session. Other methods: `password`, `keyboard-interactive` (OTP), `gssapi-with-mic` (Kerberos), `hostbased` (section 6).
7. **Authorization and channels** (`ssh-connection`): the server checks the account (`authorized_keys` and its options, `AllowUsers`/`AllowGroups`, PAM account rules such as FreeIPA HBAC), then opens shell, exec or SFTP channels. Keys are renewed periodically (rekeying).

Long-term host and user keys **only sign**. The ephemeral exchange produces the session keys, so stealing a host or user key later does not decrypt recorded sessions (forward secrecy).

## 3. Host keys: authenticating the server

Each server has one host key pair per algorithm, created at installation or first boot (`ssh-keygen -A` creates RSA, ECDSA and Ed25519; OpenSSH 10 no longer supports DSA).

```text
/etc/ssh/ssh_host_ed25519_key       # private, root-only (some distributions use group ssh_keys)
/etc/ssh/ssh_host_ed25519_key.pub   # public
/etc/ssh/ssh_host_ecdsa_key{,.pub}
/etc/ssh/ssh_host_rsa_key{,.pub}
```

Where the client gets trusted host keys: `~/.ssh/known_hosts`, the system-wide `/etc/ssh/ssh_known_hosts`, `@cert-authority` lines (section 9), DNSSEC-signed **SSHFP** records (`VerifyHostKeyDNS yes`), and on FreeIPA clients the host keys stored in IdM (section 8).

```bash
# On the server (or its console): the authoritative fingerprint
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub

# From the client: discover a key (NOT authentication) and print ITS fingerprint for comparison
ssh-keyscan -t ed25519 node01 | ssh-keygen -lf -

# Find / remove known_hosts entries (works with hashed entries; non-22 ports as '[node01]:2222')
ssh-keygen -F node01
ssh-keygen -R node01        # only after you have confirmed a legitimate host-key change
```

- `ssh-keyscan` shows what *something* answering at that address presents, which could be an attacker. **Compare the fingerprint with an authoritative source** (the server console, provisioning output, a configuration-management record) before trusting it.
- `StrictHostKeyChecking`: `yes` refuses unknown keys; `ask` (the default) prompts; `accept-new` accepts unknown keys silently (trust on first use) but still **refuses changed keys**; `no` turns protection off and should never be used.
- **Cloned images:** nodes cloned from one disk image without regenerating host keys share one host key, so any of them (or anyone with the image) can impersonate the others. Regenerate on first boot: `rm /etc/ssh/ssh_host_*; ssh-keygen -A; systemctl restart sshd`.
- `REMOTE HOST IDENTIFICATION HAS CHANGED` means a reinstall, a rotated key, a cloned image or an attack. Find out which through an independent channel, then `ssh-keygen -R` and add the verified new key.
- `UpdateHostKeys` (on by default) lets an already trusted server announce *additional or rotated* host keys over the authenticated connection, which makes planned rotation smooth.

## 4. User keys: authenticating the user

```bash
# Create a user key pair with a passphrase (stored encrypted with a bcrypt KDF)
ssh-keygen -t ed25519 -C "alice@laptop" -f ~/.ssh/id_ed25519
#   hardware-backed alternative (FIDO2 token): ssh-keygen -t ed25519-sk

# Install the public key using an existing login (e.g. a password).
# This first connection is where you accept the HOST key, so verify its fingerprint now.
ssh-copy-id -i ~/.ssh/id_ed25519.pub user@node01

# Connect with exactly this key (stops the agent offering every key it holds)
ssh -i ~/.ssh/id_ed25519 -o IdentitiesOnly=yes user@node01
```

`~/.ssh/authorized_keys` on the server lists the public keys allowed to log in **as that account**. The location can be changed, or replaced by `AuthorizedKeysCommand` (FreeIPA uses this, section 8) or by certificates (section 9). The private key is never transmitted.

**`authorized_keys` options** restrict what a key may do. They are essential for automation keys:

```text
from="10.0.0.0/24",no-agent-forwarding,no-X11-forwarding ssh-ed25519 AAAA… cluster@node02
restrict,command="/usr/local/bin/backup-only" ssh-ed25519 AAAA… backup@nas
expiry-time="20270331" ssh-ed25519 AAAA… contractor@laptop
```

`restrict` turns off all forwarding and PTY allocation, `from=` limits the source address, `command=` forces one command, and `expiry-time=` makes a plain key expire.

**Passphrases and automation:**

- Interactive and administrator keys (including the Ansible controller key) should have a passphrase and be used through `ssh-agent`, or live on a FIDO token.
- Node-to-node cluster keys (MPI, job launchers) usually must work non-interactively, so they are often unencrypted. Compensate with strict permissions, `from=` restrictions, a dedicated unprivileged account and rotation.
- **Agent forwarding (`-A`)** lets anyone with root on the remote host use your agent while you are connected. Prefer `ProxyJump` (`ssh -J bastion node01`), which needs no forwarding.

## 5. `known_hosts` versus `authorized_keys`

| Aspect | `known_hosts` | `authorized_keys` |
|---|---|---|
| Read by | SSH **client** (for host-based auth also the server) | SSH **server** |
| Contains | Trusted **host** public keys, keyed by host name / IP | **User** public keys allowed for one account, plus options |
| Question answered | "Am I talking to the right server?" | "May this key log in as this user, and with which restrictions?" |
| Private counterpart | That server's host private key | That user's private key |
| Locations | `~/.ssh/known_hosts`, `/etc/ssh/ssh_known_hosts` | `~<user>/.ssh/authorized_keys` (configurable) |
| If wrong | `Host key verification failed` or the "CHANGED" warning | `Permission denied (publickey)` |

A host key is not a login key and a user key is not a host identity: putting a host key in `authorized_keys` does not create host trust, and putting a user key in `known_hosts` does not authorize a login. **The exception is host-based authentication**, below.

## 6. Alternatives common in HPC

| Method | How it works | When to use |
|---|---|---|
| **Host-based authentication** | The client *machine* signs with **its host key** (through the setuid helper `ssh-keysign`). The server accepts users from hosts listed in `/etc/ssh/shosts.equiv` whose host keys are in its `/etc/ssh/ssh_known_hosts`. Needs `HostbasedAuthentication yes` on both sides and `EnableSSHKeysign yes` on the client | Passwordless intra-cluster SSH for **all** users without per-user keys. Trust is per machine: one compromised node can act as any user it hosts |
| **Kerberos / GSSAPI** | Users authenticate with Kerberos tickets (`gssapi-with-mic`) | Sites with a Kerberos realm, such as a FreeIPA domain (section 8) |
| **SSH certificates** | Section 9 | Large fleets and short-lived credentials |
| **Per-user keys** | [[ssh-key-mesh-for-ansible-and-hpc_en\|VI.D.03 SSH key mesh]] | Few nodes, or explicit per-node identities required |

## 7. Troubleshooting

Client side:

```bash
ssh -vvv user@node01                                                  # negotiation, offered keys, why auth failed
ssh -o BatchMode=yes -o StrictHostKeyChecking=yes user@node01 true    # non-interactive check
ssh -G user@node01 | grep -Ei 'identityfile|kexalgorithms|stricthostkeychecking|user '
ssh-keygen -lf ~/.ssh/id_ed25519.pub                                  # fingerprint of your key
ssh-add -l                                                            # keys currently in the agent
```

Server side (needs admin rights):

```bash
sudo sshd -t                        # syntax check of sshd_config
sudo sshd -T | grep -Ei 'pubkey|authorizedkeys|strictmodes|passwordauth|hostbased|gssapi'
sudo journalctl -u sshd -e          # Rocky/RHEL   (Debian/Ubuntu: -u ssh)
namei -l ~user/.ssh/authorized_keys # ownership/mode of EVERY directory on the path
sudo restorecon -Rv ~user/.ssh      # SELinux: fix file labels
```

| Symptom | Most likely cause | Fix |
|---|---|---|
| `Host key verification failed` | Host key unknown (with `BatchMode`/strict) or the name is not in `known_hosts` | Add the *verified* key for **that exact name / alias** |
| `REMOTE HOST IDENTIFICATION HAS CHANGED` | Reinstall, rotated key, cloned image, or attack | Verify out of band, then `ssh-keygen -R`, then add the new key |
| `Permission denied (publickey)` | Wrong key offered; key not in that **account's** `authorized_keys`; `from=` mismatch; **StrictModes** (home, `.ssh` or file group/world-writable); SELinux label; HBAC denial on FreeIPA hosts | `ssh -vvv` on the client, **`journalctl` on the server** (the client never says why), e.g. *bad ownership or modes for directory …* |
| `Too many authentication failures` | The agent offered many keys before the right one (`MaxAuthTries`) | `-i key -o IdentitiesOnly=yes` |
| `WARNING: UNPROTECTED PRIVATE KEY FILE!` | Private key readable by others | `chmod 600 ~/.ssh/id_*` (keep `.pub` at 644) |
| `no matching host key type found` / `no matching key exchange method` | The peer supports only removed algorithms (`ssh-rsa` with SHA-1, DSA, old DH groups) | Upgrade the peer. Enabling a legacy algorithm should be a temporary, single-host exception |
| `Connection refused` / timeout | sshd not running, wrong port, firewall, routing: before any key is checked | `systemctl status sshd`, `ss -tlnp`, firewall rules |

Security rules that prevent most of these problems:

- **Permissions:** `~/.ssh` `0700`; private keys `0600`; `authorized_keys` `0600` (or `0644`), owned by the user. The home directory and every parent must not be group- or world-writable (`StrictModes`). Inspect with `namei -l` before changing anything.
- **Never disable host-key verification** to make automation work (`StrictHostKeyChecking=no`, `ANSIBLE_HOST_KEY_CHECKING=False`). Bootstrap trust properly instead ([[ssh-key-mesh-for-ansible-and-hpc_en#4. Phase 0: bootstrap trust|VI.D.03 phase 0]]).
- **One key per identity and role**; rotate on schedule; remove immediately on compromise.
- **Algorithms:** OpenSSH 10 has removed DSA; `ssh-rsa` (SHA-1) signatures are disabled by default, but RSA *keys* still work with `rsa-sha2-256/512`.

## 8. SSH in a FreeIPA domain

On a host enrolled with `ipa-client-install` ([[freeipa-client-enrollment_en|VI.E.05 client enrolment]]), OpenSSH is wired to IdM:

- **Host keys** of enrolled hosts are stored in IdM, and SSSD hands them to SSH clients, so users do not have to accept them on first use.
- **User public keys** can be stored in IdM (`ipa user-mod alice --sshpubkey="$(cat ~/.ssh/id_ed25519.pub)"`) and are served to sshd by SSSD through `AuthorizedKeysCommand /usr/bin/sss_ssh_authorizedkeys`; no `authorized_keys` file needs editing.
- **Kerberos single sign-on:** a user with a ticket (`kinit`) logs in with `gssapi-with-mic` and types no password.
- **Access is still decided by HBAC rules** evaluated by SSSD during PAM account checks ([[freeipa-users-groups-and-policy_en|VI.E.06 access policy]]).

The complete login path (NSS, PAM, SSSD, Kerberos) is drawn step by step in [[linux-identity-sssd-nss-pam_en|VI.I.01 Linux Identity: SSSD, NSS and PAM]].

## 9. SSH certificates

Plain OpenSSH key authentication needs no CA: keys are trusted one by one. OpenSSH also has **its own certificate format**, which is not X.509 (simpler: no chains, few extensions).

| Feature | X.509 PKI | Plain SSH key trust | OpenSSH certificates |
|---|---|---|---|
| Typical use | TLS, S/MIME, code signing | SSH, small scale | SSH at scale |
| Identity | Subject/SAN in a CA-signed certificate | The key itself | **Principals** (user names / host names) in an SSH-CA-signed certificate |
| Trust anchor | Installed root CAs | Each host key / user key individually | One SSH CA public key: `@cert-authority` in `known_hosts`; `TrustedUserCAKeys` in `sshd_config` |
| Chain | Root → intermediate(s) → leaf | None | None: one CA level |
| Expiry | `notAfter` | None by default; `expiry-time=` option possible | Validity interval (`-V`), typically hours or days for users |
| Revocation | CRL / OCSP | Remove the line | **KRL** (`RevokedKeys` in `sshd_config`) |

```bash
# Two separate CAs (keep them offline / in an HSM in production)
ssh-keygen -t ed25519 -f host_ca -C host-ca
ssh-keygen -t ed25519 -f user_ca -C user-ca

# Host certificate for node01 (-h), valid 52 weeks, for every name clients use
ssh-keygen -s host_ca -I node01-host -h -n node01,node01.cluster.local,10.0.0.11 \
  -V +52w /etc/ssh/ssh_host_ed25519_key.pub         # -> ssh_host_ed25519_key-cert.pub
#   sshd_config:   HostCertificate /etc/ssh/ssh_host_ed25519_key-cert.pub
#   client known_hosts (replaces per-host lines):
#   @cert-authority *.cluster.local,node0* ssh-ed25519 AAAA…host-ca

# User certificate for principal "cluster", valid 1 day
ssh-keygen -s user_ca -I cluster-user-cert -n cluster -V +1d ~/.ssh/id_ed25519.pub
#   sshd_config:   TrustedUserCAKeys /etc/ssh/user_ca.pub

ssh-keygen -L -f ~/.ssh/id_ed25519-cert.pub     # inspect principals and validity
```

A client with only the `@cert-authority` line can log in to a server that presents a host certificate, using a user certificate; the server logs `Accepted certificate ID "cluster-user-cert" … signed by ED25519 CA`.

SSH certificates remove the need to distribute every host and user key. They do **not** remove account-level authorization (principals must map to accounts), the need to protect the CA keys (a stolen user CA can mint logins for every principal), or revocation planning.

## 10. Summary

```text
SSH host key     = server identity            → client's known_hosts / @cert-authority / IdM via SSSD
SSH user key     = user login identity        → server's authorized_keys (with options) / IdM via SSSD
Handshake        = ephemeral exchange + host key SIGNS the exchange hash → session keys
User auth        = user key SIGNS the session identifier (no replay); or password, OTP, Kerberos
Host-based auth  = the client MACHINE's host key authenticates users (HPC exception)
SSH certificate  = SSH-CA-signed key with principals + validity; replaces per-key distribution
```
