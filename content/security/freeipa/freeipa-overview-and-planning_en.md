---
title: "VI-E-01 FreeIPA Overview"
aliases:
  - FreeIPA
  - IdM
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_overview_and_planning_en
---

[[freeipa-overview-and-planning_zh|VI-E-01 中文版]] · [[security/freeipa/index|VI-E FreeIPA]] · [[identity-and-pki-overview_en|VI-A-01 Identity and PKI Overview]]

Start here for the FreeIPA notes. **FreeIPA** (also called IdM) is a central account system for Linux: one place that holds every user, group, machine and permission rule, checks logins, and issues certificates. This page explains what it's made of, which versions Rocky Linux 10 comes with, which decisions you can't change after installing, and how **our** domain is laid out, with every installer value and every admin password's location written down in one settings sheet. The other FreeIPA notes do the work:

| Note | What it covers |
|---|---|
| This note | Parts, versions, planning, our setup, settings sheet |
| [[freeipa-server-installation_en\|VI-E-03 Server Installation]] | Preparing the VM, firewall, installing and checking the first server, first-day settings, other ways to install |
| [[freeipa-dns-records_en\|VI-E-02 DNS Records]] | Name-to-address and address-to-name records, the SRV/TXT/`ipa-ca` records on separate DNS, built-in DNS |
| [[freeipa-replicas-and-topology_en\|VI-E-04 Replicas and Topology]] | Adding, connecting and removing servers |
| [[freeipa-client-enrollment_en\|VI-E-05 Client Enrollment]] | Kubernetes nodes, Rocky and Ubuntu machines, automatic mounts |
| [[freeipa-users-groups-and-policy_en\|VI-E-06 Users, Groups and Access Policy]] | Users, groups, machines, password rules, HBAC, sudo, RBAC, two-factor login, ID ranges |
| [[freeipa-ldap-and-kerberos_en\|VI-E-07 LDAP and Kerberos]] | The directory, login accounts for apps, Kerberos, and how both work together in every kind of login |
| [[freeipa-certificate-authority_en\|VI-E-08 Certificate Authority]] | The built-in Dogtag CA: trust, issuing, profiles, renewal, ACME, recovery |
| [[freeipa-operations_en\|VI-E-10 Operations]] | Services, reaching the web page, backup and restore, monitoring, updates, Ansible, troubleshooting |

> [!warning] Stand-in values only
> All names, addresses and secrets in the FreeIPA notes are examples. These notes may be published with the Quartz site: keep real passwords in the password manager or in Ansible Vault, and only write down here *where* each one is kept.

Rocky Linux is rebuilt from RHEL, so Red Hat's *Identity Management* (IdM) documentation for RHEL 10 is the official reference for the FreeIPA that comes with Rocky. "IdM" and "FreeIPA" mean the same software. The commands in these notes were checked against the FreeIPA 4.13 man pages and the Red Hat documentation, but haven't been run on this setup yet: practise on throwaway VMs first.

## 1. What FreeIPA is made of

FreeIPA isn't one program. It's a set of standard services that share **one LDAP database, copied to every server**, plus a management layer on top.

```text
                  Clients: SSSD, certmonger, krb5 libraries, ipa CLI, browsers
      88/464 Kerberos   389/636 LDAP   443 Web UI + JSON-RPC API   80 OCSP/CRL   (53 DNS)
 ┌───────────────────────────────────────┴───────────────────────────────────────────┐
 │ ipa01.idm.example.com                                                              │
 │                                                                                     │
 │  httpd ──── IPA framework (Python): Web UI, JSON-RPC API, proxies to the CA         │
 │  krb5kdc / kadmin ─── MIT Kerberos KDC; principals and keys live in LDAP            │
 │  ns-slapd (389-ds instance slapd-IDM-EXAMPLE-COM)                                   │
 │      ├── dc=idm,dc=example,dc=com   users, groups, hosts, services, policies, DNS   │
 │      └── o=ipaca                    Dogtag CA data (certificates, requests, CRLs)   │
 │  pki-tomcatd ─── Dogtag: CA, optional KRA (vault), ACME responder                   │
 │  named + bind-dyndb-ldap ─── optional integrated DNS, zones stored in LDAP          │
 │  ipa-custodia (key exchange for replicas), ipa-otpd (OTP/RADIUS/IdP/passkey)        │
 │  certmonger (tracks and renews certificates), sssd, chronyd                         │
 └────────────────────────────────────────────────────────────────────────────────────┘
          ▲  multi-supplier replication of both suffixes (domain and ca)  ▼
                   ipa02, ipa03 … (every server is read/write; up to 60)
```

| Component | systemd unit(s) | What it does | Where its data lives |
|---|---|---|---|
| 389 Directory Server | `dirsrv@IDM-EXAMPLE-COM` | The database for everything: accounts, rules, Kerberos keys, DNS zones, CA records | `/var/lib/dirsrv/slapd-IDM-EXAMPLE-COM/`, config in `/etc/dirsrv/slapd-IDM-EXAMPLE-COM/` |
| MIT Kerberos | `krb5kdc`, `kadmin` | Single sign-on tickets; password changes (kpasswd, port 464) | Principals and keys in LDAP; `/var/kerberos/krb5kdc/` |
| Dogtag PKI | `pki-tomcatd@pki-tomcat` | Issues, renews and cancels certificates; OCSP/CRL; KRA; ACME | NSS database `/etc/pki/pki-tomcat/alias/`, LDAP `o=ipaca` |
| Apache httpd | `httpd` | Web page `https://<server>/ipa/ui/`, API, CA go-between, CRL/OCSP on port 80 | `/var/lib/ipa/certs/httpd.crt`, `/etc/httpd/conf.d/ipa*.conf` |
| BIND (optional) | `named`, `ipa-dnskeysyncd` | The official DNS for the IdM zones, with SRV records kept up to date automatically | Zones in LDAP (`cn=dns,…`) |
| Custodia | `ipa-custodia` | Safely sends secrets (CA keys and so on) to new replicas | `/etc/ipa/custodia/` |
| OTP daemon | `ipa-otpd` (socket) | Two-factor, RADIUS go-between, outside login providers and passkey login | — |
| certmonger | `certmonger` | Keeps track of every IdM certificate and renews it before it runs out | `/var/lib/certmonger/` |
| Samba/winbind (optional) | `smb`, `winbind` | Only with an Active Directory trust | — |

The 389-ds instance name is the realm with dots swapped for dashes. The client side is kept small on purpose: **SSSD** (looking up users, checking logins, keeping a local copy, HBAC/sudo/automount rules), **certmonger**, Kerberos settings (`/etc/krb5.conf`), the CA file (`/etc/ipa/ca.crt`) and the `ipa` command. How LDAP and Kerberos split the work is in [[freeipa-ldap-and-kerberos_en|VI-E-07 LDAP and Kerberos]]. How FreeIPA compares with Active Directory, OpenLDAP and 389 DS, and why an account system needs more than LDAP, is in [[ldap-implementations_en#4. FreeIPA and the full identity stack|VI-G-04 LDAP Implementations, section 4]].

## 2. What Rocky Linux 10 ships

Taken from the Rocky Linux 10.3 `AppStream`/`BaseOS` package lists (2026-12-02):

| Component | Version |
|---|---|
| FreeIPA (`ipa-server`, `ipa-client`) | 4.13.4 |
| 389 Directory Server (`389-ds-base`) | 3.3.0 (LMDB backend only) |
| Dogtag PKI (`idm-pki-*`) | 11.9.0 |
| SSSD | 2.13.1 |
| BIND (built-in DNS) | 9.18.33 |
| `ipa-healthcheck` | 0.19 |
| `ansible-freeipa` | 1.17.0 |

Rocky Linux 10 facts that shape the setup:

| Fact | What it means |
|---|---|
| Needs at least an x86-64-v3 CPU | Proxmox CPU type `host` or `x86-64-v3`; the default `kvm64` / `x86-64-v2-AES` types can't boot Rocky 10 |
| 389 Directory Server 3.x only creates LMDB instances | Random certificate serial numbers (RSNv3) are the default |
| IdM packages are ordinary AppStream RPMs | `dnf install ipa-server`; there's no `dnf module enable idm` step |
| SSSD: can't list all users, `authselect` profile `sssd` | `getent passwd` without a name only lists local users; look users up by name |
| Pretend-NIS server and RSA PKINIT removed | Use SSSD/LDAP; PKINIT uses Diffie-Hellman |
| FIPS mode is switched on when the OS is installed (`fips=1` on the installer boot line) | Decide before installing IdM; a realm without FIPS can't be moved to FIPS |
| Keeping CA keys on an HSM is fully supported | An option for the CA keys, but only for a new CA |

FreeIPA 4.13 defaults worth knowing up front:

| Default | Effect on a new install |
|---|---|
| Random Serial Numbers v3 (RSNv3) | Random certificate serial numbers; expired certificates are cleared out automatically 30 days after they run out |
| Compat tree and NIS plug-ins switched off | Old LDAP clients that read `cn=compat` need `ipa-compat-manage enable` ([[freeipa-ldap-and-kerberos_en\|VI-E-07 LDAP]]) |
| `ipa sysaccount-*` commands | Application LDAP login accounts are managed with the `ipa` command instead of LDIF written by hand |
| Encrypted DNS (DNS over TLS) | `--dns-over-tls` options for servers, replicas and clients (built-in DNS only) |
| `ipa-idrange-fix` | Finds users and groups outside the defined ID ranges and suggests fixes |
| Full 32-bit UID/GID space | Only possible after switching off subordinate IDs ([[freeipa-users-groups-and-policy_en\|VI-E-06 ID ranges]]) |

## 3. Planning: decisions you cannot undo

### 3.1 Fixed at installation time

| Decision | Options | Can it change later? |
|---|---|---|
| Server host name (FQDN) | Lowercase, only letters/digits/hyphens, not `localhost`, points to a real (not loopback) address, not the same as the domain | **No.** Replace the server with a new replica instead |
| DNS domain | for example `idm.example.com`; several parts, never a single part like `.lab`; must not overlap an AD domain if a trust is planned | **No** |
| Kerberos realm | Usually the domain in capitals: `IDM.EXAMPLE.COM`; the LDAP base DN is built from it | **No** |
| CA mode | Built-in root that signs itself (default) / built-in CA signed by an outside CA / no CA | Partly: a CA can be added later (`ipa-ca-install`); signs-itself ↔ signed-from-outside can be switched (`ipa-cacert-manage renew`); a CA **can't** be removed from a server without reinstalling it |
| CA subject and certificate subject base | `--ca-subject`, `--subject-base` | **No** for the existing CA |
| Random serial numbers | On by default | Can only be picked for a **new** CA |
| CA keys on an HSM | `--token-name`, `--token-library-path` | **No** moving an existing CA or KRA onto an HSM |
| FIPS mode | Switched on in the OS before installing IdM | **No** moving a realm without FIPS over |
| ID range | A random block of 200,000 IDs by default, or `--idstart`/`--idmax` | New ranges can be added, but the first range stays. Set it now if UIDs must match who owns existing files (NFS, Lustre, CephFS) |

### 3.2 Can be added later

| Capability | How |
|---|---|
| Built-in DNS on a server | `ipa-dns-install` (no uninstall; to remove DNS from a server, retire the server and reinstall it) |
| CA on a replica | `ipa-ca-install` |
| KRA / vaults | `ipa-kra-install` |
| AD trust | `ipa-adtrust-install`, then `ipa trust-add` |
| ACME | `ipa-acme-manage enable` |
| Encrypted DNS | `ipa-dns-install --dns-over-tls …` |

Built-in and separate DNS are compared in [[freeipa-dns-records_en#2. Integrated or external DNS|VI-E-02 DNS Records]]. We use **separate DNS**.

### 3.3 Topology and sizing

| Number of entries | RAM (minimum) | Swap |
|---|---|---|
| 10,000 users and 100 groups | 4 GB | 4 GB |
| 100,000 users and 50,000 groups | 16 GB | 4 GB |

A user or machine entry with a certificate is roughly 5–10 kB. RAM helps more than disk, because the directory answers from memory. On a hypervisor **switch off memory ballooning** or reserve the full RAM for IdM VMs. Give each server 2+ vCPUs and 10–20 GB free under `/var`.

Rules for how servers are linked (from Red Hat's advice on copying and disaster recovery):

- Run **at least two servers, preferably three, with the CA role**. If the only CA server is lost and there's no backup of a CA server, the whole setup can't be rebuilt.
- Connect each server to **at least two** others and to **no more than four** (a guideline, not a hard limit); at most 60 servers in total.
- Install replicas **one at a time**.
- If you like, make one server a **hidden replica** with every role, used only for backups and snapshots and not announced to clients.

## 4. Our deployment at a glance

```mermaid
flowchart LR
    subgraph DNS["Institutional DNS (PowerDNS)"]
        F["idm.example.com: A, SRV, TXT, ipa-ca"]
        R["1.168.192.in-addr.arpa: PTR"]
    end
    subgraph IDM["FreeIPA servers: Rocky Linux 10 VMs on Proxmox"]
        I1["ipa01 .50: CA renewal + CRL"]
        I2["ipa02 .51: CA"]
        I3["ipa03 .52: CA + backups"]
        I1 <-->|replication| I2
        I2 <-->|replication| I3
        I3 <-->|replication| I1
    end
    K["Kubernetes nodes (SSSD)"] -->|"Kerberos, LDAP, HTTPS"| IDM
    W["Ubuntu 26.04 workstation (SSSD, browser)"] -->|"Kerberos, LDAP, Web UI"| IDM
    P["Pods: JupyterHub, Keycloak"] -->|"LDAPS 636"| IDM
    K -.->|SRV lookups| DNS
    W -.->|SRV lookups| DNS
```

| Item | Example value (replace) |
|---|---|
| Operating system | Rocky Linux 10 x86_64, minimal install; FreeIPA 4.13 from AppStream |
| VM per server | Proxmox, CPU type `host` or `x86-64-v3`, 2+ vCPU, 8 GB RAM (4 GB at least), ballooning off, 40 GB disk |
| IdM DNS domain | `idm.example.com` |
| Kerberos realm | `IDM.EXAMPLE.COM` |
| LDAP base DN | `dc=idm,dc=example,dc=com` |
| Directory Server instance | `slapd-IDM-EXAMPLE-COM` (systemd unit `dirsrv@IDM-EXAMPLE-COM`) |
| Network | `192.168.1.0/24`, gateway `192.168.1.1`; admin VPN `10.8.0.0/24` |
| IdM servers | `ipa01.idm.example.com` `192.168.1.50` (first server, CA renewal server, CRL publisher) · `ipa02` `192.168.1.51` · `ipa03` `192.168.1.52` (backup machine). All three have the CA role |
| Separate DNS | The organisation's PowerDNS (`dns01.example.com`, the official source); resolvers `192.168.1.10`, `192.168.1.11` |
| NTP | `ntp1.example.com`, `ntp2.example.com` |
| Kubernetes nodes | `k8s-cp01` `.61`, `k8s-w01` `.62`, `k8s-w02` `.63` (all in `idm.example.com`) |
| Personal workstation | `ws01.idm.example.com`, Ubuntu 26.04 LTS |
| Root CA | Built-in Dogtag CA, signs itself: `CN=IDM.EXAMPLE.COM Root CA,O=IDM.EXAMPLE.COM` |
| Web page | `https://ipa01.idm.example.com/ipa/ui/` (any server) |

**Build order**

1. Fill in the settings sheet and store the secrets (section 5).
2. Create `ipa01`, publish its A and PTR records, open the firewall ([[freeipa-server-installation_en|VI-E-03 Server Installation]], [[freeipa-dns-records_en|VI-E-02 DNS Records]]).
3. Install `ipa01`, publish the generated records, apply the first-day settings.
4. Add `ipa02`, then `ipa03`, and publish the records again after each one ([[freeipa-replicas-and-topology_en|VI-E-04 Replicas]]).
5. Set up backups on `ipa03` ([[freeipa-operations_en|VI-E-10 Operations]]).
6. Join the Kubernetes nodes and the workstation ([[freeipa-client-enrollment_en|VI-E-05 Client Enrollment]]); manage everything through the web page or the `ipa` command.

## 5. Parameter sheet: settings and passwords

Decide and write down every value before running the installer. Values marked **fixed** can't be changed after installing.

### 5.1 Installer settings (`ipa-server-install` options)

| Setting | Option | Our value | Meaning and use | Change later? |
|---|---|---|---|---|
| Server FQDN | `--hostname` | `ipa01.idm.example.com` | This server's identity: web page address, Kerberos principals `host/`, `HTTP/`, `ldap/` + full name, certificate name | **Fixed** (replace the server to rename it) |
| IP address | `--ip-address` | `192.168.1.50` | Must already be set on the network card and match the A/PTR records; the installer doesn't set up networking | Avoid |
| DNS domain | `--domain` | `idm.example.com` | The zone that holds the IdM SRV/TXT records; clients find servers there. No other Kerberos/LDAP system (such as AD) may publish SRV records in it | **Fixed** |
| Kerberos realm | `--realm` | `IDM.EXAMPLE.COM` | The login namespace (`alice@IDM.EXAMPLE.COM`); the base DN `dc=idm,dc=example,dc=com` is built from it | **Fixed** |
| Directory Manager password | `--ds-password` (`-p`) | prompted | Section 5.2 row 1 | Section 5.2 |
| `admin` password | `--admin-password` (`-a`) | prompted | Section 5.2 row 2 | Section 5.2 |
| Built-in DNS | `--setup-dns` | **not used** | DNS stays on PowerDNS; the installer writes out the records we must publish | Can be added later, never removed |
| CA type | none (default) | built-in CA, root signs itself | Dogtag on this server is the root CA and issues every IdM certificate. You get this mode by *not* giving `--external-ca` or `--*-cert-file` | Can't be removed; can later be re-signed by an outside CA |
| CA subject | `--ca-subject` | `CN=IDM.EXAMPLE.COM Root CA,O=IDM.EXAMPLE.COM` | Name of the root every client trusts. Default `CN=Certificate Authority,O=IDM.EXAMPLE.COM` | **Fixed** |
| Subject base | `--subject-base` | `O=IDM.EXAMPLE.COM` (default) | Added to the end of issued certificates' names, for example `CN=ipa01.idm.example.com,O=IDM.EXAMPLE.COM` | **Fixed** |
| CA signing algorithm | `--ca-signing-algorithm` | `SHA256withRSA` (default) | Signature on the CA certificate; the CA key is RSA 3072 | At CA renewal |
| Random serial numbers | `--random-serial-numbers` | on (automatic on Rocky 10) | Random serial numbers and automatic clearing out of expired certificates | **Fixed** |
| Time servers | `--ntp-server` (repeat) | `ntp1.example.com`, `ntp2.example.com` | Written to chrony. Only use `-N` if Ansible already manages chrony. Kerberos allows clocks to be 5 minutes apart | Edit `/etc/chrony.conf` |
| ID range | `--idstart`, `--idmax` | `1000000`, `1199999` | The pool of UID/GID numbers for users and groups (200,000 IDs). Must not overlap local UIDs, other directories or the owners of existing CephFS files | First range **fixed**; more can be added |
| Default HBAC rule | `--no-hbac-allow` | set | Don't create `allow_all`: nobody logs in to IdM machines until an HBAC rule allows it | Rules can be edited |
| Home folders | `--mkhomedir` | set | PAM creates `/home/<user>` at first login on this server | Yes |
| Secret vaults (KRA) | `--setup-kra` | not now | Add later with `ipa-kra-install` if vaults are needed | Can be added |
| Install without questions | `-U` | not used | Answering questions asks for both passwords, so they never show up in the shell history or `ps` | – |

### 5.2 Management accounts and passwords

Make each secret in the password manager. The "Stored as" column is the only thing to write down here.

| # | Account or secret | Identity | Set by | Stored as |
|---|---|---|---|---|
| 1 | **Directory Manager** password | `cn=Directory Manager`: LDAP superuser, skips all access rules, **not** a Kerberos principal | `ipa-server-install` asks | Vault `ipadm_password`; PW manager "IdM / Directory Manager" |
| 2 | **`admin`** password | `admin@IDM.EXAMPLE.COM`, `uid=admin,cn=users,cn=accounts,dc=idm,dc=example,dc=com`, member of `admins` | `ipa-server-install` asks | Vault `ipaadmin_password`; PW manager "IdM / admin" |
| 3 | Named administrators | for example `alice-adm@IDM.EXAMPLE.COM` in group `admins` | `ipa user-add` (first-day settings) | Each admin's own password manager |
| 4 | One-time passwords for machines | host entry, for example `k8s-w01.idm.example.com` | `ipa host-add FQDN --random` | – |
| 5 | Application login accounts | `uid=jupyterhub,cn=sysaccounts,cn=etc,dc=idm,dc=example,dc=com` | `ipa sysaccount-add jupyterhub --random` | Kubernetes Secret or outside password vault |
| 6 | Backup encryption key | GPG key "IdM backup" on `ipa03` | `gpg --quick-generate-key` | PW manager "IdM / backup GPG" + offline key file |
| 7 | Login for the copy kept elsewhere | root SSH key on `ipa03` for `backup01` | `ssh-keygen` | Key kept on the server |
| 8 | Local root / console access | `root` (or a local admin with sudo) on each server | OS install | PW manager "ipa0X / root" |
| 9 | Login for DNS updates | PowerDNS account, API key or TSIG key | DNS team | DNS team |
| – | Kerberos master key | KDC database master key | made automatically | – |

What each one is for, with the same row numbers:

| # | Account or secret | Used for | Rules and notes |
|---|---|---|---|
| 1 | **Directory Manager** password | `ipa-restore`, `ipa-ca-install`, `ipa-kra-install`, `ipa-server-certinstall`, `ldapmodify` on `cn=config`. It also locks `/root/cacert.p12` (backup of the root CA key) and `/root/ca-agent.p12` | 8 to **63** characters (longer breaks the CA install). Replicas copy it when installed; a later change must be repeated on every server |
| 2 | **`admin`** password | Full IdM admin: web page, `ipa` command, joining machines, installing replicas | At least 8 characters. Emergency account; the password rules apply to it, so check when it expires (`ipa user-show admin --all`) |
| 3 | Named administrators | Everyday admin work, traceable to each person | Personal; optional one-time code as a second factor |
| 4 | One-time passwords for machines | Joining a client or replica without handing out the admin password | Works once; stops working once the machine has joined. Don't store |
| 5 | Application login accounts | LDAP logins by JupyterHub, Keycloak, Grafana and similar | One per application; read-only by default; change regularly |
| 6 | Backup encryption key | `ipa-backup --gpg` locks backups with it; restores need the key and passphrase | Keep an exported copy off the server, or the backups can't be read after losing `ipa03` |
| 7 | Login for the copy kept elsewhere | `rsync` of backups to the backup server | Limit it on `backup01` to the backup folder |
| 8 | Local root / console access | Logging in when IdM is down (Proxmox console) | Not managed by IdM |
| 9 | Login for DNS updates | Publishing the IdM records | Belongs to the DNS team |
| – | Kerberos master key | Locks the Kerberos keys stored in LDAP | Nothing to write down (`--master-password` is outdated) |

### 5.3 The same values as Ansible variables

Our Ansible repository uses the [ansible-freeipa](https://github.com/freeipa/ansible-freeipa) roles ([[freeipa-operations_en#7. Automating with Ansible|VI-E-10 automation]]). The variables match the options above; the two passwords live in an `ansible-vault` file:

```yaml
# group_vars/ipaserver.yml (non-secret)
ipaserver_domain: idm.example.com
ipaserver_realm: IDM.EXAMPLE.COM
ipaserver_setup_dns: false
ipaserver_ca_subject: "CN=IDM.EXAMPLE.COM Root CA,O=IDM.EXAMPLE.COM"
ipaserver_subject_base: "O=IDM.EXAMPLE.COM"
ipaserver_ca_signing_algorithm: SHA256withRSA
ipaserver_idstart: 1000000
ipaserver_idmax: 1199999
ipaserver_no_hbac_allow: true
ipaclient_ntp_servers: [ntp1.example.com, ntp2.example.com]
# host_vars/ipa01.idm.example.com.yml: ipaserver_ip_addresses: [192.168.1.50]

# vault/idm.yml (ansible-vault encrypted)
ipadm_password: "<Directory Manager, 8 to 63 characters>"
ipaadmin_password: "<admin>"
```

## 6. References

- FreeIPA 4.13 man pages (branch `ipa-4-13`): [ipa-server-install(1)](https://github.com/freeipa/freeipa/blob/ipa-4-13/install/tools/man/ipa-server-install.1), [ipa-replica-install(1)](https://github.com/freeipa/freeipa/blob/ipa-4-13/install/tools/man/ipa-replica-install.1), [ipa-client-install(1)](https://github.com/freeipa/freeipa/blob/ipa-4-13/client/man/ipa-client-install.1), [ipa-backup(1)](https://github.com/freeipa/freeipa/blob/ipa-4-13/install/tools/man/ipa-backup.1), [ipa-restore(1)](https://github.com/freeipa/freeipa/blob/ipa-4-13/install/tools/man/ipa-restore.1). On a server: `man ipa-server-install`, `ipa-server-install --help`.
- Red Hat Enterprise Linux 10 documentation, Identity Management: [docs.redhat.com, RHEL 10](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10) (installing IdM, certificates, access control, disaster recovery, "considerations in adopting RHEL 10").
- FreeIPA project: [freeipa.org](https://www.freeipa.org/) (release notes and design pages).
- ansible-freeipa role variables: [ipaserver](https://github.com/freeipa/ansible-freeipa/blob/master/roles/ipaserver/README.md), [ipaclient](https://github.com/freeipa/ansible-freeipa/blob/master/roles/ipaclient/README.md).
- Rocky Linux package mirrors: [dl.rockylinux.org](https://dl.rockylinux.org/pub/rocky/).
