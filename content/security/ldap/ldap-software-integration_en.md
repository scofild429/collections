---
title: "VI-G-25 Connecting Software"
permalink: ldap/ldap_software_integration_en
---

[[ldap-software-integration_zh|VI-G-25 中文版]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_en|VI-G-01 LDAP Overview]]

Most ready-made software can check logins against LDAP, and their settings pages all ask for the same handful of things. This page explains what those common settings mean in LDAP terms, lists how popular software connects, and gives working setups for PostgreSQL, Apache httpd and Grafana. The concepts behind the settings are explained in [[ldap-app-integration_en|VI-G-16 Integrating an Application]].

## 1. Settings every LDAP login page asks for

GitLab, Jenkins, Grafana, Harbor and others give the fields on their LDAP settings pages different names, but they mean the same things. The way you write "the user name goes here" differs too: `{0}`, `%s`, `%u` and `{username}` are all in use, so check each product's documentation.

| Setting (common names) | Meaning | OpenLDAP example | AD example |
|---|---|---|---|
| Server URL | Protocol, address and port | `ldaps://ldap.example.com:636` | `ldaps://dc01.corp.example.com:636` |
| Bind DN / Manager DN | The application's own account (service account) | `cn=svc-myapp,ou=Services,dc=example,dc=com` | `svc-myapp@corp.example.com` |
| Bind password | The service account's password | Kept in a password vault (secrets manager) | The same |
| User search base | Where to look for users | `ou=People,dc=example,dc=com` | `OU=Staff,DC=corp,DC=example,DC=com` |
| User search filter | How to find a person by their login name | `(uid={0})` | `(sAMAccountName={0})` |
| Username attribute | Which field holds the login name | `uid` | `sAMAccountName` or `userPrincipalName` |
| Unique ID attribute | The ID that never changes | `entryUUID` | `objectGUID` |
| Group search base | Where to look for groups | `ou=Groups,dc=example,dc=com` | `OU=Groups,DC=corp,DC=example,DC=com` |
| Group membership | How to check who's in a group | `(member={dn})` | Read `memberOf`, or `(member={dn})` |
| StartTLS / CA certificate | Encryption, and which certificate to trust | The company CA certificate | The company CA certificate |

## 2. Software at a glance

| Software | How it connects | Groups and authorization | Note |
|---|---|---|---|
| GitLab | Built in, set up in `gitlab.rb` | Syncing LDAP groups needs a paid edition | Also supports OIDC and SAML |
| Jenkins | LDAP plugin | Groups can be used in its permission grid (matrix authorization) | |
| Grafana | Built in, set up in `ldap.toml` (§5) | `group_mappings` turns groups into organization roles | Team sync needs the Enterprise edition |
| Harbor | Choose LDAP as the login mode | LDAP groups can be given project roles | Also supports OIDC |
| Nexus Repository, SonarQube | Built in | Map or sync outside groups | |
| Jira, Confluence | Choose LDAP as the user directory, or go through Crowd | Sync groups | |
| Nextcloud | The user_ldap app | LDAP groups | |
| HashiCorp Vault | LDAP login method | Groups map to policies | Its LDAP secrets engine can also change service account passwords on a schedule by itself |
| PostgreSQL | The `ldap` method in `pg_hba.conf` (§3) | Not involved; only checks passwords | A database role with the same name must still exist |
| MySQL, MongoDB | LDAP plugins in the paid (enterprise) editions | Groups can be turned into roles | Free (community) editions can go through PAM |
| Kubernetes | Not supported directly | OIDC login through Dex or Keycloak, then give groups permissions with RBAC ([[ldap-identity-providers_en#2. Common identity providers\|VI-G-22 Identity Providers §2]]) | |
| Apache httpd | `mod_authnz_ldap` (§4) | `Require ldap-group` | |
| Nginx | Not supported directly | Pass the check to a separate login service with `auth_request` | Or use oauth2-proxy with OIDC |
| Postfix, Dovecot | LDAP lookup tables; passdb and userdb | | Mail addresses, aliases, where to deliver |
| FreeRADIUS | The `rlm_ldap` module | Puts people into network segments (VLANs) by group ([[ldap-use-cases_en#4. Network access through RADIUS\|VI-G-20 Use Cases §4]]) | |
| OpenVPN, pfSense | A plugin or built-in LDAP login | Controls access by group | |

## 3. PostgreSQL

A `pg_hba.conf` line that uses search-then-bind (find the user first, then check their password):

```text
host  all  all  10.0.0.0/8  ldap ldapserver=ldap.example.com ldapscheme=ldaps ldapbasedn="ou=People,dc=example,dc=com" ldapsearchattribute=uid ldapbinddn="cn=svc-pg,ou=Services,dc=example,dc=com" ldapbindpasswd="********"
```

| Option | Meaning |
|---|---|
| `ldapserver`, `ldapscheme=ldaps` | The server, over TLS; `ldapscheme=ldaps` needs PostgreSQL 11 or later |
| `ldapbasedn`, `ldapsearchattribute` | Where to search, and which field holds the login name |
| `ldapbinddn`, `ldapbindpasswd` | The service account used for the search |

PostgreSQL only uses LDAP to check the password. What the user may do is still decided inside the database, by the role with the same name and its permissions.

## 4. Apache httpd

Allow only the developers group into `/internal`:

```apache
<Location /internal>
  AuthType Basic
  AuthName "Company account"
  AuthBasicProvider ldap
  AuthLDAPURL "ldaps://ldap.example.com/ou=People,dc=example,dc=com?uid?sub?(objectClass=inetOrgPerson)"
  AuthLDAPBindDN "cn=svc-web,ou=Services,dc=example,dc=com"
  AuthLDAPBindPassword "exec:/usr/local/bin/get-ldap-password"
  Require ldap-group cn=developers,ou=Groups,dc=example,dc=com
</Location>
```

`AuthLDAPURL` is itself an LDAP web-style address (URL), made of these parts:

| Part | Value here |
|---|---|
| Address | `ldaps://ldap.example.com` |
| Base DN | `ou=People,dc=example,dc=com` |
| Field used as the user name | `uid` |
| How deep to search (scope) | `sub` |
| Filter | `(objectClass=inetOrgPerson)` |

In the server-wide settings, `LDAPTrustedGlobalCert` must also point to the company's certificate authority (CA).

## 5. Grafana

`ldap.toml`, giving roles based on `memberOf`:

```toml
[[servers]]
host = "ldap.example.com"
port = 636
use_ssl = true
root_ca_cert = "/etc/grafana/corp-ca.pem"
bind_dn = "cn=svc-grafana,ou=Services,dc=example,dc=com"
bind_password = "$__env{LDAP_BIND_PASSWORD}"
search_filter = "(uid=%s)"
search_base_dns = ["ou=People,dc=example,dc=com"]

[servers.attributes]
username = "uid"
name = "cn"
email = "mail"
member_of = "memberOf"

[[servers.group_mappings]]
group_dn = "cn=app-admins,ou=Groups,dc=example,dc=com"
org_role = "Admin"

[[servers.group_mappings]]
group_dn = "*"
org_role = "Viewer"
```

If the directory has no `memberOf`, use `group_search_filter` and `group_search_base_dns` to search the groups instead ([[ldap-users-and-groups_en#3. Finding a user's groups|VI-G-15 Users and Groups §3]]).
