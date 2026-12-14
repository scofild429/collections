---
title: "VI.E.07 FreeIPA LDAP and Kerberos: Directory, Tickets and How They Work Together"
aliases:
  - IdM LDAP
  - IdM Kerberos
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_ldap_and_kerberos_en
---

[[freeipa-ldap-and-kerberos_zh|VI.E.07 中文版]] · [[security/access/freeipa/index|VI.E.00 FreeIPA]] · [[identity-and-pki-overview_en|VI.A.01 Identity and PKI Overview]]

Inside every IdM server, two protocols do most of the work: **LDAP** (389 Directory Server) stores who exists and what the policies are, and **Kerberos** (MIT KDC) proves who someone is. This note explains how the directory is organised and administered, how applications bind to it, how Kerberos tickets and keytabs work, and then follows real requests (an SSH login, single sign-on, the `ipa` CLI, an application in Kubernetes, a password change) through both. The objects stored in the directory are managed as described in [[freeipa-users-groups-and-policy_en|VI.E.06 Users, Groups and Access Policy]]; the client side (SSSD, NSS, PAM) is in [[linux-identity-sssd-nss-pam_en|VI.I.01 Linux Identity: SSSD, NSS and PAM]]. The LDAP protocol itself, independent of FreeIPA, is covered in the [[ldap-overview_en|VI.G.01 LDAP notes]], and [[ldap-kerberos_en|VI.G.24 Kerberos and LDAP]] shows the same partnership in Active Directory.

## 1. Division of labour

| | LDAP (389 Directory Server) | Kerberos (MIT KDC) |
|---|---|---|
| Answers | *Who exists, with which attributes, groups and policies?* | *Is this really alice, this host, this service?* |
| Data | Users, groups, hosts, services, HBAC, sudo, password policy, ID ranges, CA data, **and** all Kerberos principals and keys | None of its own: the KDC reads principals and keys from LDAP through the `ipadb` driver |
| Ports | 389 (StartTLS or GSSAPI), 636 (LDAPS) | 88, 464 (password change) |
| Used by | SSSD, applications with system accounts, the IdM framework, replication | `kinit`, SSSD, sshd, browsers, the `ipa` CLI, LDAP itself (GSSAPI binds) |
| On the wire | GSSAPI (Kerberos) binds, or simple binds inside TLS | The password never travels; tickets do |

Around them, the Dogtag CA issues the TLS certificates of LDAP, Apache and the KDC; Apache serves the Web UI and API; DNS tells everyone where the servers are. Every IdM server runs all of these, so any server can answer any request.

**Names in our deployment:**

| Object | Kerberos principal | LDAP entry |
|---|---|---|
| User alice | `alice@IDM.EXAMPLE.COM` | `uid=alice,cn=users,cn=accounts,dc=idm,dc=example,dc=com` |
| Group | – | `cn=k8s-admins,cn=groups,cn=accounts,dc=idm,dc=example,dc=com` |
| Host k8s-w01 | `host/k8s-w01.idm.example.com@IDM.EXAMPLE.COM` | `fqdn=k8s-w01.idm.example.com,cn=computers,cn=accounts,dc=idm,dc=example,dc=com` |
| Web UI and API on ipa01 | `HTTP/ipa01.idm.example.com@IDM.EXAMPLE.COM` | under `cn=services,cn=accounts,dc=idm,dc=example,dc=com` |
| Directory Server on ipa01 | `ldap/ipa01.idm.example.com@IDM.EXAMPLE.COM` | under `cn=services,cn=accounts,dc=idm,dc=example,dc=com` |
| The KDC itself | `krbtgt/IDM.EXAMPLE.COM@IDM.EXAMPLE.COM` | realm container `cn=IDM.EXAMPLE.COM,cn=kerberos,dc=idm,dc=example,dc=com` |
| Application bind account | – (LDAP only) | `uid=jupyterhub,cn=sysaccounts,cn=etc,dc=idm,dc=example,dc=com` |
| Directory Manager | – (LDAP only) | `cn=Directory Manager` |

## 2. The directory layout

One 389-ds instance per server, `slapd-IDM-EXAMPLE-COM`, holds two replicated suffixes:

| Suffix | Contents | Replicated between |
|---|---|---|
| `dc=idm,dc=example,dc=com` (topology suffix `domain`) | Everything about identities and policy | All servers |
| `o=ipaca` (topology suffix `ca`) | Dogtag: certificates, requests, CRLs, profiles | CA servers only |

`cn=config` (server configuration) is **not** replicated: per-server settings such as anonymous access or log levels must be applied on **every** server.

Main subtrees under `dc=idm,dc=example,dc=com`:

| DN | What lives there |
|---|---|
| `cn=users,cn=accounts` | Active users |
| `cn=groups,cn=accounts` | User groups (POSIX and non-POSIX) |
| `cn=computers,cn=accounts` | Hosts |
| `cn=services,cn=accounts` | Kerberos service principals |
| `cn=hostgroups,cn=accounts` | Host groups |
| `cn=roles`, `cn=privileges`, `cn=permissions` (under `cn=pbac`) | RBAC |
| `cn=hbac`, `cn=sudo` | HBAC and sudo rules |
| `cn=staged users` / `cn=deleted users` under `cn=accounts,cn=provisioning` | Stage and preserved users |
| `cn=sysaccounts,cn=etc` | LDAP system (bind) accounts |
| `cn=ipaconfig,cn=etc` | Global IdM configuration |
| `cn=certificates,cn=ipa,cn=etc` | CA certificates trusted by IdM |
| `cn=ca_renewal,cn=ipa,cn=etc` | Renewed shared system certificates |
| `cn=dns` | DNS zones (integrated DNS only) |
| `cn=kerberos` | Realm and Kerberos policy |
| `cn=compat` | Legacy flat view (only if the compat plug-in is enabled, section 8) |

> [!important] Change IdM data through `ipa`
> Use the CLI, Web UI, API or Ansible. Raw LDAP writes bypass validation, plug-in logic and ID allocation. The documented exceptions are stage-user provisioning, a few `cn=config` settings, and Red Hat's LDIF templates for managing users externally with `ldapmodify`.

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

Enrolled clients have `/etc/openldap/ldap.conf` with `URI`, `BASE` and `TLS_CACERT /etc/ipa/ca.crt`, so `-H` and `-b` can often be left out there. Use `ldaps://…`, or `ldap://…` with `-ZZ` (mandatory StartTLS); never send a simple-bind password over plain LDAP.

## 4. Who can read what

- Anonymous binds are allowed by default but see only a limited set of attributes.
- Every authenticated identity (user, host, system account) can read standard user, group and host attributes. That is enough for most applications that authenticate users and read group membership.
- Writes and sensitive attributes are controlled by RBAC permissions, which are LDAP ACIs underneath ([[freeipa-users-groups-and-policy_en#8. Delegating administration (RBAC)|VI.E.06 RBAC]]).

## 5. Application bind accounts

Applications that cannot use Kerberos (JupyterHub's LDAP authenticator, Keycloak LDAP federation, Grafana, appliances) bind with a dedicated **system account**. It is not a POSIX user and cannot log in to hosts. Never let an application bind as a person or as Directory Manager.

```bash
kinit admin
ipa -v sysaccount-add jupyterhub --random     # -v prints the bind DN; note the random password
ipa sysaccount-find
ipa sysaccount-disable jupyterhub             # stop it from binding (also: sysaccount-enable)
ipa sysaccount-mod --help                     # options, including changing the password
```

The bind DN is `uid=jupyterhub,cn=sysaccounts,cn=etc,dc=idm,dc=example,dc=com`. Store the password in a Kubernetes Secret or an external secret store, one account per application, and rotate it.

**Extra rights through a role.** Example: a password-synchronisation service that may set user passwords without forcing a change at next login:

```bash
ipa sysaccount-add pwsync --random
ipa privilege-add 'pwsync password change privilege'
ipa privilege-add-permission 'pwsync password change privilege' --permission='System: Change User password'
ipa role-add 'pwsync role'
ipa role-add-privilege 'pwsync role' --privilege='pwsync password change privilege'
ipa role-add-member 'pwsync role' --sysaccounts=pwsync
ipa sysaccount-policy pwsync --privileged=true    # run against EACH server the application talks to
```

The "privileged" setting lives in the non-replicated `ipa_pwd_extop` plug-in configuration: it applies only to the server where it was set (use `ipa --force-server=…` or run it on each server), and that server's Directory Server must be restarted. Password policy checks still apply.

**Application settings:**

| Setting | Value |
|---|---|
| URI | `ldaps://ipa01.idm.example.com` (plus `ipa02` as fallback), or `ldap://…` with mandatory StartTLS |
| CA file | `/etc/ipa/ca.crt` (in Kubernetes: the ConfigMap, [[kubernetes-trust-freeipa-ca_en\|VI.F.01 Kubernetes trust]]) |
| Bind DN | `uid=jupyterhub,cn=sysaccounts,cn=etc,dc=idm,dc=example,dc=com` |
| User base | `cn=users,cn=accounts,dc=idm,dc=example,dc=com` |
| User filter | `(&(objectClass=posixAccount)(uid={username}))` |
| Group base | `cn=groups,cn=accounts,dc=idm,dc=example,dc=com` |
| Group check | `memberOf=cn=hpc-users,cn=groups,cn=accounts,dc=idm,dc=example,dc=com` |

If `EnforceLDAPOTP` is set, simple binds by users require OTP; system accounts are exempt because they carry the `simpleSecurityObject` object class.

**Test the TLS endpoints** from wherever the application runs (with the verified CA file):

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
| `LDAPTLS_CACERT` / `LDAPTLS_REQCERT=demand` | Per-command forms of `TLS_CACERT` / `TLS_REQCERT` in `ldap.conf`; `demand` aborts when the certificate is not trusted or the name does not match |
| `-x` | Simple authentication (anonymous here, because there is no `-D`) |
| `-b '' -s base` | Search the root DSE (empty base, scope base) |
| `-ZZ` (StartTLS variant: `-H ldap://…:389 -ZZ`) | Issue StartTLS and **fail** if it does not succeed (`-Z` alone would continue unencrypted) |

The meaning of the `s_client` options is in [[tls-handshake-and-verification_en#5.1 openssl s_client|VI.B.01 TLS §5.1]].

## 6. The Directory Manager

`cn=Directory Manager` is the LDAP superuser. It bypasses all access controls and is needed for adding a CA (`ipa-ca-install`), restores, KRA installation, `ipa-server-certinstall`, `ipa-compat-manage` and similar tasks. Replica installation does not need it: each replica copies the password hash from the server it joins. Never use it for daily work or in applications.

Its password is stored **per server** in `dse.ldif`. To reset it (for example when it is lost), repeat on **every** server:

```bash
sudo pwdhash -D /etc/dirsrv/slapd-IDM-EXAMPLE-COM 'NEW-DM-PASSWORD'   # prints {PBKDF2_SHA256}…
sudo ipactl stop
sudo vi /etc/dirsrv/slapd-IDM-EXAMPLE-COM/dse.ldif      # set  nsslapd-rootpw: {PBKDF2_SHA256}…
sudo ipactl start
```

The password also encrypts `/root/cacert.p12` and `/root/ca-agent.p12`; update the parameter sheet entry when it changes ([[freeipa-overview-and-planning_en#5.2 Management accounts and passwords|VI.E.01 parameter sheet]]).

## 7. Restricting anonymous access

`nsslapd-allow-anonymous-access` can be `on` (default), `rootdse` (anonymous clients see only the root DSE) or `off`. Red Hat recommends `rootdse`, not `off`, so that clients can still discover server capabilities. Before changing it, make sure no client depends on anonymous reads (old clients, realmd discovery, compat-tree consumers). The setting is in `cn=config`, so **apply it on every server**.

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

The compat plug-in (slapi-nis) publishes a flattened, RFC 2307-style view under `cn=compat` for legacy LDAP clients (old Unix systems, some storage appliances). It is **disabled** on new FreeIPA 4.13 installations, and NIS server emulation no longer exists on Rocky 10.

```bash
sudo ipa-compat-manage status
sudo ipa-compat-manage enable        # asks for the Directory Manager password
sudo systemctl restart dirsrv@IDM-EXAMPLE-COM
```

It is per-server configuration. Prefer pointing modern clients at `cn=accounts` with SSSD.

## 9. Logs, auditing and the 389-ds tools

| File | Contents |
|---|---|
| `/var/log/dirsrv/slapd-IDM-EXAMPLE-COM/access` | Every connection, bind, search and modify, with result codes and timings (`etime`, `wtime`) |
| `/var/log/dirsrv/slapd-IDM-EXAMPLE-COM/errors` | Errors, replication messages, plug-in output |
| `/var/log/dirsrv/slapd-IDM-EXAMPLE-COM/audit` | Every write operation, when audit logging is enabled |

The audit log is the most complete trail of changes, because changes can also arrive over raw LDAP, not only through the API. Enable it on every server:

```bash
sudo dsconf slapd-IDM-EXAMPLE-COM config replace nsslapd-auditlog-logging-enabled=on
```

`dsconf` and `dsctl` work on IdM instances. As root, address the instance by name (LDAPI autobind); remotely, pass `-D "cn=Directory Manager" ldaps://host`. Start and stop IdM with `systemctl` or `ipactl`, never with `dsctl`.

```bash
sudo dsctl slapd-IDM-EXAMPLE-COM healthcheck                 # Rocky 10.3: also works while the instance is stopped
sudo dsconf slapd-IDM-EXAMPLE-COM replication monitor        # replication state of all agreements
sudo dsconf slapd-IDM-EXAMPLE-COM repl-agmt list --suffix="dc=idm,dc=example,dc=com"
sudo dsconf slapd-IDM-EXAMPLE-COM backend config get         # database settings
sudo dsconf slapd-IDM-EXAMPLE-COM monitor server             # connections, threads, operations
```

**LMDB:** 389-ds 3.x on Rocky 10 creates LMDB instances only. The important setting is `nsslapd-mdb-max-size` (in `cn=mdb,cn=config,cn=ldbm database,cn=plugins,cn=config`): large enough for all data, but not excessive, because the file is memory-mapped. Recent versions also offer `dsconf … repl-conflict delete-all`, `dsconf … config refresh-certs` (load a new TLS certificate without a restart) and thread-pool metrics in `cn=monitor`.

## 10. Kerberos essentials

In the **AS exchange** the user proves knowledge of the password-derived key (pre-authentication) and receives a **TGT**. In the **TGS exchange** the TGT buys a **service ticket** for one particular service. The service decrypts that ticket with the long-term key in its **keytab** and accepts it without contacting the KDC and without ever seeing the password. The password never crosses the network.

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

```bash
kinit alice                 # get a TGT (after an admin reset, forces a password change)
klist                       # tickets in the cache (KCM: by default)
kdestroy -A                 # remove all tickets
kvno HTTP/web01.idm.example.com   # fetch a service ticket: tests the KDC and the principal
```

**Service principals and keytabs:**

```bash
ipa service-add HTTP/web01.idm.example.com        # the host must exist in IdM
# On web01, as root (authenticates with the host keytab)
sudo ipa-getkeytab -s ipa01.idm.example.com -p HTTP/web01.idm.example.com -k /etc/httpd/conf/http.keytab
```

`ipa-getkeytab` **generates new keys by default**, which invalidates every existing copy of that keytab (for example on other load-balanced nodes). Add `-r` to fetch the current keys instead, and allow the other hosts to do so:

```bash
ipa service-allow-retrieve-keytab HTTP/web01.idm.example.com --hosts=web02.idm.example.com
sudo ipa-getkeytab -r -s ipa01.idm.example.com -p HTTP/web01.idm.example.com -k /etc/httpd/conf/http.keytab   # on web02
```

**Ticket lifetimes** (defaults: 1 day, renewable for 7 days; clocks may differ by at most 5 minutes):

```bash
ipa krbtpolicy-show
ipa krbtpolicy-mod --maxlife=86400 --maxrenew=604800       # global
ipa krbtpolicy-mod alice --maxlife=36000                   # per user
```

- Further topics are in the RHEL 10 manual *Managing IdM users, groups, hosts, and access control rules*: principal aliases (`ipa user-add-principal`), PKINIT (`kinit` with a certificate or smart card; Rocky 10 supports only Diffie-Hellman PKINIT), PAC information, constrained and resource-based delegation, and the KDC proxy (Kerberos over HTTPS).
- Never modify IdM principals with `kadmin.local`; use `ipa` commands, which keep the LDAP entries consistent.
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

SSSD caches identities, rules and (after a successful login) credentials, so logins keep working for a while if no server answers. What happens inside the client (NSS, PAM modules, SSSD responders and cache) is in [[linux-identity-sssd-nss-pam_en|VI.I.01 Linux Identity]].

### 11.2 Single sign-on from the workstation

1. `kinit alice-adm` (or the GDM login on an enrolled workstation) sends one AS-REQ to a KDC and stores a **TGT**.
2. `ssh alice-adm@ipa01.idm.example.com`: the client uses the TGT to ask for a ticket for `host/ipa01.idm.example.com` (TGS-REQ).
3. sshd decrypts that ticket with its keytab and accepts it (AP-REQ). No password is typed or sent, and HBAC still decides.
4. A browser with Negotiate enabled does the same for `HTTP/ipa01.idm.example.com` (SPNEGO): that is the Web UI's single sign-on.

### 11.3 The `ipa` CLI and the Web UI

1. HTTPS to Apache on `/ipa/json`, verified with the IdM root CA.
2. Authentication with a ticket for `HTTP/ipa01…` (CLI and SSO). With the password form, the server obtains that ticket on your behalf and keeps it in an encrypted session.
3. The IdM framework performs the LDAP operations **as you** (Kerberos constrained delegation, GSSAPI bind), so LDAP access controls, which RBAC is made of, decide what you may change.
4. The change is written on that server and replicates to the others within seconds.

### 11.4 Applications in Kubernetes (JupyterHub, Keycloak)

LDAPS to port 636, with TLS verified against the CA from the ConfigMap. The application binds as its system account (section 5) and searches for the user, then checks the user's password by binding as the user's DN with the password the user typed, and reads groups from `memberOf`. No Kerberos is involved, and the application never stores user passwords. Keycloak's LDAP federation works the same way ([[sso-and-keycloak_en|VI.H.02 SSO and Keycloak]]).

### 11.5 Password changes

`kpasswd` (port 464), `ipa passwd` and the Web UI all end in the `ipa_pwd_extop` Directory Server plug-in. It updates the LDAP password hash and the Kerberos keys together, and the change replicates to every server, so every KDC knows the new key. The password policy is enforced on both paths. Lockout counters are kept per server and not replicated, so with `N` servers an attacker can try roughly `N × maxfail` times.

### 11.6 Between servers

The two LDAP suffixes replicate over port 389, authenticated by GSSAPI with the `ldap/` principals: `domain` (`dc=idm,dc=example,dc=com`) between all servers, and `ca` (`o=ipaca`) between CA servers. During a replica installation, Custodia transfers the CA keys over HTTPS ([[freeipa-replicas-and-topology_en|VI.E.04 Replicas]]).

### 11.7 Why DNS and time matter

- Clients locate LDAP and the KDCs through the SRV records and learn the realm from the `_kerberos` TXT record: a missing record means failed enrolment or no failover ([[freeipa-dns-records_en|VI.E.02 DNS Records]]).
- Kerberos principals and TLS certificates are tied to FQDNs, so forward and reverse DNS must agree.
- Kerberos rejects clocks more than 5 minutes apart.
- `ipa-ca` must resolve to the CA servers, because issued certificates point to it for OCSP and CRL.
