---
title: "VI-E-07 LDAP and Kerberos"
aliases:
  - IdM LDAP
  - IdM Kerberos
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_ldap_and_kerberos_en
---

[[freeipa-ldap-and-kerberos_zh|VI-E-07 中文版]] · [[security/freeipa/index|VI-E FreeIPA]] · [[identity-and-pki-overview_en|VI-A-01 Identity and PKI Overview]]

Inside every IdM server, two systems do most of the work: **LDAP** (389 Directory Server) is the address book of who exists and what the rules are, and **Kerberos** (MIT KDC) is the ticket office that proves who someone is.

This page explains how the directory is laid out and looked after, how applications log in to it and how Kerberos tickets and keytabs work. Then it follows real requests through both systems: an SSH login, single sign-on, the `ipa` command, an application in Kubernetes and a password change.

The things stored in the directory are managed as described in [[freeipa-users-groups-and-policy_en|VI-E-06 Users, Groups and Access Policy]]; the client side (SSSD, NSS, PAM) is in [[linux-identity-sssd-nss-pam_en|VI-I-01 Linux Identity: SSSD, NSS and PAM]]. The LDAP protocol itself, apart from FreeIPA, is covered in the [[ldap-overview_en|VI-G-01 LDAP notes]], and [[ldap-kerberos_en|VI-G-23 Kerberos and LDAP]] shows the same pairing in Active Directory.

## 1. Division of labour

| | LDAP (389 Directory Server) | Kerberos (MIT KDC) |
|---|---|---|
| Answers | *Who exists, with which details, groups and rules?* | *Is this really alice, this machine, this service?* |
| Data | Users, groups, machines, services, HBAC, sudo, password rules, ID ranges, CA data, **and** all Kerberos names and keys | None of its own: the KDC reads names and keys from LDAP through the `ipadb` driver |
| Ports | 389 (StartTLS or GSSAPI), 636 (LDAPS) | 88, 464 (password change) |
| Used by | SSSD, applications with system accounts, IdM itself, copying between servers | `kinit`, SSSD, sshd, browsers, the `ipa` command, LDAP itself (GSSAPI logins) |
| On the network | GSSAPI (Kerberos) logins, or simple logins inside TLS | The password never travels; tickets do |

Around them, the Dogtag CA issues the TLS certificates for LDAP, Apache and the KDC; Apache serves the web page and API; DNS tells everyone where the servers are. Every IdM server runs all of these, so any server can answer any request.

**Names in our setup:**

| Object | Kerberos name (principal) | LDAP entry |
|---|---|---|
| User alice | `alice@IDM.EXAMPLE.COM` | `uid=alice,cn=users,cn=accounts,dc=idm,dc=example,dc=com` |
| Group | – | `cn=k8s-admins,cn=groups,cn=accounts,dc=idm,dc=example,dc=com` |
| Machine k8s-w01 | `host/k8s-w01.idm.example.com@IDM.EXAMPLE.COM` | `fqdn=k8s-w01.idm.example.com,cn=computers,cn=accounts,dc=idm,dc=example,dc=com` |
| Web page and API on ipa01 | `HTTP/ipa01.idm.example.com@IDM.EXAMPLE.COM` | under `cn=services,cn=accounts,dc=idm,dc=example,dc=com` |
| Directory Server on ipa01 | `ldap/ipa01.idm.example.com@IDM.EXAMPLE.COM` | under `cn=services,cn=accounts,dc=idm,dc=example,dc=com` |
| The KDC itself | `krbtgt/IDM.EXAMPLE.COM@IDM.EXAMPLE.COM` | realm container `cn=IDM.EXAMPLE.COM,cn=kerberos,dc=idm,dc=example,dc=com` |
| Application login account | – (LDAP only) | `uid=jupyterhub,cn=sysaccounts,cn=etc,dc=idm,dc=example,dc=com` |
| Directory Manager | – (LDAP only) | `cn=Directory Manager` |

## 2. The directory layout

One 389-ds instance per server, `slapd-IDM-EXAMPLE-COM`, holds two top-level sections (suffixes) that are copied between servers:

| Suffix | Contents | Copied between |
|---|---|---|
| `dc=idm,dc=example,dc=com` (topology suffix `domain`) | Everything about accounts and rules | All servers |
| `o=ipaca` (topology suffix `ca`) | Dogtag: certificates, requests, CRLs, profiles | CA servers only |

`cn=config` (the server's own settings) is **not** copied: settings per server, such as anonymous access or log levels, must be applied on **every** server.

Main branches under `dc=idm,dc=example,dc=com`:

| DN | What lives there |
|---|---|
| `cn=users,cn=accounts` | Active users |
| `cn=groups,cn=accounts` | User groups (POSIX and non-POSIX) |
| `cn=computers,cn=accounts` | Machines |
| `cn=services,cn=accounts` | Kerberos service names |
| `cn=hostgroups,cn=accounts` | Host groups |
| `cn=roles`, `cn=privileges`, `cn=permissions` (under `cn=pbac`) | RBAC |
| `cn=hbac`, `cn=sudo` | HBAC and sudo rules |
| `cn=staged users` / `cn=deleted users` under `cn=accounts,cn=provisioning` | Stage and preserved users |
| `cn=sysaccounts,cn=etc` | LDAP system (login) accounts |
| `cn=ipaconfig,cn=etc` | Global IdM settings |
| `cn=certificates,cn=ipa,cn=etc` | CA certificates trusted by IdM |
| `cn=ca_renewal,cn=ipa,cn=etc` | Renewed shared system certificates |
| `cn=dns` | DNS zones (built-in DNS only) |
| `cn=kerberos` | Realm and Kerberos rules |
| `cn=compat` | Old-style flat view (only if the compat plug-in is switched on, section 8) |

> [!important] Change IdM data through `ipa`
> Use the `ipa` command, the web page, the API or Ansible. Writing straight into LDAP skips IdM's checks, its plug-ins and its handing out of ID numbers. The documented exceptions are creating stage users from outside, a few `cn=config` settings, and Red Hat's LDIF templates for managing users from outside with `ldapmodify`.

## 3. Searching the directory

```bash
# As a user with a Kerberos ticket (preferred: no password on the wire)
kinit alice
ldapsearch -Y GSSAPI -H ldaps://ipa01.idm.example.com \
  -b "cn=users,cn=accounts,dc=idm,dc=example,dc=com" "(uid=alice)" uid uidNumber memberOf

# Anonymous (works until anonymous access is restricted, section 7)
ldapsearch -x -H ldap://ipa01.idm.example.com -ZZ -b "dc=idm,dc=example,dc=com" -s base

# As Directory Manager (configuration, troubleshooting)
ldapsearch -x -D "cn=Directory Manager" -W -H ldaps://ipa01.idm.example.com -b cn=config -s base

# As root on the server, through the LDAPI socket (autobind maps root to Directory Manager)
sudo ldapsearch -Y EXTERNAL -H ldapi://%2Frun%2Fslapd-IDM-EXAMPLE-COM.socket -b cn=config -s base
```

Joined clients have `/etc/openldap/ldap.conf` with `URI`, `BASE` and `TLS_CACERT /etc/ipa/ca.crt`, so you can often leave out `-H` and `-b` there. Use `ldaps://…`, or `ldap://…` with `-ZZ` (StartTLS required); never send a simple-login password over unencrypted LDAP.

## 4. Who can read what

- Anonymous logins are allowed by default but only see a limited set of attributes.
- Everyone who has logged in (user, machine, system account) can read the standard user, group and machine attributes. That's enough for most applications that log users in and read their groups.
- Changes and sensitive attributes are controlled by RBAC permissions, which are LDAP access rules (ACIs) underneath ([[freeipa-users-groups-and-policy_en#8. Delegating administration (RBAC)|VI-E-06 RBAC]]).

## 5. Application bind accounts

Applications that can't use Kerberos (JupyterHub's LDAP login, Keycloak reading users from LDAP, Grafana, network appliances) log in with their own **system account**. It isn't a POSIX user and can't log in to machines. Never let an application log in as a person or as Directory Manager.

### 5.1 Create a system account

```bash
kinit admin
ipa -v sysaccount-add jupyterhub --random     # -v prints the bind DN; note the random password
ipa sysaccount-find
ipa sysaccount-disable jupyterhub             # stop it from binding (also: sysaccount-enable)
ipa sysaccount-mod --help                     # options, including changing the password
```

The login DN is `uid=jupyterhub,cn=sysaccounts,cn=etc,dc=idm,dc=example,dc=com`. Keep the password in a Kubernetes Secret or an outside password vault, use one account per application, and change the password regularly.

### 5.2 Extra rights through a role

Example: a password-sync service that may set user passwords without forcing a change at next login:

```bash
ipa sysaccount-add pwsync --random
ipa privilege-add 'pwsync password change privilege'
ipa privilege-add-permission 'pwsync password change privilege' --permission='System: Change User password'
ipa role-add 'pwsync role'
ipa role-add-privilege 'pwsync role' --privilege='pwsync password change privilege'
ipa role-add-member 'pwsync role' --sysaccounts=pwsync
ipa sysaccount-policy pwsync --privileged=true    # run against EACH server the application talks to
```

The "privileged" setting lives in the `ipa_pwd_extop` plug-in settings, which aren't copied: it only applies to the server where it was set (use `ipa --force-server=…` or run it on each server), and that server's Directory Server must be restarted. Password rules still apply.

### 5.3 Settings for the application

| Setting | Value |
|---|---|
| URI | `ldaps://ipa01.idm.example.com` (plus `ipa02` as a backup), or `ldap://…` with StartTLS required |
| CA file | `/etc/ipa/ca.crt` (in Kubernetes: the ConfigMap, [[kubernetes-trust-freeipa-ca_en\|VI-F-01 Kubernetes trust]]) |
| Login (bind) DN | `uid=jupyterhub,cn=sysaccounts,cn=etc,dc=idm,dc=example,dc=com` |
| User base | `cn=users,cn=accounts,dc=idm,dc=example,dc=com` |
| User filter | `(&(objectClass=posixAccount)(uid={username}))` |
| Group base | `cn=groups,cn=accounts,dc=idm,dc=example,dc=com` |
| Group check | `memberOf=cn=hpc-users,cn=groups,cn=accounts,dc=idm,dc=example,dc=com` |

If `EnforceLDAPOTP` is set, simple logins by users need a one-time code; system accounts are excused because they carry the `simpleSecurityObject` object class.

### 5.4 Test the TLS connections

Run these from wherever the application runs, with the checked CA file:

```bash
# LDAPS (636)
openssl s_client -connect ipa01.idm.example.com:636 -servername ipa01.idm.example.com \
  -verify_hostname ipa01.idm.example.com -CAfile ./freeipa-ca.crt -verify_return_error </dev/null
# StartTLS (389)
openssl s_client -starttls ldap -connect ipa01.idm.example.com:389 -servername ipa01.idm.example.com \
  -verify_hostname ipa01.idm.example.com -CAfile ./freeipa-ca.crt -verify_return_error </dev/null
# An anonymous root DSE query, without credentials (server policy may restrict it)
LDAPTLS_CACERT=./freeipa-ca.crt LDAPTLS_REQCERT=demand \
  ldapsearch -x -H ldaps://ipa01.idm.example.com:636 -b '' -s base '(objectClass=*)' namingContexts
```

| Argument | Purpose |
|---|---|
| `LDAPTLS_CACERT` / `LDAPTLS_REQCERT=demand` | One-command versions of `TLS_CACERT` / `TLS_REQCERT` in `ldap.conf`; `demand` stops when the certificate isn't trusted or the name doesn't match |
| `-x` | Simple login (anonymous here, because there's no `-D`) |
| `-b '' -s base` | Search the root DSE (empty base, scope base) |
| `-ZZ` (StartTLS version: `-H ldap://…:389 -ZZ`) | Start TLS and **fail** if that doesn't work (`-Z` alone would carry on unencrypted) |

The meaning of the `s_client` options is in [[tls-handshake-and-verification_en#5.1 openssl s_client|VI-B-01 TLS §5.1]].

## 6. The Directory Manager

`cn=Directory Manager` is the LDAP superuser, like a master key. It skips all access rules and is needed for adding a CA (`ipa-ca-install`), restores, installing the KRA, `ipa-server-certinstall`, `ipa-compat-manage` and similar jobs. Installing a replica doesn't need it: each replica copies the scrambled password (hash) from the server it joins. Never use it for daily work or in applications.

Its password is stored **on each server separately** in `dse.ldif`. To reset it (for example when it's lost), repeat on **every** server:

```bash
sudo pwdhash -D /etc/dirsrv/slapd-IDM-EXAMPLE-COM 'NEW-DM-PASSWORD'   # prints {PBKDF2_SHA256}…
sudo ipactl stop
sudo vi /etc/dirsrv/slapd-IDM-EXAMPLE-COM/dse.ldif      # set  nsslapd-rootpw: {PBKDF2_SHA256}…
sudo ipactl start
```

The password also locks `/root/cacert.p12` and `/root/ca-agent.p12`; update the settings sheet when it changes ([[freeipa-overview-and-planning_en#5.2 Management accounts and passwords|VI-E-01 parameter sheet]]).

## 7. Restricting anonymous access

`nsslapd-allow-anonymous-access` can be `on` (default), `rootdse` (anonymous clients only see the root DSE) or `off`. Red Hat recommends `rootdse`, not `off`, so clients can still find out what the server can do. Before changing it, make sure no client relies on anonymous reads (old clients, realmd discovery, anything reading the compat tree). The setting is in `cn=config`, so **apply it on every server**.

```bash
ldapmodify -x -D "cn=Directory Manager" -W -H ldaps://ipa01.idm.example.com <<'EOF'
dn: cn=config
changetype: modify
replace: nsslapd-allow-anonymous-access
nsslapd-allow-anonymous-access: rootdse
EOF
sudo systemctl restart dirsrv@IDM-EXAMPLE-COM
ldapsearch -x -D "cn=Directory Manager" -W -H ldaps://ipa01.idm.example.com -b cn=config -s base nsslapd-allow-anonymous-access
```

On Rocky 10, SSSD reads the root DSE anonymously by default. If you set `off`, set `ldap_read_rootdse = authenticated` (or `never`) in SSSD.

## 8. The compat tree

The compat plug-in (slapi-nis) publishes a flat, RFC 2307-style view under `cn=compat` for old LDAP clients (old Unix systems, some storage appliances). It's **switched off** on new FreeIPA 4.13 installs, and pretending to be a NIS server is no longer possible on Rocky 10.

```bash
sudo ipa-compat-manage status
sudo ipa-compat-manage enable        # asks for the Directory Manager password
sudo systemctl restart dirsrv@IDM-EXAMPLE-COM
```

It's a setting per server. For modern clients, point them at `cn=accounts` with SSSD instead.

## 9. Logs, auditing and the 389-ds tools

| File | Contents |
|---|---|
| `/var/log/dirsrv/slapd-IDM-EXAMPLE-COM/access` | Every connection, login, search and change, with result codes and timings (`etime`, `wtime`) |
| `/var/log/dirsrv/slapd-IDM-EXAMPLE-COM/errors` | Errors, copying messages, plug-in output |
| `/var/log/dirsrv/slapd-IDM-EXAMPLE-COM/audit` | Every change, when the audit log is switched on |

The audit log is the most complete record of changes, because changes can also come straight over LDAP, not only through the API. Switch it on on every server:

```bash
sudo dsconf slapd-IDM-EXAMPLE-COM config replace nsslapd-auditlog-logging-enabled=on
```

`dsconf` and `dsctl` work on IdM instances. As root, name the instance (LDAPI autobind logs you in automatically); from another machine, pass `-D "cn=Directory Manager" ldaps://host`. Start and stop IdM with `systemctl` or `ipactl`, never with `dsctl`.

```bash
sudo dsctl slapd-IDM-EXAMPLE-COM healthcheck                 # Rocky 10.3: also works while the instance is stopped
sudo dsconf slapd-IDM-EXAMPLE-COM replication monitor        # replication state of all agreements
sudo dsconf slapd-IDM-EXAMPLE-COM repl-agmt list --suffix="dc=idm,dc=example,dc=com"
sudo dsconf slapd-IDM-EXAMPLE-COM backend config get         # database settings
sudo dsconf slapd-IDM-EXAMPLE-COM monitor server             # connections, threads, operations
```

**LMDB:** 389-ds 3.x on Rocky 10 only creates LMDB instances. The important setting is `nsslapd-mdb-max-size` (in `cn=mdb,cn=config,cn=ldbm database,cn=plugins,cn=config`): big enough for all the data, but not wildly bigger, because the file is mapped into memory. Recent versions also offer `dsconf … repl-conflict delete-all`, `dsconf … config refresh-certs` (load a new TLS certificate without a restart) and thread-pool numbers in `cn=monitor`.

## 10. Kerberos essentials

Kerberos works like a festival wristband. In the **AS exchange** the user proves they know the key made from their password (pre-authentication) and gets a **TGT**, the wristband. In the **TGS exchange** the TGT is swapped for a **service ticket** for one particular service, like showing your wristband to get into one tent. The service unlocks that ticket with the long-lived key in its **keytab** and accepts it without contacting the KDC and without ever seeing the password. The password never crosses the network.

```mermaid
sequenceDiagram
    participant C as Client (alice)
    participant KA as KDC: authentication service
    participant KT as KDC: ticket-granting service
    participant S as Service (host/k8s-w01)
    C->>KA: AS-REQ for krbtgt, pre-authenticated with the password-derived key
    KA-->>C: AS-REP: TGT + session key, readable only with alice's key
    C->>KT: TGS-REQ: TGT + authenticator, asking for host/k8s-w01
    KT-->>C: TGS-REP: service ticket encrypted with k8s-w01's key
    C->>S: AP-REQ: service ticket + authenticator
    S->>S: decrypt with the keytab and verify (optional reply for mutual authentication)
```

### 10.1 Everyday ticket commands

```bash
kinit alice                 # get a TGT (after an admin reset, forces a password change)
klist                       # tickets in the cache (KCM: by default)
kdestroy -A                 # remove all tickets
kvno HTTP/web01.idm.example.com   # fetch a service ticket: tests the KDC and the principal
```

### 10.2 Service names and keytabs

A service needs its own name (a **principal**) in IdM and a keytab on its machine:

```bash
ipa service-add HTTP/web01.idm.example.com        # the host must exist in IdM
# On web01, as root (authenticates with the host keytab)
sudo ipa-getkeytab -s ipa01.idm.example.com -p HTTP/web01.idm.example.com -k /etc/httpd/conf/http.keytab
```

`ipa-getkeytab` **makes new keys by default**, which breaks every existing copy of that keytab (for example on other nodes behind a load balancer). Add `-r` to fetch the current keys instead, and allow the other machines to do so:

```bash
ipa service-allow-retrieve-keytab HTTP/web01.idm.example.com --hosts=web02.idm.example.com
sudo ipa-getkeytab -r -s ipa01.idm.example.com -p HTTP/web01.idm.example.com -k /etc/httpd/conf/http.keytab   # on web02
```

### 10.3 How long tickets last

By default a ticket lasts 1 day and can be renewed for 7 days. Clocks may differ by at most 5 minutes.

```bash
ipa krbtpolicy-show
ipa krbtpolicy-mod --maxlife=86400 --maxrenew=604800       # global
ipa krbtpolicy-mod alice --maxlife=36000                   # per user
```

### 10.4 Rules, logs and further reading

- More topics are in the RHEL 10 manual *Managing IdM users, groups, hosts, and access control rules*: extra names for a principal (`ipa user-add-principal`), PKINIT (`kinit` with a certificate or smart card; Rocky 10 only supports Diffie-Hellman PKINIT), PAC information, constrained and resource-based delegation, and the KDC proxy (Kerberos over HTTPS).
- Never change IdM principals with `kadmin.local`; use `ipa` commands, which keep the LDAP entries consistent.
- KDC logs: `/var/log/krb5kdc.log`, `/var/log/kadmind.log`.

## 11. How LDAP and Kerberos work together

### 11.1 SSH login with a password on a Kubernetes node

```mermaid
sequenceDiagram
    autonumber
    participant U as bob (terminal)
    participant S as sshd + PAM on k8s-w01
    participant D as SSSD on k8s-w01
    participant L as LDAP on ipa02
    participant K as KDC on ipa02
    Note over D,K: SSSD found ipa02 through the _ldap._tcp and _kerberos SRV records
    U->>S: ssh bob@k8s-w01, password
    S->>D: PAM: authenticate bob
    D->>L: look up bob (GSSAPI bind as host/k8s-w01, key from /etc/krb5.keytab)
    L-->>D: uidNumber, gidNumber, groups, home, shell
    D->>K: AS-REQ for bob, pre-authenticated with the password-derived key
    K-->>D: TGT for bob, stored in bob's credential cache
    D->>K: service ticket for host/k8s-w01 (proves the KDC is genuine)
    K-->>D: ticket, decrypted with the host keytab
    D->>L: HBAC and sudo rules for k8s-w01
    L-->>D: rules
    D->>D: HBAC check: bob + k8s-w01 + sshd allowed?
    D-->>S: PAM success, home directory created at first login
```

SSSD keeps a local copy of accounts, rules and (after a successful login) login details, so logins keep working for a while if no server answers. What happens inside the client (NSS, PAM modules, SSSD's parts and its local copy) is in [[linux-identity-sssd-nss-pam_en|VI-I-01 Linux Identity]].

### 11.2 Single sign-on from the workstation

1. `kinit alice-adm` (or the GDM login on a joined workstation) sends one AS-REQ to a KDC and stores a **TGT**.
2. `ssh alice-adm@ipa01.idm.example.com`: the client uses the TGT to ask for a ticket for `host/ipa01.idm.example.com` (TGS-REQ).
3. sshd unlocks that ticket with its keytab and accepts it (AP-REQ). No password is typed or sent, and HBAC still decides.
4. A browser with Negotiate switched on does the same for `HTTP/ipa01.idm.example.com` (SPNEGO): that's the web page's single sign-on.

### 11.3 The `ipa` CLI and the Web UI

1. HTTPS to Apache on `/ipa/json`, checked with the IdM root CA.
2. Login with a ticket for `HTTP/ipa01…` (command line and single sign-on). With the password form, the server gets that ticket for you and keeps it in an encrypted session.
3. IdM does the LDAP work **as you** (Kerberos constrained delegation, GSSAPI login), so the LDAP access rules, which RBAC is built from, decide what you may change.
4. The change is written on that server and copied to the others within seconds.

### 11.4 Applications in Kubernetes (JupyterHub, Keycloak)

LDAPS to port 636, with TLS checked against the CA from the ConfigMap. The application logs in as its system account (section 5) and searches for the user, then checks the user's password by logging in as the user's DN with the password they typed, and reads groups from `memberOf`. No Kerberos is involved, and the application never stores user passwords. Keycloak reading users from LDAP works the same way ([[sso-and-keycloak_en|VI-H-02 SSO and Keycloak]]).

### 11.5 Password changes

`kpasswd` (port 464), `ipa passwd` and the web page all end up in the `ipa_pwd_extop` Directory Server plug-in. It updates the scrambled LDAP password and the Kerberos keys together, and the change is copied to every server, so every KDC knows the new key. The password rules apply on both routes. Lockout counters are kept on each server and not copied, so with `N` servers an attacker can try roughly `N × maxfail` times.

### 11.6 Between servers

The two LDAP sections are copied over port 389, logged in with GSSAPI using the `ldap/` principals: `domain` (`dc=idm,dc=example,dc=com`) between all servers, and `ca` (`o=ipaca`) between CA servers. While a replica is being installed, Custodia sends the CA keys over HTTPS ([[freeipa-replicas-and-topology_en|VI-E-04 Replicas]]).

### 11.7 Why DNS and time matter

- Clients find LDAP and the KDCs through the SRV records and learn the realm from the `_kerberos` TXT record: a missing record means joining fails or there's no switching to another server ([[freeipa-dns-records_en|VI-E-02 DNS Records]]).
- Kerberos principals and TLS certificates are tied to full names, so name-to-address and address-to-name DNS must agree.
- Kerberos refuses clocks more than 5 minutes apart.
- `ipa-ca` must point to the CA servers, because issued certificates point to it for OCSP and CRL.
