---
title: "VI.G.25 Linux and LDAP: SSSD, POSIX Accounts, sudo and SSH Keys"
permalink: ldap/ldap_linux_integration_en
---

[[ldap-linux-integration_zh|VI.G.25 中文版]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_en|VI.G.01 LDAP Overview]]

A Linux server can take its accounts, groups, sudo rules and SSH keys from the same directory that serves Windows. This note shows the attributes a user entry needs for Linux, how sudo rules are stored in the directory, what SSSD does, how to configure it, and how to check that it works. How Unix accounts moved from NIS to LDAP and SSSD is told in [[ldap-history_en#5. Unix and Linux accounts from NIS to SSSD|VI.G.03 History §5]].

## 1. POSIX attributes on the user entry

The same entry can serve Windows and Linux at once. Add the classes `posixAccount` (RFC 2307) and `ldapPublicKey` to the user entry, and Linux gets everything it needs for a login:

```text
dn: uid=zhangsan,ou=People,dc=example,dc=com
objectClass: inetOrgPerson
objectClass: posixAccount
objectClass: ldapPublicKey
uid: zhangsan
cn: zhangsan
sn: Zhang
uidNumber: 10086
gidNumber: 10000
homeDirectory: /home/zhangsan
loginShell: /bin/bash
sshPublicKey: ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIKq… zhangsan@laptop
```

| Attribute | Used for |
|---|---|
| `uidNumber`, `gidNumber` | The numeric user ID and primary group ID |
| `homeDirectory`, `loginShell` | The home directory and the shell |
| `sshPublicKey` | The SSH public key. sshd reads it through `AuthorizedKeysCommand` together with `sss_ssh_authorizedkeys` |

Groups for Linux are usually `posixGroup` entries with a `gidNumber` ([[ldap-users-and-groups_en#4. Five kinds of group|VI.G.16 Users and Groups §4]]).

## 2. sudo rules in the directory

sudo rules can live in the directory too. A `sudoRole` entry describes who may run which commands on which machines:

```text
dn: cn=ops-restart,ou=SUDOers,dc=example,dc=com
objectClass: top
objectClass: sudoRole
cn: ops-restart
sudoUser: %ops
sudoHost: ALL
sudoCommand: /usr/bin/systemctl restart *
```

| Attribute | Meaning here |
|---|---|
| `sudoUser: %ops` | Who: `%ops` means the Unix group ops |
| `sudoHost: ALL` | On which machines: all of them |
| `sudoCommand` | Which command: restarting any service with systemctl |

## 3. What SSSD does

Linux programs deal with accounts through two interfaces. NSS handles lookups, such as turning a user name into a UID. PAM handles verification, such as sshd checking a password. SSSD implements both interfaces, connects to LDAP, Kerberos or AD behind them, and caches the results locally, so users can still log in while the directory is unreachable.

```mermaid
flowchart LR
  P["Programs<br/>sshd, sudo, id, ls"] --> NSS["NSS: look up<br/>names, UIDs, groups"]
  P --> PAM["PAM: verify<br/>passwords, access"]
  NSS --> S["SSSD<br/>with a local cache"]
  PAM --> S
  S --> B["LDAP, Kerberos or AD"]
```

How NSS, PAM and SSSD answer each step of a login, how the cache and offline logins work, and what to check when a login is refused are explained for a FreeIPA domain in [[linux-identity-sssd-nss-pam_en|VI.I.01 Linux Identity: SSSD, NSS and PAM]].

## 4. Configuring SSSD

For AD, join the domain with `realm join`, and SSSD is configured with `id_provider = ad` automatically. For OpenLDAP or 389 DS, write the configuration by hand:

```ini
# /etc/sssd/sssd.conf, which must have permissions 600
[sssd]
services = nss, pam, ssh, sudo
domains = example.com

[domain/example.com]
id_provider = ldap
auth_provider = ldap
access_provider = ldap
ldap_uri = ldaps://ldap.example.com
ldap_search_base = dc=example,dc=com
ldap_schema = rfc2307bis
ldap_default_bind_dn = cn=svc-sssd,ou=Services,dc=example,dc=com
ldap_default_authtok = ********
ldap_tls_cacert = /etc/pki/tls/certs/corp-ca.pem
ldap_access_filter = (memberOf=cn=linux-users,ou=Groups,dc=example,dc=com)
cache_credentials = true
```

| Setting | What it decides |
|---|---|
| `ldap_schema` | How group members are stored: `rfc2307` keeps user names in `memberUid`, `rfc2307bis` keeps DNs in `member` |
| `ldap_access_filter` | Who may log in: here only members of the linux-users group |
| `cache_credentials` | Whether logins keep working from the cache while the directory is unreachable |

## 5. Checking that it works

```bash
getent passwd zhangsan     # finding the user means NSS works
id zhangsan                # shows the UID and the groups
sss_cache -E               # clears the SSSD cache so changes in the directory apply at once
```
