---
title: "VI.E.01 FreeIPA on Rocky Linux 10: Overview and Planning"
aliases:
  - FreeIPA
  - IdM
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_overview_and_planning_en
---

[[freeipa-overview-and-planning_zh|VI.E.01 中文版]] · [[security/access/freeipa/index|VI.E.00 FreeIPA]] · [[identity-and-pki-overview_en|VI.A.01 Identity and PKI Overview]]

This is the entry point to the FreeIPA notes. It explains what FreeIPA is made of, what Rocky Linux 10 ships, which decisions are fixed at installation time, and how **our** domain is laid out, with every installer value and every management secret recorded in one parameter sheet. The other FreeIPA notes do the work:

| Note | What it covers |
|---|---|
| This note | Components, versions, planning, our deployment, parameter sheet |
| [[freeipa-server-installation_en\|VI.E.03 Server Installation]] | Preparing the VM, firewall, installing and verifying the first server, day-1 settings, other installation scenarios |
| [[freeipa-dns-records_en\|VI.E.02 DNS Records]] | Forward/reverse records, the SRV/TXT/`ipa-ca` records on external DNS, integrated DNS |
| [[freeipa-replicas-and-topology_en\|VI.E.04 Replicas and Topology]] | Adding, connecting and removing servers |
| [[freeipa-client-enrollment_en\|VI.E.05 Client Enrollment]] | Kubernetes nodes, Rocky and Ubuntu machines, automount |
| [[freeipa-users-groups-and-policy_en\|VI.E.06 Users, Groups and Access Policy]] | Users, groups, hosts, password policy, HBAC, sudo, RBAC, 2FA, ID ranges |
| [[freeipa-ldap-and-kerberos_en\|VI.E.07 LDAP and Kerberos]] | The directory, bind accounts, Kerberos, and how both work together in every login flow |
| [[freeipa-certificate-authority_en\|VI.E.08 Certificate Authority]] | The integrated Dogtag CA: trust, issuing, profiles, renewal, ACME, recovery |
| [[freeipa-operations_en\|VI.E.10 Operations]] | Services, Web UI access, backup and restore, monitoring, updates, Ansible, troubleshooting |

> [!warning] Placeholders only
> All names, addresses and secrets in the FreeIPA notes are examples. These notes may be published with the Quartz site: keep real passwords in the password manager or in Ansible Vault, and record here only *where* each one is stored.

Rocky Linux rebuilds RHEL, so Red Hat's *Identity Management* (IdM) documentation for RHEL 10 is the authoritative reference for the FreeIPA build Rocky ships. "IdM" and "FreeIPA" mean the same software. The commands in these notes were checked against the FreeIPA 4.13 man pages and the Red Hat documentation, but not yet run against this deployment: rehearse on disposable VMs first.

## 1. What FreeIPA is made of

FreeIPA is not one daemon. It is a set of standard services that share **one replicated LDAP database** and a management framework.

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
| 389 Directory Server | `dirsrv@IDM-EXAMPLE-COM` | The database for everything: identities, policy, Kerberos keys, DNS zones, CA records | `/var/lib/dirsrv/slapd-IDM-EXAMPLE-COM/`, config in `/etc/dirsrv/slapd-IDM-EXAMPLE-COM/` |
| MIT Kerberos | `krb5kdc`, `kadmin` | Single sign-on tickets; password changes (kpasswd, port 464) | Principals and keys in LDAP; `/var/kerberos/krb5kdc/` |
| Dogtag PKI | `pki-tomcatd@pki-tomcat` | Issues, renews and revokes certificates; OCSP/CRL; KRA; ACME | NSS database `/etc/pki/pki-tomcat/alias/`, LDAP `o=ipaca` |
| Apache httpd | `httpd` | Web UI `https://<server>/ipa/ui/`, API, CA proxy, CRL/OCSP on port 80 | `/var/lib/ipa/certs/httpd.crt`, `/etc/httpd/conf.d/ipa*.conf` |
| BIND (optional) | `named`, `ipa-dnskeysyncd` | Authoritative DNS for the IdM zones, SRV records maintained automatically | Zones in LDAP (`cn=dns,…`) |
| Custodia | `ipa-custodia` | Transfers secrets (CA keys etc.) securely to new replicas | `/etc/ipa/custodia/` |
| OTP daemon | `ipa-otpd` (socket) | Two-factor, RADIUS proxy, external IdP and passkey authentication | — |
| certmonger | `certmonger` | Tracks every IdM certificate and renews it before expiry | `/var/lib/certmonger/` |
| Samba/winbind (optional) | `smb`, `winbind` | Only with an Active Directory trust | — |

The 389-ds instance name is the realm with dots replaced by dashes. The client side is deliberately small: **SSSD** (identity, authentication, caching, HBAC/sudo/automount rules), **certmonger**, Kerberos configuration (`/etc/krb5.conf`), the CA bundle (`/etc/ipa/ca.crt`) and the `ipa` CLI. How LDAP and Kerberos divide the work is in [[freeipa-ldap-and-kerberos_en|VI.E.07 LDAP and Kerberos]]. How FreeIPA compares with Active Directory, OpenLDAP and 389 DS, and why an identity system needs more than LDAP, is in [[ldap-implementations_en#4. FreeIPA and the full identity stack|VI.G.04 LDAP Implementations, section 4]].

## 2. What Rocky Linux 10 ships

Read from the Rocky Linux 10.3 `AppStream`/`BaseOS` package listings (2026-12-02):

| Component | Version |
|---|---|
| FreeIPA (`ipa-server`, `ipa-client`) | 4.13.4 |
| 389 Directory Server (`389-ds-base`) | 3.3.0 (LMDB backend only) |
| Dogtag PKI (`idm-pki-*`) | 11.9.0 |
| SSSD | 2.13.1 |
| BIND (integrated DNS) | 9.18.33 |
| `ipa-healthcheck` | 0.19 |
| `ansible-freeipa` | 1.17.0 |

Rocky Linux 10 facts that shape the deployment:

| Fact | Consequence |
|---|---|
| x86-64-v3 CPU baseline | Proxmox CPU type `host` or `x86-64-v3`; the default `kvm64` / `x86-64-v2-AES` types cannot boot Rocky 10 |
| 389 Directory Server 3.x creates LMDB instances only | Random certificate serial numbers (RSNv3) are the default |
| IdM packages are plain AppStream RPMs | `dnf install ipa-server`; there is no `dnf module enable idm` step |
| SSSD: no enumeration, `authselect` profile `sssd` | `getent passwd` without a name lists local users only; look users up by name |
| NIS server emulation and RSA PKINIT removed | Use SSSD/LDAP; PKINIT uses Diffie-Hellman |
| FIPS mode is enabled at OS installation (`fips=1` on the installer boot line) | Decide before installing IdM; a non-FIPS realm cannot be migrated to FIPS |
| HSM storage for CA keys is fully supported | Option for the CA keys, but only for a new CA |

FreeIPA 4.13 defaults worth knowing up front:

| Default | Effect on a new installation |
|---|---|
| Random Serial Numbers v3 (RSNv3) | Random certificate serials; expired certificates are pruned automatically 30 days after expiry |
| Compat tree and NIS plug-ins disabled | Legacy LDAP clients that read `cn=compat` need `ipa-compat-manage enable` ([[freeipa-ldap-and-kerberos_en\|VI.E.07 LDAP]]) |
| `ipa sysaccount-*` commands | Application LDAP bind accounts are managed with the CLI instead of hand-written LDIF |
| Encrypted DNS (DNS over TLS) | `--dns-over-tls` options for servers, replicas and clients (integrated DNS only) |
| `ipa-idrange-fix` | Finds users and groups outside the defined ID ranges and proposes fixes |
| Full 32-bit UID/GID space | Possible only after disabling subordinate IDs ([[freeipa-users-groups-and-policy_en\|VI.E.06 ID ranges]]) |

## 3. Planning: decisions you cannot undo

### 3.1 Fixed at installation time

| Decision | Options | Can it change later? |
|---|---|---|
| Server host name (FQDN) | Lowercase, letters/digits/hyphens only, not `localhost`, resolves to a non-loopback address, not equal to the domain | **No.** Replace the server with a new replica instead |
| DNS domain | e.g. `idm.example.com`; multi-label, never a single label like `.lab`; must not overlap an AD domain if a trust is planned | **No** |
| Kerberos realm | Conventionally the domain in upper case: `IDM.EXAMPLE.COM`; the LDAP base DN is derived from it | **No** |
| CA mode | Integrated self-signed root (default) / integrated CA signed by an external CA / CA-less | Partly: a CA can be added later (`ipa-ca-install`); self-signed ↔ externally signed can be switched (`ipa-cacert-manage renew`); a CA **cannot** be removed from a server without reinstalling it |
| CA subject and certificate subject base | `--ca-subject`, `--subject-base` | **No** for the existing CA |
| Random serial numbers | On by default | Selectable only for a **new** CA |
| CA keys on an HSM | `--token-name`, `--token-library-path` | **No** migration of an existing CA or KRA to an HSM |
| FIPS mode | Enabled on the OS before installing IdM | **No** migration from a non-FIPS realm |
| ID range | Random 200,000-ID block by default, or `--idstart`/`--idmax` | New ranges can be added, but the initial range sticks. Set it now if UIDs must match existing file ownership (NFS, Lustre, CephFS) |

### 3.2 Can be added later

| Capability | How |
|---|---|
| Integrated DNS on a server | `ipa-dns-install` (no uninstall; to remove DNS from a server, decommission and reinstall it) |
| CA on a replica | `ipa-ca-install` |
| KRA / vaults | `ipa-kra-install` |
| AD trust | `ipa-adtrust-install`, then `ipa trust-add` |
| ACME | `ipa-acme-manage enable` |
| Encrypted DNS | `ipa-dns-install --dns-over-tls …` |

Integrated versus external DNS is compared in [[freeipa-dns-records_en#2. Integrated or external DNS|VI.E.02 DNS Records]]. We use **external DNS**.

### 3.3 Topology and sizing

| Number of entries | RAM (minimum) | Swap |
|---|---|---|
| 10,000 users and 100 groups | 4 GB | 4 GB |
| 100,000 users and 50,000 groups | 16 GB | 4 GB |

A user or host entry with a certificate is roughly 5–10 kB. RAM helps more than disk, because the directory serves from cache. On a hypervisor **disable memory ballooning** or reserve the full RAM for IdM guests. Give each server 2+ vCPUs and 10–20 GB free under `/var`.

Topology rules (Red Hat replication and disaster-recovery guidance):

- Run **at least two servers, preferably three, with the CA role**. If the only CA server is lost and there is no backup of a CA server, the deployment cannot be rebuilt.
- Connect each server to **at least two** others and to **no more than four** (soft limit); at most 60 servers per topology.
- Install replicas **one at a time**.
- Optionally make one server a **hidden replica** with every role, used only for backups and snapshots and not advertised to clients.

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
| VM per server | Proxmox, CPU type `host` or `x86-64-v3`, 2+ vCPU, 8 GB RAM (4 GB minimum), ballooning off, 40 GB disk |
| IdM DNS domain | `idm.example.com` |
| Kerberos realm | `IDM.EXAMPLE.COM` |
| LDAP base DN | `dc=idm,dc=example,dc=com` |
| Directory Server instance | `slapd-IDM-EXAMPLE-COM` (systemd unit `dirsrv@IDM-EXAMPLE-COM`) |
| Network | `192.168.1.0/24`, gateway `192.168.1.1`; admin VPN `10.8.0.0/24` |
| IdM servers | `ipa01.idm.example.com` `192.168.1.50` (first server, CA renewal server, CRL publisher) · `ipa02` `192.168.1.51` · `ipa03` `192.168.1.52` (backup host). All three have the CA role |
| External DNS | Institutional PowerDNS (`dns01.example.com`, authoritative); resolvers `192.168.1.10`, `192.168.1.11` |
| NTP | `ntp1.example.com`, `ntp2.example.com` |
| Kubernetes nodes | `k8s-cp01` `.61`, `k8s-w01` `.62`, `k8s-w02` `.63` (all in `idm.example.com`) |
| Personal workstation | `ws01.idm.example.com`, Ubuntu 26.04 LTS |
| Root CA | Integrated Dogtag CA, self-signed: `CN=IDM.EXAMPLE.COM Root CA,O=IDM.EXAMPLE.COM` |
| Web UI | `https://ipa01.idm.example.com/ipa/ui/` (any server) |

**Build order**

1. Fill in the parameter sheet and store the secrets (section 5).
2. Create `ipa01`, publish its A and PTR records, open the firewall ([[freeipa-server-installation_en|VI.E.03 Server Installation]], [[freeipa-dns-records_en|VI.E.02 DNS Records]]).
3. Install `ipa01`, publish the generated records, apply the day-1 settings.
4. Add `ipa02`, then `ipa03`, and republish the records after each one ([[freeipa-replicas-and-topology_en|VI.E.04 Replicas]]).
5. Set up backups on `ipa03` ([[freeipa-operations_en|VI.E.10 Operations]]).
6. Enrol the Kubernetes nodes and the workstation ([[freeipa-client-enrollment_en|VI.E.05 Client Enrollment]]); administer through the Web UI or CLI.

## 5. Parameter sheet: settings and passwords

Decide and record every value before running the installer. Values marked **fixed** cannot be changed after installation.

### 5.1 Installer settings (`ipa-server-install` options)

| Setting | Option | Our value | Meaning and use | Change later? |
|---|---|---|---|---|
| Server FQDN | `--hostname` | `ipa01.idm.example.com` | Identity of this server: Web UI URL, Kerberos principals `host/`, `HTTP/`, `ldap/` + FQDN, certificate name | **Fixed** (replace the server to rename it) |
| IP address | `--ip-address` | `192.168.1.50` | Must already be configured on the NIC and match the A/PTR records; the installer does not configure networking | Avoid |
| DNS domain | `--domain` | `idm.example.com` | Zone that carries the IdM SRV/TXT records; clients discover servers there. No other Kerberos/LDAP system (such as AD) may publish SRV records in it | **Fixed** |
| Kerberos realm | `--realm` | `IDM.EXAMPLE.COM` | Authentication namespace (`alice@IDM.EXAMPLE.COM`); the base DN `dc=idm,dc=example,dc=com` is derived from it | **Fixed** |
| Directory Manager password | `--ds-password` (`-p`) | prompted | Section 5.2 row 1 | Section 5.2 |
| `admin` password | `--admin-password` (`-a`) | prompted | Section 5.2 row 2 | Section 5.2 |
| Integrated DNS | `--setup-dns` | **not used** | DNS stays on PowerDNS; the installer writes the records we must publish | Can be added later, never removed |
| CA type | none (default) | integrated CA, self-signed root | Dogtag on this server is the root CA and issues every IdM certificate. Root mode is selected by *not* giving `--external-ca` or `--*-cert-file` | Cannot be removed; can later be re-signed by an external CA |
| CA subject | `--ca-subject` | `CN=IDM.EXAMPLE.COM Root CA,O=IDM.EXAMPLE.COM` | Subject of the root every client trusts. Default `CN=Certificate Authority,O=IDM.EXAMPLE.COM` | **Fixed** |
| Subject base | `--subject-base` | `O=IDM.EXAMPLE.COM` (default) | Appended to issued certificates, e.g. `CN=ipa01.idm.example.com,O=IDM.EXAMPLE.COM` | **Fixed** |
| CA signing algorithm | `--ca-signing-algorithm` | `SHA256withRSA` (default) | Signature on the CA certificate; the CA key is RSA 3072 | At CA renewal |
| Random serial numbers | `--random-serial-numbers` | on (automatic on Rocky 10) | Random serials and automatic pruning of expired certificates | **Fixed** |
| NTP servers | `--ntp-server` (repeat) | `ntp1.example.com`, `ntp2.example.com` | Written to chrony. Use `-N` only if Ansible already manages chrony. Kerberos tolerates 5 minutes of clock skew | Edit `/etc/chrony.conf` |
| ID range | `--idstart`, `--idmax` | `1000000`, `1199999` | UID/GID pool for users and groups (200,000 IDs). Must not overlap local UIDs, other directories or existing CephFS file owners | First range **fixed**; more can be added |
| Default HBAC rule | `--no-hbac-allow` | set | Do not create `allow_all`: nobody logs in to IdM hosts until an HBAC rule allows it | Rules are editable |
| Home directories | `--mkhomedir` | set | PAM creates `/home/<user>` at first login on this server | Yes |
| Secret vaults (KRA) | `--setup-kra` | not now | Add later with `ipa-kra-install` if vaults are needed | Can be added |
| Unattended mode | `-U` | not used | Interactive mode prompts for both passwords, so they never appear in shell history or `ps` | – |

### 5.2 Management accounts and passwords

Generate each secret in the password manager. The last column is the only thing to write down here.

| # | Account or secret | Identity | Set by | Used for | Rules and notes | Stored as |
|---|---|---|---|---|---|---|
| 1 | **Directory Manager** password | `cn=Directory Manager`: LDAP super-user, bypasses all access controls, **not** a Kerberos principal | `ipa-server-install` prompt | `ipa-restore`, `ipa-ca-install`, `ipa-kra-install`, `ipa-server-certinstall`, `ldapmodify` on `cn=config`. It also encrypts `/root/cacert.p12` (root CA key backup) and `/root/ca-agent.p12` | 8 to **63** characters (longer breaks the CA installation). Replicas copy it at installation; a later change must be repeated on every server | Vault `ipadm_password`; PW manager "IdM / Directory Manager" |
| 2 | **`admin`** password | `admin@IDM.EXAMPLE.COM`, `uid=admin,cn=users,cn=accounts,dc=idm,dc=example,dc=com`, member of `admins` | `ipa-server-install` prompt | Full IdM administration: Web UI, `ipa` CLI, enrolling hosts, installing replicas | At least 8 characters. Break-glass account; subject to the password policy, so check its expiry (`ipa user-show admin --all`) | Vault `ipaadmin_password`; PW manager "IdM / admin" |
| 3 | Named administrators | e.g. `alice-adm@IDM.EXAMPLE.COM` in group `admins` | `ipa user-add` (day-1 settings) | Day-to-day administration, auditable per person | Personal; optional OTP second factor | Each admin's own password manager |
| 4 | Host one-time passwords | host entry, e.g. `k8s-w01.idm.example.com` | `ipa host-add FQDN --random` | Enrolling a client or replica without handing out admin credentials | Single use; invalid once the host is enrolled. Do not store | – |
| 5 | Application bind accounts | `uid=jupyterhub,cn=sysaccounts,cn=etc,dc=idm,dc=example,dc=com` | `ipa sysaccount-add jupyterhub --random` | LDAP binds by JupyterHub, Keycloak, Grafana and similar | One per application; read-only by default; rotate | Kubernetes Secret or external secret store |
| 6 | Backup encryption key | GPG key "IdM backup" on `ipa03` | `gpg --quick-generate-key` | `ipa-backup --gpg` encrypts with it; restores need key and passphrase | Keep an exported copy off the server, or the backups are unreadable after losing `ipa03` | PW manager "IdM / backup GPG" + offline key file |
| 7 | Off-site copy credential | root SSH key on `ipa03` for `backup01` | `ssh-keygen` | `rsync` of backups to the backup server | Restrict it on `backup01` to the backup directory | Server-local key |
| 8 | Local root / console access | `root` (or a local admin with sudo) on each server | OS installation | Login when IdM is down (Proxmox console) | Not managed by IdM | PW manager "ipa0X / root" |
| 9 | DNS update credential | PowerDNS account, API key or TSIG key | DNS team | Publishing the IdM records | Owned by the DNS team | DNS team |
| – | Kerberos master key | KDC database master key | generated | Encrypts the Kerberos keys stored in LDAP | Nothing to record (`--master-password` is deprecated) | – |

### 5.3 The same values as Ansible variables

Our Ansible repository uses the [ansible-freeipa](https://github.com/freeipa/ansible-freeipa) roles ([[freeipa-operations_en#7. Automating with Ansible|VI.E.10 automation]]). The variables mirror the options above; the two passwords live in an `ansible-vault` file:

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
