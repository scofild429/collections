---
title: "VI-E-04 Replica Topology"
aliases:
  - IdM replicas
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_replicas_and_topology_en
---

[[freeipa-replicas-and-topology_zh|VI-E-04 中文版]] · [[security/freeipa/index|VI-E FreeIPA]] · [[identity-and-pki-overview_en|VI-A-01 Identity and PKI Overview]]

A **replica** is a full IdM server with its own copy of the LDAP database. Replicas keep things running when a server fails, share the work, and keep a copy of the CA keys in case a server is lost. Think of branch offices that each keep a full copy of the records.

This page adds `ipa02` and `ipa03` to the first server, connects them, and removes or replaces servers. Every new server is prepared like the first one ([[freeipa-server-installation_en#1. Prepare the Rocky Linux 10 VM|VI-E-03 Server Installation §1–2]]); *client* machines only need to join ([[freeipa-client-enrollment_en|VI-E-05 Client Enrollment]]).

```mermaid
flowchart LR
    ipa01["ipa01 · 192.168.1.50<br/>CA renewal server · CRL publisher"]
    ipa02["ipa02 · 192.168.1.51<br/>CA"]
    ipa03["ipa03 · 192.168.1.52<br/>CA · backups"]
    ipa01 <-- "domain + ca" --> ipa02
    ipa02 <-- "domain + ca" --> ipa03
    ipa01 <-- "domain + ca<br/>(added by hand)" --> ipa03
```

## 1. What replicates and what does not

| Copied automatically (LDAP multi-supplier replication) | Per server: repeat on every new server |
|---|---|
| Users, groups, hosts, host groups, services and their Kerberos keys | OS updates, firewall, chrony, `/etc/hosts`, Proxmox settings |
| HBAC and sudo rules, password and ticket policies, RBAC roles, ID views, automount | External DNS: A/PTR, then SRV/TXT/`ipa-ca` ([[freeipa-dns-records_en\|VI-E-02 DNS Records]]) |
| Global settings (`ipa config-mod`), certificate profiles, CA ACLs | `ipa-healthcheck.timer`, monitoring, backup timers (backup machine only) |
| Certificates, requests and CRL data between CA servers (`ca` suffix) | Directory Server `cn=config` changes (anonymous-access limits, audit log) and any later Directory Manager password change |
| The CA keys: copied to a new CA replica while it's installed | The CA renewal server and CRL publisher roles: exactly one server each |
| | Password-lockout counters (kept per server) |
| | Links between servers beyond the first: add them yourself (section 6) |

## 2. Rules

- Every new server runs the **same or a newer** FreeIPA version than the existing ones.
- Install **one replica at a time**.
- Give **every** server the CA role (`--setup-ca`), so the CA keys survive losing any one server.
- Connect each server to at least two others and at most four.
- **FIPS:** a Rocky 10 replica in FIPS mode can't join a realm whose Kerberos master key is still based on SHA-1 (realms first created on RHEL/Rocky 8.6 or earlier). A realm created on Rocky 10 isn't affected.

## 3. Authorising the installation

| Method | When | How |
|---|---|---|
| `ipaservers` host group | Scripts, or someone without the admin password runs the install | Join the machine as a client (or `ipa host-add … --random`), then `ipa hostgroup-add-member ipaservers --hosts=ipa02.idm.example.com`; `ipa-replica-install` then logs in with the machine's keytab |
| Admin password | By hand | `kinit admin` on the joined client, or let `ipa-replica-install` ask |

Being in `ipaservers` gives nearly admin-level rights: only keep servers in that group.

## 4. Install a replica (ipa02)

1. Prepare the VM as `ipa02.idm.example.com` / `192.168.1.51`, publish its A and PTR records, and open its firewall ([[freeipa-server-installation_en|VI-E-03 Server Installation §1–2]], [[freeipa-dns-records_en#3. Host records: A and PTR|VI-E-02 DNS §3]]).
2. Join it as a client, then promote it to a server:

```bash
# On ipa02
sudo dnf -y install ipa-server ipa-healthcheck bind-utils

# Enrol (prompts for an authorised user, e.g. alice-adm). NTP is set here:
# it cannot be changed during the promotion step.
sudo ipa-client-install --domain=idm.example.com --realm=IDM.EXAMPLE.COM \
  --ntp-server=ntp1.example.com --ntp-server=ntp2.example.com --mkhomedir

# Promote to a replica with a copy of the CA (prompts for admin credentials)
umask 0022
sudo ipa-replica-install --setup-ca
```

The installer first runs `ipa-replica-conncheck` (all server ports, in both directions) and logs to `/var/log/ipareplica-install.log`. It doesn't ask for the Directory Manager password: the replica copies it.

3. Finish:

```bash
# Republish DNS: the SRV records now list ipa02, ipa-ca gains 192.168.1.51
kinit admin
ipa dns-update-system-records --dry-run

# Per-server items from section 1, on ipa02
sudo systemctl enable --now ipa-healthcheck.timer

# Check replication
ipa server-role-find --status=enabled                 # ipa02: CA server enabled
ipa topologysegment-find domain                       # ipa01 <-> ipa02
ipa topologysegment-find ca
ipa user-add repltest --first=Repl --last=Test        # on ipa02 ...
ipa user-show repltest                                # ... on ipa01, a few seconds later
ipa user-del repltest
sudo ipa-healthcheck --source ipahealthcheck.ds.replication --output-type human
```

Publishing the records is in [[freeipa-dns-records_en#6. Publishing with PowerDNS (pdnsutil)|VI-E-02 DNS Records §6]].

**One-step option:** on a machine that hasn't joined, use the one-time password from `ipa host-add ipa02.idm.example.com --random` (after adding the machine to `ipaservers`): `sudo ipa-replica-install --password='ONE-TIME-PASSWORD' --setup-ca`.

### 4.1 Replica variants

| Variant | Command |
|---|---|
| External DNS + CA (ours) | `ipa-replica-install --setup-ca`, then republish the DNS records |
| Integrated DNS + CA | `ipa-replica-install --setup-dns --forwarder=… --setup-ca`, then add the NS delegation in the parent zone |
| No CA on this replica | `ipa-replica-install` (certificate requests are passed on to CA servers) |
| CA-less domain | `ipa-replica-install --dirsrv-cert-file … --dirsrv-pin … --http-cert-file … --http-pin … --no-pkinit` (no `--ca-cert-file`) |
| Add the KRA too | `--setup-kra`, or later `ipa-kra-install` |
| Hidden replica | `ipa-replica-install --hidden-replica …`: no SRV records, so clients don't find it (for example a server used only for backups) |
| Add the CA later to an existing replica | `sudo ipa-ca-install` |

A replica's CA is a copy of the existing CA: `--setup-ca` clones it.

## 5. How clients learn about a new server

Clients that joined **without** `--server` find servers through the SRV records in DNS, so they start using `ipa02` as soon as the DNS records are republished. Clients tied to a fixed list with `--server` keep that list (`ipa_server` in `/etc/sssd/sssd.conf`, `kdc` lines in `/etc/krb5.conf`) and have to be edited by hand. Avoid fixed lists.

## 6. The third server and the topology

Install `ipa03` the same way, from any server. A new replica gets one link, to the server it was installed from, so add the missing side of the triangle for **both** parts of the data (suffixes):

```bash
ipa topologysegment-add domain ipa01-to-ipa03 --leftnode=ipa01.idm.example.com --rightnode=ipa03.idm.example.com
ipa topologysegment-add ca     ipa01-to-ipa03 --leftnode=ipa01.idm.example.com --rightnode=ipa03.idm.example.com
ipa topologysuffix-verify domain
ipa topologysuffix-verify ca
```

Looking at and changing how servers are linked (the topology):

```bash
ipa topologysuffix-find                         # domain and ca
ipa topologysegment-find domain
ipa topologysegment-find ca
ipa topologysuffix-verify domain                # connectivity and agreement-count warnings
ipa topologysegment-del domain ipa01-to-ipa03
ipa-replica-manage list -v ipa01.idm.example.com     # agreement status and last update (on a server)
```

- Links (segments) work both ways, and the `domain` and `ca` link maps are separate. Every CA server needs `ca` links to other CA servers.
- IdM refuses to delete a link if that would cut a server off.
- Hide or show a replica (move the CA renewal role away first):

```bash
ipa server-state ipa03.idm.example.com --state=hidden
ipa server-state ipa03.idm.example.com --state=enabled
```

## 7. Remove or replace a server

1. Make sure it isn't the **last** CA, DNS or KRA server: `ipa server-role-find --role='CA server'` (likewise `'DNS server'`, `'KRA server'`).
2. If it's the **CA renewal server** or **CRL publisher**, move those roles first ([[freeipa-certificate-authority_en#4. The CA renewal server and the CRL publisher|VI-E-08 Certificate Authority §4]]).
3. Make sure another server has a **DNA range** for new UIDs (`ipa-replica-manage dnarange-show`; creating a test user on another server gives it one).
4. From another server: `ipa server-del ipa01.idm.example.com`. This removes the `domain` and `ca` links and the server's entries.
5. On the removed machine: `sudo ipa-server-install --uninstall`.
6. DNS: republish the system records and delete the machine's A and PTR records ([[freeipa-dns-records_en|VI-E-02 DNS Records]]); with integrated DNS, also remove its NS records and the parent delegation.
7. If needed, clean up leftover copying records: `ipa-replica-manage list-ruv`, then `ipa-replica-manage clean-dangling-ruv`.

To **rename** a server, install a new replica under the new name and remove the old one. `--ignore-topology-disconnect` and `--ignore-last-of-role` skip the safety checks of `server-del`/uninstall: only in emergencies.
