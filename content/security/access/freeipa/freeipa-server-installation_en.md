---
title: "VI.E.03 FreeIPA Server Installation on Rocky Linux 10"
aliases:
  - FreeIPA installation
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_server_installation_en
---

[[freeipa-server-installation_zh|VI.E.03 中文版]] · [[security/access/freeipa/index|VI.E.00 FreeIPA]] · [[identity-and-pki-overview_en|VI.A.01 Identity and PKI Overview]]

This note installs the **first** IdM server of our domain: external DNS, integrated self-signed root CA. It prepares the Rocky Linux 10 VM, opens the firewall, runs the installer with the values from the [[freeipa-overview-and-planning_en#5. Parameter sheet: settings and passwords|VI.E.01 parameter sheet]], verifies the result and applies the day-1 settings. Section 8 covers the other installation scenarios (integrated DNS, externally signed CA, CA-less, HSM, encrypted DNS). Publishing the DNS records the installer generates is in [[freeipa-dns-records_en|VI.E.02 DNS Records]]; further servers are in [[freeipa-replicas-and-topology_en|VI.E.04 Replicas and Topology]].

![VI.E.09 FreeIPA CA to Kubernetes workflow (A3). Band A phases 0–3 on the left show this note: decide the CA model, prepare the VM, install, verify](freeipa_ca_kubernetes_workflow_a3.svg)

## 1. Prepare the Rocky Linux 10 VM

Install IdM on a **clean** system: no pre-existing DNS, Kerberos, Apache or Directory Server configuration. The installer overwrites system files and keeps the originals in `/var/lib/ipa/sysrestore/` for uninstallation. Repeat this section for every IdM server with its own name and address; the example is `ipa01`.

**Proxmox:** CPU type `host` (or `x86-64-v3`), 2+ vCPU, 8 GB RAM with ballooning disabled, VirtIO disk and NIC, static IP. On cloud-init templates set `preserve_hostname: true` and `manage_etc_hosts: false`, so cloud-init does not rewrite the name.

### 1.1 Network, host name and `/etc/hosts`

```bash
# On ipa01, as an admin user with sudo
cat /etc/rocky-release                                   # Rocky Linux release 10.x
nmcli -t -f NAME,DEVICE connection show                  # connection name, e.g. ens18
sudo nmcli connection modify ens18 \
  ipv4.method manual ipv4.addresses 192.168.1.50/24 ipv4.gateway 192.168.1.1 \
  ipv4.dns "192.168.1.10 192.168.1.11" ipv4.dns-search idm.example.com
sudo nmcli connection up ens18
sudo hostnamectl set-hostname ipa01.idm.example.com
echo '192.168.1.50 ipa01.idm.example.com ipa01' | sudo tee -a /etc/hosts
sudo dnf -y update && sudo reboot                        # finish kernel updates before installing IdM
```

`/etc/hosts` must either contain no entry for the host, or look like this: the localhost lines first, then the real address with the FQDN **before** the short name, and the FQDN never on a `127.x` or `::1` line.

```text
127.0.0.1     localhost localhost.localdomain localhost4 localhost4.localdomain4
::1           localhost localhost.localdomain localhost6 localhost6.localdomain6
192.168.1.50  ipa01.idm.example.com ipa01
```

### 1.2 Base OS checklist

Run these after the A and PTR records exist ([[freeipa-dns-records_en#3. Host records: A and PTR|VI.E.02 DNS Records]]):

```bash
hostname                                  # ipa01.idm.example.com (never localhost)
hostname -f                               # ipa01.idm.example.com
getent ahosts ipa01.idm.example.com       # 192.168.1.50 only, no 127.x (includes /etc/hosts)
dig +short ipa01.idm.example.com A        # 192.168.1.50   (DNS itself: what clients see)
dig +short -x 192.168.1.50                # ipa01.idm.example.com.  (exactly one name)
sysctl net.ipv6.conf.all.disable_ipv6     # 0: the IPv6 stack must be enabled
grep -o 'ipv6.disable=1' /proc/cmdline    # must print nothing
getenforce                                # Enforcing (keep it)
update-crypto-policies --show             # DEFAULT (FUTURE is not supported by IdM)
cat /proc/sys/crypto/fips_enabled         # 1 only if you intend a FIPS deployment
umask                                     # 0022 for the installation
systemctl is-active fapolicyd             # if active, make sure Java/Tomcat are not blocked
chronyc tracking                          # "Leap status : Normal", small offset
timedatectl                               # "System clock synchronized: yes"
```

Why each item matters:

- **DNS, not just `/etc/hosts`.** `getent` can succeed from `/etc/hosts` alone, but clients (and Pods) only see DNS, so query DNS directly with `dig`. Forward and reverse must agree, with exactly one PTR per address.
- **IPv6** does not have to be configured on the network, but the kernel must have it enabled; otherwise the CLDAP plug-in fails to start.
- **umask** other than 0022 produces a warning, and continuing leaves some functions broken (for example, no replica can be installed from that server). Run `umask 0022` in the installing shell.
- **Time:** Kerberos rejects clocks more than five minutes apart from the KDC, and certificate checks fail on wrong clocks. The installer configures chronyd (section 2.2); IdM servers are NTP clients only.
- **FIPS** must be decided before installation (`fips=1` when installing the OS). In FIPS mode IdM uses only the AES-SHA2 Kerberos encryption types, and RADIUS authentication is not FIPS-compliant.

### 1.3 Packages

| Deployment | Command |
|---|---|
| Server without integrated DNS (ours) | `sudo dnf install ipa-server` |
| Server with integrated DNS | `sudo dnf install ipa-server ipa-server-dns` |
| Server that will have an AD trust | add `ipa-server-trust-ad samba-client` |
| Encrypted DNS (DoT) | add `ipa-server-encrypted-dns ipa-client-encrypted-dns` |
| Health checks (recommended everywhere) | add `ipa-healthcheck` |

```bash
sudo dnf -y install ipa-server ipa-healthcheck bind-utils
rpm -q ipa-server 389-ds-base
ipa-server-install --help | less        # options of the exact version installed
```

`ca-certificates` is a trust store, not a CA: installing it creates no authority ([[pki-and-x509-certificates_en#7. Trust store versus CA server|VI.A.04 trust store vs CA server]]).

## 2. Firewall

### 2.1 Ports

| Port | Service | Who connects |
|---|---|---|
| 443/tcp | HTTPS: Web UI, JSON-RPC API (`ipa` CLI), enrolment, certmonger, replica installation | Admins, clients, other servers |
| 80/tcp | OCSP and CRL only (signed data); everything else redirects to 443 | Anything that checks certificate revocation |
| 389/tcp | LDAP with StartTLS or GSSAPI encryption | SSSD, applications, replication |
| 636/tcp | LDAPS | Applications (JupyterHub, Keycloak), LDAP tools |
| 88/tcp+udp | Kerberos KDC | Clients, servers |
| 464/tcp+udp | Kerberos password change | Clients |
| 53/tcp+udp | DNS | Only with integrated DNS (not ours) |
| 853/tcp | DNS over TLS | Only with encrypted DNS |
| 8080, 8443/tcp | Internal Dogtag (pki-tomcat) | Keep **closed** |
| 749/tcp | Remote kadmin | Keep closed |

All IdM servers must reach each other on all of the above. Clients need **outbound** access only; enrolling them opens no inbound ports. The firewalld service `freeipa-4` contains `http https kerberos kpasswd ldap ldaps`. **`ipa-server-install` does not open the firewall itself.**

### 2.2 Open the ports to known networks only (on every IdM server)

Adding a service to a zone that has no interface or source bound to it has no effect, so first find the active zone. Then bind the trusted networks to a dedicated **source zone** and allow IdM there:

```bash
sudo firewall-cmd --get-active-zones                                       # interface zone, usually public
sudo firewall-cmd --info-service=freeipa-4                                 # http https kerberos kpasswd ldap ldaps
sudo firewall-cmd --permanent --new-zone=idm
sudo firewall-cmd --permanent --zone=idm --add-source=192.168.1.0/24       # servers, Kubernetes nodes, workstations
sudo firewall-cmd --permanent --zone=idm --add-source=10.8.0.0/24          # admin VPN
sudo firewall-cmd --permanent --zone=idm --add-service=freeipa-4
sudo firewall-cmd --permanent --zone=idm --add-service=ssh                 # source zones do not fall back to the interface zone
sudo firewall-cmd --reload
sudo firewall-cmd --zone=idm --list-all
```

The simpler alternative opens IdM to everyone who reaches the interface: `sudo firewall-cmd --permanent --zone=public --add-service=freeipa-4 && sudo firewall-cmd --reload`.

- **Pods:** Pod traffic usually leaves the cluster source-NATed to the node IP (CNI-dependent), so allow the **node** network, not the Pod CIDR ([[kubernetes-trust-freeipa-ca_en#6. Network path from a Pod to FreeIPA|VI.F.01 network path from a Pod]]).
- **Running servers:** reloading firewalld can briefly interrupt connections. On a production server make runtime changes, then `sudo firewall-cmd --runtime-to-permanent`.

### 2.3 Check from a client

```bash
for p in 80 443 389 636 88 464; do
  timeout 2 bash -c "</dev/tcp/ipa01.idm.example.com/$p" && echo "$p open" || echo "$p CLOSED"
done
sudo nmap -sU -p 88,464 ipa01.idm.example.com      # UDP (or simply test with kinit)
```

During a replica installation `ipa-replica-conncheck` tests the server-to-server ports in both directions.

## 3. Install the first server

Prerequisites: section 1 done, A and PTR for `ipa01` published, firewall open, secrets generated ([[freeipa-overview-and-planning_en#5.2 Management accounts and passwords|VI.E.01 parameter sheet 5.2]]).

```bash
# On ipa01
umask 0022
sudo ipa-server-install \
  --hostname=ipa01.idm.example.com \
  --ip-address=192.168.1.50 \
  --domain=idm.example.com \
  --realm=IDM.EXAMPLE.COM \
  --ca-subject="CN=IDM.EXAMPLE.COM Root CA,O=IDM.EXAMPLE.COM" \
  --subject-base="O=IDM.EXAMPLE.COM" \
  --ca-signing-algorithm=SHA256withRSA \
  --ntp-server=ntp1.example.com \
  --ntp-server=ntp2.example.com \
  --idstart=1000000 \
  --idmax=1199999 \
  --no-hbac-allow \
  --mkhomedir
```

| Argument | Meaning |
|---|---|
| `--hostname` | FQDN of this server; must match forward and reverse DNS. Cannot change later |
| `--ip-address` | Already configured on the NIC; must match the A/PTR records |
| `--domain` / `--realm` | IdM DNS domain (lowercase) and Kerberos realm (uppercase). Cannot change later |
| `--ca-subject`, `--subject-base`, `--ca-signing-algorithm` | The root CA's name, the suffix of every issued subject, and the CA signature. Fixed for this CA |
| `--ntp-server` | chrony sources (repeat the option). `--ntp-pool=…` for a pool; `-N`/`--no-ntp` only if time is managed elsewhere. Without NTP options the installer looks for `_ntp._udp` SRV records |
| `--idstart` / `--idmax` | First UID/GID range |
| `--no-hbac-allow` | No `allow_all` rule: access is denied until rules allow it (section 5) |
| `--mkhomedir` | Create home directories at first login on the server itself |
| (no `--setup-dns`) | Integrated BIND is not installed; DNS stays external |
| (no `--external-ca`, no `--*-cert-file`) | Integrated, self-signed root CA |

Answers to the prompts:

```text
Do you want to configure integrated DNS (BIND)? [no]: no        <- DNS stays external
Directory Manager password:                                     <- parameter sheet row 1 (8-63 characters), twice
IPA admin password:                                             <- parameter sheet row 2, twice
(summary of all values)
Continue to configure the system with these values? [no]: yes
```

Interactive mode keeps both passwords out of shell history and the process list. The installation takes 10–20 minutes, logs to `/var/log/ipaserver-install.log`, and ends with:

```text
Please add records in this file to your DNS system: /tmp/ipa.system.records.XXXXXXXX.db
```

**The installation is not finished until those records are published** ([[freeipa-dns-records_en#5. System records: SRV, TXT and ipa-ca|VI.E.02 DNS Records]]).

What happens inside:

1. 389 Directory Server (LDAP) and the Kerberos KDC are configured for realm `IDM.EXAMPLE.COM`.
2. **Dogtag generates the CA key pair inside its NSS database.** It is the one secret everything depends on: never exported as a loose file, never copied to Kubernetes.
3. Dogtag self-signs the CA certificate, published as `/etc/ipa/ca.crt`.
4. The CA issues the certificates FreeIPA itself uses: Apache HTTPS, LDAP, KDC PKINIT, the Dogtag subsystem certificates and the RA agent certificate. certmonger tracks and renews them. No manual `openssl` root generation is needed.
5. Because DNS is external, the installer writes the SRV/TXT/`ipa-ca` records to a file instead of publishing them.

## 4. What the installer created

| Item | Location / name |
|---|---|
| CA certificate (public) | `/etc/ipa/ca.crt` (mode 0644); also added to the system trust store |
| CA private key | Dogtag NSS database `/etc/pki/pki-tomcat/alias/`; a backup copy in `/root/cacert.p12`, encrypted with the Directory Manager password |
| IdM client configuration of the server itself | `/etc/ipa/default.conf`, `/etc/krb5.conf`, `/etc/sssd/sssd.conf` |
| Directory Server instance | `/etc/dirsrv/slapd-IDM-EXAMPLE-COM/` (config, NSS DB), `/var/lib/dirsrv/slapd-IDM-EXAMPLE-COM/` (data) |
| Dogtag instance | `/var/lib/pki/pki-tomcat/`, `/etc/pki/pki-tomcat/` |
| RA agent certificate (IdM framework → CA) | `/var/lib/ipa/ra-agent.pem` |
| Web server certificate | `/var/lib/ipa/certs/httpd.crt` |
| KDC certificate | `/var/kerberos/krb5kdc/kdc.crt` |
| Original system files | `/var/lib/ipa/sysrestore/` |
| Users and groups | `admin`; groups `admins`, `ipausers`, `editors`, `trust admins` |
| Policies | HBAC rule `allow_systemd-user` (and `allow_all` unless `--no-hbac-allow`); global password policy; CA ACL `hosts_services_caIPAserviceCert` |
| Special roles | `ipa01` is the **CA renewal server** and the **CRL publisher** |

The root certificate is self-signed `CN=IDM.EXAMPLE.COM Root CA,O=IDM.EXAMPLE.COM`, RSA 3072, SHA256withRSA, valid 20 years. The server certificates it issued are valid about two years and renewed by certmonger 28 days before expiry. Everything about the CA is in [[freeipa-certificate-authority_en|VI.E.08 Certificate Authority]].

## 5. Verify

```bash
kinit admin
klist                                                   # krbtgt/IDM.EXAMPLE.COM@IDM.EXAMPLE.COM
ipa ping                                                # framework reachable
sudo ipactl status                                      # every service RUNNING
ipa server-role-find --status=enabled                   # CA server on ipa01
ipa config-show | grep -i 'renewal'                     # IPA CA renewal master: ipa01.idm.example.com
sudo getcert list | grep -E 'status:|subject:|expires:' # every request in MONITORING
openssl x509 -in /etc/ipa/ca.crt -noout -subject -issuer -dates -fingerprint -sha256
curl -sS --cacert /etc/ipa/ca.crt -o /dev/null -w '%{http_code}\n' https://ipa01.idm.example.com/ipa/ui/   # 200
sudo ipa-healthcheck --failures-only --output-type human   # clean once the DNS records are published
```

The subject and issuer of the CA certificate must be identical (a self-signed root), with `CA:TRUE` and `Certificate Sign, CRL Sign`. Record its fingerprint; it is public and lets everyone verify their copy:

```text
Root CA SHA-256 fingerprint: <AA:BB:CC:...>   (from openssl x509 ... -fingerprint -sha256)
```

A stricter TLS test of the Web UI endpoint (name and chain) is shown in [[tls-handshake-and-verification_en#5.1 openssl s_client|VI.B.01 TLS: openssl s_client]].

## 6. Day-1 settings

Run once on any server; they replicate everywhere.

```bash
kinit admin

# 1. Password policy first: an expiry date is computed when a password is set
ipa pwpolicy-mod --minlength=12 --minclasses=3 --history=5 --maxlife=365 \
  --maxfail=6 --failinterval=60 --lockouttime=600

# 2. A named administrator; keep "admin" for break-glass use (long password stored offline)
ipa user-add alice-adm --first=Alice --last=Admin --password
ipa group-add-member admins --users=alice-adm

# 3. HBAC: we installed with --no-hbac-allow, so allow admins explicitly
ipa hbacrule-add allow_admins --hostcat=all --servicecat=all --desc="Admins may log in everywhere"
ipa hbacrule-add-user allow_admins --groups=admins
ipa hbactest --user=alice-adm --host=ipa01.idm.example.com --service=sshd   # Access granted: True

# 4. sudo for admins on every enrolled host
ipa sudorule-add admins_all --hostcat=all --cmdcat=all --runasusercat=all --runasgroupcat=all
ipa sudorule-add-user admins_all --groups=admins
```

And on **each** server: `sudo systemctl enable --now ipa-healthcheck.timer` (daily at 04:00, results in `/var/log/ipa/healthcheck/`).

> [!tip] Several values for one option
> The `ipa` command does not split commas: `--users=alice,bob` looks for a user called "alice,bob". Repeat the option (`--users=alice --users=bob`) or let bash expand braces (`--users={alice,bob}`).

Further hardening, each in its own note: restrict anonymous LDAP once no legacy client needs it ([[freeipa-ldap-and-kerberos_en|VI.E.07 LDAP]]), require two-factor authentication for admins ([[freeipa-users-groups-and-policy_en|VI.E.06 access policy]]), and add replicas with the CA role and backups **before** putting users on the system ([[freeipa-replicas-and-topology_en|VI.E.04 replicas]], [[freeipa-operations_en|VI.E.10 backups]]).

## 7. When the installation fails

```bash
sudo less /var/log/ipaserver-install.log             # search for the first "ERROR" or "CRITICAL"
sudo ls /var/log/pki/                                # pki-ca-spawn.*.log for CA failures
sudo less /var/log/pki/pki-tomcat/ca/debug.*.log
```

A failed run leaves files behind, and the next attempt reports `IPA server is already configured on this system`. Clean up, fix the cause and retry:

```bash
sudo ipa-server-install --uninstall
```

If repeated attempts fail, reinstall the OS: failed installations may have changed system files in ways uninstall cannot reverse. Common root causes (host name resolving to `127.x`, IPv6 disabled, wrong umask, proxy variables) are in [[freeipa-operations_en#8. Troubleshooting|VI.E.10 Operations: troubleshooting]].

## 8. Other installation scenarios

Our domain uses external DNS and a self-signed root CA. The alternatives, for reference:

| Scenario | Key options | Use it when |
|---|---|---|
| Integrated DNS + integrated CA | `--setup-dns --forwarder=… --auto-reverse` | You own a delegated subdomain for IdM |
| Unattended installation | `--unattended --ds-password --admin-password …` | Automation; prefer Ansible with vault-encrypted passwords |
| Integrated CA signed by an external CA | `--external-ca` (two runs) | An organisational PKI must be the root |
| CA-less | `--http-cert-file --dirsrv-cert-file --ca-cert-file --no-pkinit` | Certificates come from elsewhere; IdM cannot issue certificates |
| CA keys on an HSM | `--token-name --token-library-path` | Hardware protection of the CA keys |
| Encrypted DNS | `--setup-dns --dns-over-tls …` | DNS over TLS with integrated DNS |

### 8.1 Integrated DNS

```bash
sudo dnf -y install ipa-server ipa-server-dns ipa-healthcheck
sudo firewall-cmd --permanent --add-service={freeipa-4,dns} && sudo firewall-cmd --reload
umask 0022
sudo ipa-server-install --setup-dns --forwarder=192.168.1.10 --auto-reverse
```

The interactive prompts, in order:

```text
Do you want to configure integrated DNS (BIND)? [no]: yes
Server host name [ipa01.idm.example.com]:
Please confirm the domain name [idm.example.com]:
Please provide a realm name [IDM.EXAMPLE.COM]:
Directory Manager password:            <- LDAP superuser (cn=Directory Manager)
IPA admin password:                    <- the "admin" IdM account
Do you want to configure DNS forwarders? [yes]:
Do you want to search for missing reverse zones? [yes]:
Do you want to create reverse zone for IP 192.168.1.50 [yes]:
NetBIOS domain name [IDM]:
Do you want to configure chrony with NTP server or pool address? [no]:
Continue to configure the system with these values? [no]: yes
```

Afterwards delegate the zone in its parent and publish the NTP source; both, plus the forwarder checks and DNSSEC options, are in [[freeipa-dns-records_en#9. Integrated DNS|VI.E.02 DNS Records: integrated DNS]].

DNS-related installer options: `--forwarder` / `--auto-forwarders` / `--no-forwarders`, `--forward-policy=only` (never fall back to root servers), `--reverse-zone` / `--auto-reverse` / `--no-reverse`, `--zonemgr`, `--allow-zone-overlap` (the zone already resolves elsewhere, e.g. during a migration), `--no-dnssec-validation` (forwarders without DNSSEC), `--no-dns-sshfp`.

### 8.2 Unattended installation

The minimum non-interactive options are `--realm`, `--ds-password`, `--admin-password` and `--unattended`. Passwords on the command line are visible in the process list while the installer runs, so do this only on a fresh, single-admin VM, or use the Ansible role with vault-encrypted passwords ([[freeipa-operations_en#7. Automating with Ansible|VI.E.10 automation]]).

```bash
umask 0022
read -rsp 'Directory Manager password: ' DM_PW; echo
read -rsp 'admin password: ' ADMIN_PW; echo
sudo ipa-server-install --unattended \
  --hostname=ipa01.idm.example.com --domain=idm.example.com --realm=IDM.EXAMPLE.COM \
  --ds-password="$DM_PW" --admin-password="$ADMIN_PW" \
  --ntp-server=ntp1.example.com --mkhomedir
unset DM_PW ADMIN_PW
```

### 8.3 Integrated CA signed by an external CA

The IdM CA becomes a **subordinate CA** that still holds its own key and issues every IdM certificate. Its certificate must be renewed with the parent CA by hand before it expires ([[freeipa-certificate-authority_en#11. The CA certificate's own life cycle|VI.E.08 CA life cycle]]).

```bash
# Step 1: generate the CSR
sudo ipa-server-install --external-ca
#   Microsoft AD CS as the parent:
#   sudo ipa-server-install --external-ca --external-ca-type=ms-cs [--external-ca-profile=SubCA-template-name]
```

The installer stops after writing **`/root/ipa.csr`**. Have the parent CA sign it with a subordinate-CA profile (`CA:TRUE`, key usage `keyCertSign, cRLSign`), retrieve the issued certificate **and the full chain of the parent CA** in PEM, then resume with `--external-cert-file` repeated once per file:

```bash
# Step 2: resume with the signed IdM CA certificate and the parent chain
sudo ipa-server-install \
  --external-cert-file=/root/ipa-ca-signed.pem \
  --external-cert-file=/root/parent-ca-chain.pem
```

Never give the parent CA's private key to IdM. If step 1 fails with `CRITICAL failed to configure ca instance … pkispawn … returned non-zero exit status 1`, `*_proxy` environment variables are the usual cause:

```bash
for i in ftp http https; do unset ${i}_proxy; done
sudo pkidestroy -s CA -i pki-tomcat
sudo rm -rf /var/log/pki/pki-tomcat /etc/sysconfig/pki-tomcat /etc/sysconfig/pki/tomcat/pki-tomcat \
            /var/lib/pki/pki-tomcat /etc/pki/pki-tomcat /root/ipa.csr
sudo ipa-server-install --uninstall
# then start again with --external-ca
```

### 8.4 CA-less installation

No Dogtag is installed. You supply the HTTP and LDAP server certificates (and optionally the KDC PKINIT certificate) from another CA, and **you renew them yourself**: certmonger does not track them, and IdM cannot issue certificates to hosts or workloads. There is **no** `--no-ca` option; the mode is selected by the certificate options:

| You must provide | Options |
|---|---|
| LDAP server certificate and private key | `--dirsrv-cert-file` (repeatable), `--dirsrv-pin` |
| Apache server certificate and private key | `--http-cert-file` (repeatable), `--http-pin` |
| CA chain of the issuer, if not already in those files | `--ca-cert-file` |
| KDC PKINIT certificate, **or** no PKINIT | `--pkinit-cert-file` + `--pkinit-pin`, **or** `--no-pkinit` (without one of them the install is rejected) |

Accepted formats: PEM (concatenated objects allowed), DER, PKCS#7 chains, PKCS#8 keys, PKCS#12. The certificates must chain to a real CA; self-signed server certificates are rejected.

```bash
sudo ipa-server-install \
  --hostname=ipa01.idm.example.com --domain=idm.example.com --realm=IDM.EXAMPLE.COM \
  --http-cert-file=/root/ipa01-http.p12 \
  --dirsrv-cert-file=/root/ipa01-ldap.p12 \
  --ca-cert-file=/root/org-ca-chain.pem \
  --no-pkinit
#   The installer prompts for the PKCS#12 PINs when --http-pin/--dirsrv-pin are omitted.
```

The HTTP certificate needs SAN `DNS:ipa01.idm.example.com`. An IdM CA can still be added later with `ipa-ca-install` (then run `ipa-certupdate` on every host).

### 8.5 CA keys on a hardware security module

Documented HSMs are **nCipher nShield Connect XC** and **Thales Luna Network HSM 7**. Install and configure the vendor client first:

```bash
sudo ipa-server-install -r IDM.EXAMPLE.COM -N \
  --random-serial-numbers \
  --token-name=HSM-TOKEN \
  --token-library-path=/opt/nfast/toolkits/pkcs11/libcknfast.so
#   prompts for the passwords and the token password; add --setup-kra to put the KRA keys on the HSM too
sudo certutil -L -d /etc/pki/pki-tomcat/alias -h HSM-TOKEN    # keys listed with the token prefix
```

Replicas reach the same keys over the HSM's network. Uninstalling IdM does **not** wipe keys from the HSM, and an existing CA cannot be migrated onto an HSM.

### 8.6 Encrypted DNS (DNS over TLS)

With integrated DNS, BIND can receive DNS over TLS on the servers, and `unbound` acts as a local caching resolver on clients.

| Policy | Behaviour |
|---|---|
| `--dns-policy=relaxed` (default) | DoT when available, fall back to plain DNS; clients and replicas detect DoT servers automatically |
| `--dns-policy=enforced` | DoT only. Clients and replicas must trust the server's DoT certificate **before** they are installed |

```bash
sudo dnf install ipa-server ipa-server-dns ipa-server-encrypted-dns ipa-client-encrypted-dns
sudo firewall-cmd --permanent --add-service=dns-over-tls && sudo firewall-cmd --reload
sudo ipa-server-install --setup-dns --dns-over-tls \
  --dot-forwarder="192.168.1.10#dns.example.com" \
  --auto-reverse --domain=idm.example.com --realm=IDM.EXAMPLE.COM --hostname=ipa01.idm.example.com
# Existing DNS server: sudo ipa-dns-install --dns-over-tls --dot-forwarder=…
```

Without `--dns-over-tls-cert`/`--dns-over-tls-key`, the IdM CA issues the DoT certificate. Debug with `unbound-control verbosity 3` and `journalctl -u unbound -f`.

### 8.7 Other installer options

| Options | Purpose |
|---|---|
| `--setup-kra` | Install the Key Recovery Authority (vaults) immediately |
| `--setup-adtrust`, `--netbios-name`, `--rid-base`, `--secondary-rid-base`, `--enable-compat` | Prepare an Active Directory trust |
| `--subid` | SSSD as source of subordinate IDs (rootless Podman) |
| `--no-ssh`, `--no-sshd`, `--ssh-trust-dns` | Change the OpenSSH integration (the defaults, GSSAPI and SSH keys from IdM, are what we want) |
| `--no-ui-redirect` | Do not redirect `/` to the Web UI |
| `--pki-config-override=file.ini`, `--dirsrv-config-file=file.ldif` | Custom Dogtag / 389-ds settings at install time |
| `--no-host-dns`, `--skip-mem-check` | Skip the host-name DNS check / the RAM check (fix DNS and RAM instead) |
| `-P`, `--master-password` | Kerberos master password: deprecated, generated automatically |
| `--ignore-topology-disconnect`, `--ignore-last-of-role` | Safety overrides for uninstalling: emergencies only |
| `-d` | Debug logging |
