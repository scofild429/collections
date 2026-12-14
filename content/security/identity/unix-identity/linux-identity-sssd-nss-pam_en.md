---
title: "VI.I.01 Linux Identity: SSSD, NSS and PAM"
aliases:
  - SSSD
  - NSS and PAM
  - Linux Identity
permalink: infra/web_and_cross_system_identity/linux_identity_sssd_nss_pam_en
---

[[linux-identity-sssd-nss-pam_zh|VI.I.01 中文版]] · [[security/identity/unix-identity/index|VI.I.00 Unix identity across systems]] · [[identity-and-pki-overview_en|VI.A.01 Identity and PKI Overview]]

Keycloak gives **web applications** a central identity; SSSD gives **Linux** one. This note explains the client side of a FreeIPA domain: how NSS answers "who is this user?", how PAM answers "may they log in?", and how SSSD connects both to FreeIPA and caches the answers. What happens on the wire between SSSD and the IdM servers (LDAP lookups, Kerberos exchanges) is in [[freeipa-ldap-and-kerberos_en#11.1 SSH login with a password on a Kubernetes node|VI.E.07 LDAP and Kerberos §11.1]]; the HBAC and sudo rules SSSD enforces are defined in [[freeipa-users-groups-and-policy_en|VI.E.06 Users, Groups and Policy]]. Connecting SSSD to a plain LDAP directory (OpenLDAP, 389 DS) or to Active Directory instead is in [[ldap-linux-integration_en#4. Configuring SSSD|VI.G.25 Linux and LDAP, section 4]].

![VI.I.02 Unified identity workflow (A3). Band B, the Linux path, is the subject of this note: steps B1–B15 follow one SSH password login through sshd, NSS, PAM, SSSD and FreeIPA](identity_workflow_a3.svg)

Example (it matches band B of the image): host `node01.example.org`, IdM server `ipa.example.org`, realm `EXAMPLE.ORG`, user `alice` with UID/GID 10001 and group `researchers` (GID 10020).

## 1. Why Linux needs SSSD

A stand-alone Linux system keeps its users in files:

| File | Contents |
|---|---|
| `/etc/passwd` | User names, UID, GID, GECOS, home directory, shell |
| `/etc/shadow` | Password hashes and password ageing |
| `/etc/group`, `/etc/gshadow` | Groups and their members |
| `/etc/sudoers` | sudo rules |

On a cluster with many hosts and users, keeping these files identical everywhere is impractical, and a UID that differs between two hosts breaks file ownership on shared storage. With FreeIPA, identities are managed **once**, centrally; SSSD on each host fetches them on demand and nothing is copied into `/etc/passwd`. A host joins the domain with `ipa-client-install`, which writes the keytab, `sssd.conf`, `krb5.conf` and selects the authselect profile ([[freeipa-client-enrollment_en#1. What enrolment does|VI.E.05 what enrolment does]]). Managing local users and groups on a single machine is in [[linux-hostname-and-users_en#2. Users, groups and root|VII.A.02 Hostname, Users and the Root Account, section 2]].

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
| Client libraries | `libnss_sss.so.2` (NSS) and `pam_sss.so` (PAM), loaded into applications; they talk to SSSD over UNIX sockets in `/var/lib/sss/pipes` |
| Responders | `nss`, `pam`, `sudo`, `ssh`, `autofs`, `pac`, `ifp` (D-Bus InfoPipe); `sssd-kcm` holds Kerberos credential caches |
| Backend (`sssd_be`) | One per domain, with providers: `id_provider`, `auth_provider`, `access_provider`, `chpass_provider`, `sudo_provider`, `autofs_provider`, `selinux_provider`, `hostid_provider` |
| Provider types | `ipa`, `ad`, `ldap`, `krb5`, `proxy`, `simple` (access only); SSSD 2.11 and later add `idp` (Keycloak or Entra ID over REST and the OAuth 2.0 device grant); Rocky 10.3 ships SSSD 2.13 |
| Caches | Persistent cache (LDB) in `/var/lib/sss/db`; fast memory-mapped cache in `/var/lib/sss/mc` |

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

`_srv_` means "find the servers through the DNS SRV records" ([[freeipa-dns-records_en|VI.E.02 DNS records]]). SSSD does not re-read the file on its own: restart `sssd` after a change.

## 3. What SSSD does, and what it does not

| Function | Description |
|---|---|
| Identity resolution | User names, UID/GID, groups, shells, home directories |
| Authentication | Through the configured backend; with `ipa`/`krb5` this is a Kerberos AS exchange |
| Kerberos tickets | Stores the user's TGT in a credential cache (KCM by default on Rocky 10) and can renew it |
| Access control | Whether a user may use this host and service: FreeIPA HBAC, AD GPOs, simple allow lists |
| SSH keys | User public keys (`sss_ssh_authorizedkeys`) and host keys (`sss_ssh_knownhostsproxy`, or `sss_ssh_knownhosts` in newer versions) |
| sudo | Central sudo rules (needs `sudoers: sss` in `nsswitch.conf`) |
| Automount, SELinux, certificates | autofs maps, SELinux user maps, smart-card and certificate login |
| Identity cache | Caches attributes and policies (`entry_cache_timeout`, default 5400 s) |
| Offline authentication | Previously seen users can log in while the servers are unreachable, if `cache_credentials = True`; `offline_credentials_expiration` limits for how many days |

SSSD is **not** the authoritative identity database, and it issues no OIDC tokens. Keep a local break-glass administrator that does not depend on SSSD.

## 4. NSS: who is the user?

NSS (Name Service Switch, part of glibc) resolves names to numbers: users, groups and UID/GID, and other databases such as hosts and netgroups. `/etc/nsswitch.conf` lists the sources for each database:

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
- On Rocky 10 the file is generated by `authselect`; do not edit it by hand (`authselect current` shows the profile).
- `shadow` never uses `sss`: SSSD does not hand out password hashes.
- The `sudoers` line is read by sudo itself, not by glibc.

```bash
id alice
getent passwd alice
```

```text
uid=10001(alice) gid=10001(alice) groups=10001(alice),10020(researchers)
alice:*:10001:10001:Alice Example:/home/alice:/bin/bash
```

- The `*` means no password hash is available locally; alice is not in `/etc/passwd` and is still known to the system.
- `getent passwd` without a name lists only local users, because SSSD does not enumerate the directory. Look users up by name.
- **A successful lookup says nothing about authentication or permission to log in.**

## 5. PAM: may the user log in?

PAM (Pluggable Authentication Modules) runs a stack of modules per service (`/etc/pam.d/sshd`, `login`, `sudo` …). There are four module types, each evaluated in order according to its control flag (`required`, `requisite`, `sufficient`, `optional`, `include`, or the bracket syntax):

| Type | Question |
|---|---|
| `auth` | Is the user who they claim to be? (check credentials, obtain Kerberos tickets) |
| `account` | Is this account allowed in now? (expiry, lock, **HBAC**) |
| `password` | How is the password changed? |
| `session` | What is set up and torn down around the login? (home directory, limits, logind session) |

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

- `pam_sss.so` hands authentication, the account check and password changes to SSSD, which talks to FreeIPA.
- `pam_oddjob_mkhomedir.so` (preferred over `pam_mkhomedir.so` with SELinux) creates a home directory at first login. Creating home directories is not SSSD's job; on clusters, home directories usually live on shared storage and are created when the user is provisioned ([[identity-across-kubernetes-hpc-cephfs_en#7. CephFS and shared home directories|VI.I.03 CephFS homes]]).
- sudo uses PAM to authenticate the caller and the SSSD sudo responder to read the rules.
- Ubuntu uses `/etc/pam.d/common-*`, managed by `pam-auth-update`, instead of authselect.

## 6. Who answers which question

| Component | Question |
|---|---|
| NSS | What are this user's UID, GID and groups? |
| PAM | Has the user authenticated? Is the account allowed? How is the session set up? |
| SSSD | How are the central identity and authentication services queried, cached and used? |
| FreeIPA | What is the authoritative source of identities, credentials and access policies? |
| Kerberos KDC (in FreeIPA) | Can this principal prove its identity, and which tickets may it get? |

## 7. An SSH password login through the local stack

`ssh alice@node01.example.org`, with a password. The steps B1–B15 are those of band B in the image; the exchanges with the IdM servers are drawn in detail in [[freeipa-ldap-and-kerberos_en#11.1 SSH login with a password on a Kubernetes node|VI.E.07 LDAP and Kerberos §11.1]].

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

- **Validating the TGT against the host keytab (B10)** proves the reply came from the real KDC and not a spoofed one.
- Because the password login produced a TGT, alice can now reach other Kerberised services (GSSAPI SSH to other nodes, Kerberised NFS, the `ipa` CLI) without typing her password again: Kerberos SSO inside the cluster.

### 7.1 Other ways in

| Method | What happens |
|---|---|
| SSH public key | sshd verifies the key itself; `sss_ssh_authorizedkeys` supplies alice's keys from IdM. The PAM `auth` stack is skipped, but `account` (HBAC) and `session` still run. **No TGT** is obtained: run `kinit` for Kerberised services |
| Kerberos / GSSAPI | A client with a TGT gets a `host/node01` ticket, which sshd checks with its keytab. `GSSAPIDelegateCredentials yes` forwards the TGT. PAM `account` still applies |
| Password + OTP | For users with a token, password and OTP are typed together; `pam_sss` passes them into an armoured (FAST) Kerberos exchange |
| Host authentication | The client should check the server's host key: IdM publishes host keys through SSSD (`sss_ssh_knownhostsproxy` / `sss_ssh_knownhosts`) and optionally SSHFP records, so no trust on first use ([[ssh-host-and-user-keys_en#8. SSH in a FreeIPA domain\|VI.D.01 SSH in a FreeIPA domain]]) |

### 7.2 When a login is refused

```bash
ipa hbactest --user alice --host node01.example.org --service sshd   # the HBAC decision, from IdM
sudo sssctl user-checks alice -s sshd                                # the local NSS/PAM path
```

Logs and more symptoms: [[freeipa-operations_en#8. Troubleshooting|VI.E.10 Operations: troubleshooting]].

## 8. Caching, and what it means

- Entries expire after `entry_cache_timeout` (5400 s by default) and are refreshed on the next request or in the background. To make a change take effect at once: `sudo sss_cache -E` (everything) or `sudo sss_cache -u alice`.
- With `cache_credentials = True`, users who logged in before can still log in while FreeIPA is unreachable. That helps availability, but disabling an account, removing a group membership or revoking access may not reach offline clients immediately.
- Independently of SSSD, a TGT already issued stays valid until it expires (1 day by default), and disabling an account ends neither running SSH sessions nor processes. The complete revocation picture: [[identity-across-kubernetes-hpc-cephfs_en#9. Deprovisioning and revocation latency|VI.I.03 deprovisioning]].

## 9. References

- [SSSD project](https://sssd.io/) and the [SSSD 2.11.0 release notes](https://sssd.io/release-notes/sssd-2.11.0.html) (`idp` provider); man pages `sssd.conf(5)`, `sssd-ipa(5)`, `sssctl(8)`, `sss_cache(8)`, `authselect(8)`, `nsswitch.conf(5)`, `pam.d(5)`.
- Red Hat, [RHEL 10 documentation](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10): *Configuring authentication and authorization in RHEL*.
- [FreeIPA documentation](https://www.freeipa.org/page/Documentation).
