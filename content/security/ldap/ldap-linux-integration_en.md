---
title: "VI-G-24 Linux and LDAP"
permalink: ldap/ldap_linux_integration_en
---

[[ldap-linux-integration_zh|VI-G-24 中文版]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_en|VI-G-01 LDAP Overview]]

A Linux server can get its user accounts, groups, sudo rules and SSH keys from the same directory that Windows computers use, so people have one account everywhere. This page shows what a user entry needs for Linux, how sudo rules are stored in the directory, what **SSSD** does, how to set it up, and how to check that it works. How Unix accounts moved from NIS to LDAP and SSSD is told in [[ldap-history_en#5. Unix and Linux accounts from NIS to SSSD|VI-G-03 History §5]].

## 1. POSIX attributes on the user entry

The same entry can serve Windows and Linux at once. Add the classes `posixAccount` (RFC 2307) and `ldapPublicKey` to the user entry, and Linux gets everything it needs to let the person log in:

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
| `uidNumber`, `gidNumber` | The user's ID number and main group ID number |
| `homeDirectory`, `loginShell` | The home folder and the command-line program they get (shell) |
| `sshPublicKey` | The SSH public key. The SSH server reads it through `AuthorizedKeysCommand` together with `sss_ssh_authorizedkeys` |

Groups for Linux are usually `posixGroup` entries with a `gidNumber` ([[ldap-users-and-groups_en#4. Five kinds of group|VI-G-15 Users and Groups §4]]).

## 2. sudo rules in the directory

sudo rules (who may run commands as administrator) can live in the directory too. A `sudoRole` entry says who may run which commands on which machines:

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

Linux programs deal with accounts through two doors. **NSS** handles lookups, such as turning a user name into a user ID number. **PAM** handles checks, such as the SSH server checking a password. SSSD sits behind both doors, talks to LDAP, Kerberos or AD, and keeps a local copy of the answers, so people can still log in while the directory can't be reached.

```mermaid
flowchart LR
  P["Programs<br/>sshd, sudo, id, ls"] --> NSS["NSS: look up<br/>names, UIDs, groups"]
  P --> PAM["PAM: verify<br/>passwords, access"]
  NSS --> S["SSSD<br/>with a local cache"]
  PAM --> S
  S --> B["LDAP, Kerberos or AD"]
```

How NSS, PAM and SSSD answer each step of a login, how the local copy and offline logins work, and what to check when a login is refused are explained for a FreeIPA domain in [[linux-identity-sssd-nss-pam_en|VI-I-01 Linux Identity: SSSD, NSS and PAM]].

## 4. Configuring SSSD

For AD, join the domain with `realm join`, and SSSD gets set up with `id_provider = ad` by itself. For OpenLDAP or 389 DS, write the settings by hand:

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
| `ldap_schema` | How group members are stored: `rfc2307` keeps user names in `memberUid`, `rfc2307bis` keeps full entry names (DNs) in `member` |
| `ldap_access_filter` | Who may log in: here only members of the linux-users group |
| `cache_credentials` | Whether logins keep working from the local copy while the directory can't be reached |

With these settings, every connection SSSD makes goes through two separate checks:

| Check | Question it answers | Settings behind it |
|---|---|---|
| TLS | Is this really our LDAP server? | `ldap_uri` holds the name the certificate must show, and `ldap_tls_cacert` the CA it must come from |
| Bind | Which LDAP account is asking, and is its password right? | `ldap_default_bind_dn` and `ldap_default_authtok` for looking things up. To check a login, SSSD binds with the user's own DN and password |

You need both. A valid server certificate doesn't log anyone in, and a correct password doesn't prove that SSSD reached the real server. What the certificate check covers is in [[tls-handshake-and-verification_en#3. What the client checks on every connection|VI-B-01 TLS Handshake and Verification, section 3]], and the ways to bind are in [[ldap-security_en#2. Authentication and bind methods|VI-G-10 Security §2]].

## 5. Checking that it works

```bash
getent passwd zhangsan     # finding the user means NSS works
id zhangsan                # shows the UID and the groups
sss_cache -E               # clears the SSSD cache so changes in the directory apply at once
```
