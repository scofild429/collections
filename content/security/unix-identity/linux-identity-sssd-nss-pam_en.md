---
title: "VI-I-01 SSSD, NSS and PAM"
aliases:
  - SSSD
  - NSS and PAM
  - Linux Identity
permalink: infra/web_and_cross_system_identity/linux_identity_sssd_nss_pam_en
---

[[linux-identity-sssd-nss-pam_zh|VI-I-01 中文版]] · [[security/unix-identity/index|VI-I Unix identity]] · [[identity-and-pki-overview_en|VI-A-01 Identity and PKI Overview]]

Keycloak gives **web applications** one central place for accounts; SSSD does the same for **Linux**.

This page explains what happens on each Linux machine in a FreeIPA domain: how **NSS** answers "who is this user?", how **PAM** answers "may they log in?", and how **SSSD** connects both to FreeIPA and keeps a local copy of the answers.

What travels over the network between SSSD and the IdM servers (LDAP lookups, Kerberos exchanges) is in [[freeipa-ldap-and-kerberos_en#11.1 SSH login with a password on a Kubernetes node|VI-E-07 LDAP and Kerberos §11.1]]; the HBAC and sudo rules SSSD applies are defined in [[freeipa-users-groups-and-policy_en|VI-E-06 Users, Groups and Policy]]. Connecting SSSD to a plain LDAP directory (OpenLDAP, 389 DS) or to Active Directory instead is in [[ldap-linux-integration_en#4. Configuring SSSD|VI-G-24 Linux and LDAP, section 4]].

![VI-I-02 Unified identity workflow (A3). Band B, the Linux path, is the subject of this note: steps B1–B15 follow one SSH password login through sshd, NSS, PAM, SSSD and FreeIPA](identity_workflow_a3.svg)

Example (it matches band B of the image): host `node01.example.org`, IdM server `ipa.example.org`, realm `EXAMPLE.ORG`, user `alice` with UID/GID 10001 and group `researchers` (GID 10020).

## 1. Why Linux needs SSSD

A stand-alone Linux system keeps its users in files:

| File | Contents |
|---|---|
| `/etc/passwd` | User names, UID, GID, GECOS, home directory, shell |
| `/etc/shadow` | Password hashes and password ageing |
| `/etc/group`, `/etc/gshadow` | Groups and their members |
| `/etc/sudoers` | sudo rules |

On a cluster with many machines and users, keeping these files the same everywhere isn't practical, and a UID that differs between two machines mixes up who owns which files on shared storage. With FreeIPA, accounts are managed **once**, in one place; SSSD on each machine fetches them when needed and nothing is copied into `/etc/passwd`. A machine joins the domain with `ipa-client-install`, which writes the keytab, `sssd.conf`, `krb5.conf` and picks the authselect profile ([[freeipa-client-enrollment_en#1. What enrolment does|VI-E-05 what enrolment does]]). Managing local users and groups on a single machine is in [[linux-hostname-and-users_en#2. Users, groups and root|VII-A-02 Hostname, Users and the Root Account, section 2]].

## 2. The pieces

```mermaid
flowchart TD
    A[Commands: id, getent, ls -l] --> N[NSS: libnss_sss]
    B[Login services: sshd, login, sudo] --> P[PAM: pam_sss]
    B --> N
    N --> NS[SSSD nss responder]
    P --> PS[SSSD pam responder]
    subgraph S[SSSD]
        NS --> C[(Cache)]
        PS --> C
        NS --> E[Domain backend: id / auth / access providers]
        PS --> E
    end
    E -->|LDAP: identities and policies| F[FreeIPA]
    E -->|Kerberos: authentication| F
```

| Part | Role |
|---|---|
| Client libraries | `libnss_sss.so.2` (NSS) and `pam_sss.so` (PAM), loaded into programs; they talk to SSSD through local sockets in `/var/lib/sss/pipes` |
| Responders | `nss`, `pam`, `sudo`, `ssh`, `autofs`, `pac`, `ifp` (D-Bus InfoPipe); `sssd-kcm` holds Kerberos ticket caches |
| Backend (`sssd_be`) | One per domain, with providers: `id_provider`, `auth_provider`, `access_provider`, `chpass_provider`, `sudo_provider`, `autofs_provider`, `selinux_provider`, `hostid_provider` |
| Provider types | `ipa`, `ad`, `ldap`, `krb5`, `proxy`, `simple` (access only); SSSD 2.11 and later add `idp` (Keycloak or Entra ID over REST and the OAuth 2.0 device grant); Rocky 10.3 comes with SSSD 2.13 |
| Caches | Lasting cache (LDB) in `/var/lib/sss/db`; fast in-memory cache in `/var/lib/sss/mc` |

What `ipa-client-install` writes, simplified (owned by root, mode `0600`):

```ini
[domain/example.org]
id_provider = ipa
auth_provider = ipa
access_provider = ipa
chpass_provider = ipa
ipa_domain = example.org
ipa_server = _srv_, ipa.example.org
ipa_hostname = node01.example.org
cache_credentials = True
krb5_store_password_if_offline = True
ldap_tls_cacert = /etc/ipa/ca.crt

[sssd]
domains = example.org
services = nss, pam, ssh, sudo
```

`_srv_` means "find the servers through the DNS SRV records" ([[freeipa-dns-records_en|VI-E-02 DNS records]]). SSSD doesn't re-read the file by itself: restart `sssd` after a change.

## 3. What SSSD does, and what it does not

| Function | Description |
|---|---|
| Looking up users | User names, UID/GID, groups, shells, home folders |
| Checking logins | Through the configured backend; with `ipa`/`krb5` this is a Kerberos AS exchange |
| Kerberos tickets | Keeps the user's TGT in a ticket cache (KCM by default on Rocky 10) and can renew it |
| Access control | Whether a user may use this machine and service: FreeIPA HBAC, AD GPOs, simple allow lists |
| SSH keys | User public keys (`sss_ssh_authorizedkeys`) and host keys (`sss_ssh_knownhostsproxy`, or `sss_ssh_knownhosts` in newer versions) |
| sudo | Central sudo rules (needs `sudoers: sss` in `nsswitch.conf`) |
| Automount, SELinux, certificates | autofs maps, SELinux user maps, smart-card and certificate login |
| Local copy | Keeps attributes and rules (`entry_cache_timeout`, default 5400 s) |
| Logging in while offline | Users seen before can log in while the servers can't be reached, if `cache_credentials = True`; `offline_credentials_expiration` limits for how many days |

SSSD is **not** the master list of accounts, and it issues no OIDC tokens. Keep a local emergency administrator that doesn't depend on SSSD.

## 4. NSS: who is the user?

NSS (Name Service Switch, part of glibc) is like a phone book lookup: it turns names into numbers for users, groups and UID/GID, and for other lists such as hosts and netgroups. `/etc/nsswitch.conf` says where to look for each list:

```ini
passwd:     files sss
group:      files sss
shadow:     files
netgroup:   files sss
automount:  files sss
services:   files sss
sudoers:    files sss
```

- `files` = the local files, `sss` = ask SSSD.
- On Rocky 10 the file is generated by `authselect`; don't edit it by hand (`authselect current` shows the profile).
- `shadow` never uses `sss`: SSSD doesn't hand out scrambled passwords (hashes).
- sudo reads the `sudoers` line itself, not glibc.

```bash
id alice
getent passwd alice
```

```text
uid=10001(alice) gid=10001(alice) groups=10001(alice),10020(researchers)
alice:*:10001:10001:Alice Example:/home/alice:/bin/bash
```

- The `*` means no scrambled password is kept locally; alice isn't in `/etc/passwd` and the system still knows her.
- `getent passwd` without a name only lists local users, because SSSD doesn't list everyone in the directory. Look users up by name.
- **Finding a user says nothing about whether their password is right or whether they may log in.**

## 5. PAM: may the user log in?

PAM (Pluggable Authentication Modules) runs a stack of checks for each service (`/etc/pam.d/sshd`, `login`, `sudo` …), like a series of checkpoints at a door. There are four kinds of check, each run in order according to its control flag (`required`, `requisite`, `sufficient`, `optional`, `include`, or the bracket syntax):

| Type | Question |
|---|---|
| `auth` | Is the user who they say they are? (check the password, get Kerberos tickets) |
| `account` | Is this account allowed in right now? (expiry, lock, **HBAC**) |
| `password` | How is the password changed? |
| `session` | What gets set up and cleaned up around the login? (home folder, limits, logind session) |

A simplified excerpt of what `authselect select sssd with-mkhomedir` produces:

```text
auth     sufficient   pam_unix.so try_first_pass nullok
auth     sufficient   pam_sss.so forward_pass
auth     required     pam_deny.so

account  required     pam_unix.so
account  [default=bad success=ok user_unknown=ignore] pam_sss.so
account  required     pam_permit.so

password sufficient   pam_sss.so use_authtok

session  optional     pam_oddjob_mkhomedir.so
session  required     pam_limits.so
session  optional     pam_systemd.so
session  required     pam_unix.so
session  optional     pam_sss.so
```

- `pam_sss.so` hands the password check, the account check and password changes to SSSD, which talks to FreeIPA.
- `pam_oddjob_mkhomedir.so` (better than `pam_mkhomedir.so` with SELinux) creates a home folder at first login. Creating home folders isn't SSSD's job; on clusters, home folders usually live on shared storage and are created when the user's account is set up ([[identity-across-kubernetes-hpc-cephfs_en#7. CephFS and shared home directories|VI-I-03 CephFS homes]]).
- sudo uses PAM to check the caller's password and the SSSD sudo responder to read the rules.
- Ubuntu uses `/etc/pam.d/common-*`, managed by `pam-auth-update`, instead of authselect.

## 6. Who answers which question

| Component | Question |
|---|---|
| NSS | What are this user's UID, GID and groups? |
| PAM | Has the user proved who they are? Is the account allowed? How is the session set up? |
| SSSD | How are the central account and login services asked, cached and used? |
| FreeIPA | Where's the master record of accounts, passwords and access rules? |
| Kerberos KDC (in FreeIPA) | Can this principal prove who it is, and which tickets may it get? |

## 7. An SSH password login through the local stack

`ssh alice@node01.example.org`, with a password. The steps B1–B15 are those of band B in the image; the exchanges with the IdM servers are drawn in detail in [[freeipa-ldap-and-kerberos_en#11.1 SSH login with a password on a Kubernetes node|VI-E-07 LDAP and Kerberos §11.1]].

```mermaid
sequenceDiagram
    participant U as SSH client
    participant D as sshd on node01
    participant N as NSS (libnss_sss)
    participant P as PAM (pam_sss)
    participant S as SSSD (responders, cache, ipa backend)
    participant F as FreeIPA (LDAP + KDC)
    U->>D: B1 key exchange, client checks the host key, "login as alice"
    D->>N: B2 getpwnam(alice)
    N->>S: nss responder
    S->>F: B3 on a cache miss: LDAP search (as host/node01, GSSAPI)
    F-->>S: uidNumber, gidNumber, groups, home, shell
    S-->>D: B4 alice:*:10001:10001:…:/home/alice:/bin/bash
    U->>D: B5 password, inside the encrypted channel
    D->>P: B6 pam_authenticate
    P->>S: pam responder
    S->>F: B7–B9 krb5_child: AS-REQ → TGT, then TGS-REQ for host/node01
    S->>S: B10 check the ticket with /etc/krb5.keytab, TGT into KCM, cache a credential hash
    S-->>P: B11 PAM_SUCCESS
    D->>P: B12 pam_acct_mgmt
    P->>S: HBAC (cached rules), lock, expiry
    S-->>P: B13 allowed
    D->>D: B14 PAM session (mkhomedir, limits, systemd), initgroups, setgid/setuid 10001
    D-->>U: B15 shell as alice, with a Kerberos TGT
```

The sshd settings `ipa-client-install` applies, in essence:

```text
UsePAM yes
KbdInteractiveAuthentication yes
GSSAPIAuthentication yes
AuthorizedKeysCommand /usr/bin/sss_ssh_authorizedkeys
AuthorizedKeysCommandUser nobody
```

- **Checking the TGT against the machine's keytab (B10)** proves the reply came from the real KDC and not a fake one.
- Because the password login produced a TGT, alice can now use other Kerberos services (GSSAPI SSH to other nodes, Kerberos NFS, the `ipa` command) without typing her password again: Kerberos single sign-on inside the cluster.

### 7.1 Other ways in

| Method | What happens |
|---|---|
| SSH public key | sshd checks the key itself; `sss_ssh_authorizedkeys` supplies alice's keys from IdM. The PAM `auth` stack is skipped, but `account` (HBAC) and `session` still run. **No TGT** is obtained: run `kinit` for Kerberos services |
| Kerberos / GSSAPI | A client with a TGT gets a `host/node01` ticket, which sshd checks with its keytab. `GSSAPIDelegateCredentials yes` passes the TGT along. PAM `account` still applies |
| Password + one-time code | For users with a token, password and code are typed together; `pam_sss` passes them into a protected (FAST) Kerberos exchange |
| Checking the server | The client should check the server's host key: IdM publishes host keys through SSSD (`sss_ssh_knownhostsproxy` / `sss_ssh_knownhosts`) and optionally SSHFP records, so there's no "trust it the first time" step ([[ssh-host-and-user-keys_en#8. SSH in a FreeIPA domain\|VI-D-01 SSH in a FreeIPA domain]]) |

### 7.2 When a login is refused

```bash
ipa hbactest --user alice --host node01.example.org --service sshd   # the HBAC decision, from IdM
sudo sssctl user-checks alice -s sshd                                # the local NSS/PAM path
```

Logs and more symptoms: [[freeipa-operations_en#8. Troubleshooting|VI-E-10 Operations: troubleshooting]].

## 8. Caching, and what it means

- Entries run out after `entry_cache_timeout` (5400 s by default) and are refreshed on the next request or in the background. To make a change work straight away: `sudo sss_cache -E` (everything) or `sudo sss_cache -u alice`.
- With `cache_credentials = True`, users who logged in before can still log in while FreeIPA can't be reached. That keeps things working, but switching off an account, removing someone from a group or taking away access may not reach offline machines straight away.
- Separately from SSSD, a TGT that's already been issued stays valid until it runs out (1 day by default), and switching off an account doesn't end SSH sessions or programs that are already running. The full picture of taking access away: [[identity-across-kubernetes-hpc-cephfs_en#9. Deprovisioning and revocation latency|VI-I-03 deprovisioning]].

## 9. References

- [SSSD project](https://sssd.io/) and the [SSSD 2.11.0 release notes](https://sssd.io/release-notes/sssd-2.11.0.html) (`idp` provider); man pages `sssd.conf(5)`, `sssd-ipa(5)`, `sssctl(8)`, `sss_cache(8)`, `authselect(8)`, `nsswitch.conf(5)`, `pam.d(5)`.
- Red Hat, [RHEL 10 documentation](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10): *Configuring authentication and authorization in RHEL*.
- [FreeIPA documentation](https://www.freeipa.org/page/Documentation).
