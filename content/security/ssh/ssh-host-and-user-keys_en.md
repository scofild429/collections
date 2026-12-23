---
title: "VI-D-01 Host and User Keys"
aliases:
  - SSH
permalink: infra/ssh_freeipa_and_kubernetes/ssh_host_and_user_keys_en
---

[[ssh-host-and-user-keys_zh|VI-D-01 中文版]] · [[security/ssh/index|VI-D SSH]] · [[identity-and-pki-overview_en|VI-A-01 Identity and PKI Overview]]

SSH, the tool for logging in to another computer over the network, checks **two different things with two different key pairs**: that the server is the right one (its **host key**), and that you are who you say (your **user key**, a password or a Kerberos ticket). Think of it like meeting someone at a door: you check their badge, and they check yours.

This page explains how an SSH connection gets set up, how each side comes to be trusted, how `known_hosts` and `authorized_keys` differ, the other options used on computing clusters (HPC) such as host-based login, Kerberos and SSH certificates, how to fix problems, and how SSH compares with TLS.

Distributing keys across a cluster with Ansible is in [[ssh-key-mesh-for-ansible-and-hpc_en|VI-D-03 SSH Key Mesh for Ansible and HPC]]; the primitives are in [[cryptography-fundamentals_en|VI-A-02 Cryptography Fundamentals]]. Everyday setup on one machine (key login, host nicknames, the agent, locking down `sshd`) is in [[linux-ssh-client-and-server_en|VI-D-02 SSH Client and Server]].

![VI-A-05 Part C of the poster: an SSH login, steps S1 to S9](pki_keys_signatures_certificates.svg)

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

Part C of the poster above draws the same login with its own step numbers, S1 to S9: first the server signs and the client checks (S4, S5), then the user signs and the server checks (S7, S8).

## 2. Session establishment, step by step

1. **TCP** connection (port 22 by default).
2. **Swap versions** (`SSH-2.0-OpenSSH_10.2…`) and `SSH_MSG_KEXINIT`. Each side lists the methods it supports for key exchange, host keys, encryption and tamper checks (MAC); the first one both sides support wins. OpenSSH also announces `kex-strict-*`, the "strict KEX" fix for the Terrapin attack (CVE-2023-48795; OpenSSH ≥ 9.6).
3. **One-time (ephemeral) key exchange.** OpenSSH 10.2 prefers **`mlkem768x25519-sha256`** (a hybrid designed to resist future quantum computers), then `sntrup761x25519-sha512`, then `curve25519-sha256` (`ssh -G host | grep kexalgorithms` shows the order). The client sends its one-time share. The server replies with its share, **its host public key `K_S`** and a **signature over the exchange summary `H`**. `H` covers the version strings, both KEXINITs, `K_S`, both one-time shares and the shared secret. The first `H` becomes the **session ID**.
4. **Checking the server.** The client checks the signature with `K_S` and checks that `K_S` is trusted *for the name it connected to* (`known_hosts`, `ssh_known_hosts`, an `@cert-authority` line, SSHFP, or IdM through SSSD). If it doesn't match, the connection stops (section 3).
5. **`SSH_MSG_NEWKEYS`**: both sides work out the shared encryption keys from the shared secret and `H`. The default ciphers are ChaCha20-Poly1305 and AES-GCM. **Everything from here on is encrypted.**
6. **Checking the user** (`ssh-userauth`). With a public key, the client may first ask whether the key would be accepted, then signs `session identifier ‖ user ‖ service ‖ key` with the user's private key. The session ID is unique, so the signature can't be reused in another session. Other methods: `password`, `keyboard-interactive` (one-time codes), `gssapi-with-mic` (Kerberos), `hostbased` (section 6).
7. **Permissions and channels** (`ssh-connection`): the server checks the account (`authorized_keys` and its options, `AllowUsers`/`AllowGroups`, PAM account rules such as FreeIPA HBAC), then opens shell, command or SFTP channels. Keys are replaced every so often (rekeying).

The long-lived host and user keys **only sign**. The one-time exchange produces the keys for the session, so stealing a host or user key later doesn't unlock recorded sessions (forward secrecy).

## 3. Host keys: authenticating the server

Each server has one host key pair per algorithm, made at install time or on first boot (`ssh-keygen -A` creates RSA, ECDSA and Ed25519; OpenSSH 10 no longer supports DSA).

```text
/etc/ssh/ssh_host_ed25519_key       # private, root-only (some distributions use group ssh_keys)
/etc/ssh/ssh_host_ed25519_key.pub   # public
/etc/ssh/ssh_host_ecdsa_key{,.pub}
/etc/ssh/ssh_host_rsa_key{,.pub}
```

Where the client finds host keys it trusts: `~/.ssh/known_hosts`, the machine-wide `/etc/ssh/ssh_known_hosts`, `@cert-authority` lines (section 9), **SSHFP** records signed with DNSSEC (`VerifyHostKeyDNS yes`), and on FreeIPA clients the host keys stored in IdM (section 8).

If a server's key isn't in any of those places, which is normal the first time you connect, the client shows you the key's **fingerprint** (a short hash of the public host key) and asks something like this:

```text
The authenticity of host 'node01 (10.0.0.11)' can't be established.
ED25519 key fingerprint is SHA256:…
Are you sure you want to continue connecting (yes/no/[fingerprint])?
```

Check the fingerprint before you type `yes`. Read it on the server's console with the first command below, or get it from the administrator over another channel you trust. If you accept it without looking, an attacker who intercepts this first connection can show you their own key, and you'd save that one as trusted. Once the right key is saved, later connections don't ask again.

```bash
# On the server (or its console): the authoritative fingerprint
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub

# From the client: discover a key (NOT authentication) and print ITS fingerprint for comparison
ssh-keyscan -t ed25519 node01 | ssh-keygen -lf -

# Find / remove known_hosts entries (works with hashed entries; non-22 ports as '[node01]:2222')
ssh-keygen -F node01
ssh-keygen -R node01        # only after you have confirmed a legitimate host-key change
```

- `ssh-keyscan` shows what *whatever* answers at that address presents, and that could be an attacker. **Compare the fingerprint with a source you trust** (the server's console, the install output, your configuration records) before trusting it.
- `StrictHostKeyChecking`: `yes` refuses unknown keys; `ask` (the default) asks you; `accept-new` quietly accepts unknown keys (trust the first time you see it) but still **refuses keys that have changed**; `no` switches protection off and should never be used.
- **Cloned images:** machines copied from one disk image without making new host keys all share one host key, so any of them (or anyone with the image) can pretend to be the others. Make new keys on first boot: `rm /etc/ssh/ssh_host_*; ssh-keygen -A; systemctl restart sshd`.
- `REMOTE HOST IDENTIFICATION HAS CHANGED` means a reinstall, a replaced key, a cloned image or an attack. Find out which through a separate channel, then `ssh-keygen -R` and add the checked new key.
- `UpdateHostKeys` (on by default) lets a server you already trust announce *extra or replacement* host keys over the checked connection, which makes planned key changes painless.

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

`~/.ssh/authorized_keys` on the server lists the public keys allowed to log in **as that account**, like a guest list on the door. You can move it, or replace it with `AuthorizedKeysCommand` (FreeIPA does this, section 8) or with certificates (section 9). The private key never leaves your machine.

The server never reads that list out to you, and it doesn't test you on every key in it. Your client offers a key, the server looks for it in the list, and your client proves with a signature that it holds the matching private key (section 2, step 6). If you have several keys, the client may try them one after another. One listed key with a valid signature is enough, unless the server is set up to ask for more.

**`authorized_keys` options** limit what a key may do. They're a must for keys used by scripts:

```text
from="10.0.0.0/24",no-agent-forwarding,no-X11-forwarding ssh-ed25519 AAAA… cluster@node02
restrict,command="/usr/local/bin/backup-only" ssh-ed25519 AAAA… backup@nas
expiry-time="20270331" ssh-ed25519 AAAA… contractor@laptop
```

`restrict` switches off all forwarding and terminal (PTY) allocation, `from=` limits where the connection may come from, `command=` forces one command, and `expiry-time=` gives a plain key an end date.

**Passphrases and scripts:**

- Keys that people use, and administrator keys (including the Ansible controller key), should have a passphrase and be used through `ssh-agent`, or live on a FIDO security key.
- Cluster keys between nodes (MPI, job launchers) usually have to work with nobody at the keyboard, so they often have no passphrase. Make up for it with tight permissions, `from=` limits, a separate account with few rights, and regular replacement.
- **Agent forwarding (`-A`)** lets anyone with root on the remote machine use your agent while you're connected. Use `ProxyJump` (`ssh -J bastion node01`) instead, which needs no forwarding.

## 5. `known_hosts` versus `authorized_keys`

| Aspect | `known_hosts` | `authorized_keys` |
|---|---|---|
| Read by | SSH **client** (for host-based login also the server) | SSH **server** |
| Holds | Trusted **host** public keys, listed by host name / IP | **User** public keys allowed into one account, plus options |
| Question it answers | "Am I talking to the right server?" | "May this key log in as this user, and with what limits?" |
| Private counterpart | That server's host private key | That user's private key |
| Where it lives | `~/.ssh/known_hosts`, `/etc/ssh/ssh_known_hosts` | `~<user>/.ssh/authorized_keys` (can be changed) |
| If wrong | `Host key verification failed` or the "CHANGED" warning | `Permission denied (publickey)` |

A host key isn't a login key and a user key isn't a server's ID: putting a host key in `authorized_keys` doesn't make anyone trust the host, and putting a user key in `known_hosts` doesn't let anyone log in. **The exception is host-based login**, below.

## 6. Alternatives common in HPC

| Method | How it works | When to use |
|---|---|---|
| **Host-based login** | The client *machine* signs with **its host key**; details below | SSH without passwords inside a cluster for **all** users, with no keys per user |
| **Kerberos / GSSAPI** | Users log in with Kerberos tickets (`gssapi-with-mic`) | Places with a Kerberos realm, such as a FreeIPA domain (section 8) |
| **SSH certificates** | Section 9 | Many machines, and logins that only last a short time |
| **Keys per user** | [[ssh-key-mesh-for-ansible-and-hpc_en\|VI-D-03 SSH key mesh]] | Few nodes, or when each node must have its own identity |

**How host-based login works.** The client machine signs through the helper `ssh-keysign`, which runs with extra rights. The server accepts users from machines listed in `/etc/ssh/shosts.equiv` whose host keys are in its `/etc/ssh/ssh_known_hosts`. You need `HostbasedAuthentication yes` on both sides and `EnableSSHKeysign yes` on the client. Trust is per machine: one hacked node can act as any user on it.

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
| `Host key verification failed` | Unknown host key (with `BatchMode`/strict) or the name isn't in `known_hosts` | Add the *checked* key for **that exact name / nickname** |
| `REMOTE HOST IDENTIFICATION HAS CHANGED` | Reinstall, replaced key, cloned image, or attack | Check through a separate channel, then `ssh-keygen -R`, then add the new key |
| `Permission denied (publickey)` | Wrong key offered; key not in that **account's** `authorized_keys`; `from=` doesn't match; **StrictModes** (home, `.ssh` or the file can be written by the group or everyone); SELinux label; HBAC said no on FreeIPA machines | `ssh -vvv` on the client, **`journalctl` on the server** (the client never says why), for example *bad ownership or modes for directory …* |
| `Too many authentication failures` | The agent tried lots of keys before the right one (`MaxAuthTries`) | `-i key -o IdentitiesOnly=yes` |
| `WARNING: UNPROTECTED PRIVATE KEY FILE!` | Others can read the private key | `chmod 600 ~/.ssh/id_*` (keep `.pub` at 644) |
| `no matching host key type found` / `no matching key exchange method` | The other side only supports methods that have been removed (`ssh-rsa` with SHA-1, DSA, old DH groups) | Upgrade the other side. Turning an old method back on should be a temporary exception for one machine |
| `Connection refused` / timeout | sshd isn't running, wrong port, firewall, routing: before any key is even checked | `systemctl status sshd`, `ss -tlnp`, firewall rules |

Safety rules that prevent most of these problems:

- **Permissions:** `~/.ssh` `0700`; private keys `0600`; `authorized_keys` `0600` (or `0644`), owned by the user. The home folder and every folder above it must not be writable by the group or everyone (`StrictModes`). Look with `namei -l` before changing anything.
- **Never switch off host-key checking** to make scripts work (`StrictHostKeyChecking=no`, `ANSIBLE_HOST_KEY_CHECKING=False`). Set up the first trust properly instead ([[ssh-key-mesh-for-ansible-and-hpc_en#4. Phase 0: bootstrap trust|VI-D-03 phase 0]]).
- **One key per person or job**; replace keys on a schedule; remove one straight away if it leaks.
- **Algorithms:** OpenSSH 10 has removed DSA; `ssh-rsa` (SHA-1) signatures are off by default, but RSA *keys* still work with `rsa-sha2-256/512`.

## 8. SSH in a FreeIPA domain

On a machine that joined the domain with `ipa-client-install` ([[freeipa-client-enrollment_en|VI-E-05 client enrolment]]), OpenSSH is hooked up to IdM:

- **Host keys** of joined machines are stored in IdM, and SSSD hands them to SSH clients, so users don't have to accept them the first time.
- **User public keys** can be stored in IdM (`ipa user-mod alice --sshpubkey="$(cat ~/.ssh/id_ed25519.pub)"`) and SSSD gives them to sshd through `AuthorizedKeysCommand /usr/bin/sss_ssh_authorizedkeys`; nobody has to edit an `authorized_keys` file.
- **Kerberos single sign-on:** a user with a ticket (`kinit`) logs in with `gssapi-with-mic` and types no password.
- **Who gets in is still decided by HBAC rules**, which SSSD checks during PAM's account step ([[freeipa-users-groups-and-policy_en|VI-E-06 access policy]]).

The complete login path (NSS, PAM, SSSD, Kerberos) is drawn step by step in [[linux-identity-sssd-nss-pam_en|VI-I-01 Linux Identity: SSSD, NSS and PAM]].

## 9. SSH certificates

Plain OpenSSH key login needs no CA: keys are trusted one at a time. OpenSSH also has **its own certificate format**, which isn't X.509 (it's simpler: no chains, few extras). Instead of adding every key to every guest list, you trust one signer, much like a hotel desk trusting any key card it issued. Panel ⑥ of [VI-A-03 Cryptography, S/MIME and SSH keys](cryptography_ssh_workflow_a3.svg) draws this, next to a short version of the troubleshooting table in section 7.

| Feature | X.509 PKI | Plain SSH key trust | OpenSSH certificates |
|---|---|---|---|
| Typical use | TLS, S/MIME, code signing | SSH, small scale | SSH at scale |
| Identity | Subject/SAN in a certificate signed by a CA | The key itself | **Principals** (user names / host names) in a certificate signed by an SSH CA |
| What you trust | Installed root CAs | Each host key / user key on its own | One SSH CA public key: `@cert-authority` in `known_hosts`; `TrustedUserCAKeys` in `sshd_config` |
| Chain | Root → intermediate(s) → leaf | None | None: one CA level |
| Expiry | `notAfter` | None by default; the `expiry-time=` option is possible | A valid-from/valid-until window (`-V`), usually hours or days for users |
| Cancelling | CRL / OCSP | Remove the line | **KRL** (`RevokedKeys` in `sshd_config`) |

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

A client with only the `@cert-authority` line can log in to a server that shows a host certificate, using a user certificate; the server logs `Accepted certificate ID "cluster-user-cert" … signed by ED25519 CA`.

SSH certificates save you from handing out every host and user key. They do **not** remove the need for account permissions (principals must match accounts), for guarding the CA keys (a stolen user CA can create logins for every principal), or for a plan to cancel certificates.

## 10. SSH and TLS side by side

SSH and [[tls-handshake-and-verification_en|VI-B-01 TLS]] protect a connection with the same three building blocks. A one-time key exchange gives both sides a shared secret, a signature proves that the server holds its private key, and fast shared-key encryption protects the data from then on. They differ in how the client decides which server key to trust, and in who logs the user in.

| Question | SSH | TLS with a server certificate |
|---|---|---|
| Which server key does the client trust? | The one saved in `known_hosts`, ideally after you checked its fingerprint (section 3) | The one in the server's certificate, if the certificate names this server and leads back to a CA the client trusts |
| How does the server prove it holds the private key? | It signs the exchange hash `H` with its private host key | It signs the handshake record with the certificate's private key (`CertificateVerify`) |
| Where do the session keys come from? | A one-time key exchange, such as `mlkem768x25519-sha256` | A one-time key exchange, such as `X25519MLKEM768` |
| What protects the data after that? | Shared-key encryption with tamper checks, such as ChaCha20-Poly1305 or AES-GCM | The same |
| How does the user log in? | Inside SSH, with a key listed in `authorized_keys`, a password or Kerberos | Usually in the application, with a password, a token or an LDAP bind. With mutual TLS, the client shows a certificate too |

SSH certificates (section 9) bring SSH closer to TLS: the client trusts one signer instead of each host key.

## 11. Summary

```text
SSH host key     = server identity            → client's known_hosts / @cert-authority / IdM via SSSD
SSH user key     = user login identity        → server's authorized_keys (with options) / IdM via SSSD
Handshake        = ephemeral exchange + host key SIGNS the exchange hash → session keys
User auth        = user key SIGNS the session identifier (no replay); or password, OTP, Kerberos
Host-based auth  = the client MACHINE's host key authenticates users (HPC exception)
SSH certificate  = SSH-CA-signed key with principals + validity; replaces per-key distribution
```
