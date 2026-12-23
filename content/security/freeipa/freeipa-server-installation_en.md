---
title: "VI-E-03 Server Installation"
aliases:
  - FreeIPA installation
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_server_installation_en
---

[[freeipa-server-installation_zh|VI-E-03 中文版]] · [[security/freeipa/index|VI-E FreeIPA]] · [[identity-and-pki-overview_en|VI-A-01 Identity and PKI Overview]]

This page installs the **first** IdM server of our domain, using a separate DNS server and IdM's own built-in root CA, which signs its own certificate. It prepares the Rocky Linux 10 VM, opens the firewall, runs the installer with the values from the [[freeipa-overview-and-planning_en#5. Parameter sheet: settings and passwords|VI-E-01 parameter sheet]], checks the result and applies the first-day settings.

Section 8 covers the other ways to install (built-in DNS, a CA signed by an outside CA, no CA, keys on an HSM, encrypted DNS). Publishing the DNS records the installer generates is in [[freeipa-dns-records_en|VI-E-02 DNS Records]]; more servers are in [[freeipa-replicas-and-topology_en|VI-E-04 Replicas and Topology]].

![VI-E-09 FreeIPA CA to Kubernetes workflow (A3). Band A phases 0–3 on the left show this note: decide the CA model, prepare the VM, install, verify](freeipa_ca_kubernetes_workflow_a3.svg)

## 1. Prepare the Rocky Linux 10 VM

Install IdM on a **fresh** system: no existing DNS, Kerberos, Apache or Directory Server settings. The installer overwrites system files and keeps the originals in `/var/lib/ipa/sysrestore/` for uninstalling. Repeat this section for every IdM server with its own name and address; the example is `ipa01`.

**Proxmox:** CPU type `host` (or `x86-64-v3`), 2+ vCPU, 8 GB RAM with ballooning switched off, VirtIO disk and network card, fixed IP. On cloud-init templates set `preserve_hostname: true` and `manage_etc_hosts: false`, so cloud-init doesn't rewrite the name.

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

`/etc/hosts` must either have no entry for the machine, or look like this: the localhost lines first, then the real address with the full name **before** the short name, and the full name never on a `127.x` or `::1` line.

```text
127.0.0.1     localhost localhost.localdomain localhost4 localhost4.localdomain4
::1           localhost localhost.localdomain localhost6 localhost6.localdomain6
192.168.1.50  ipa01.idm.example.com ipa01
```

### 1.2 Base OS checklist

Run these after the A and PTR records exist ([[freeipa-dns-records_en#3. Host records: A and PTR|VI-E-02 DNS Records]]):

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

- **DNS, not just `/etc/hosts`.** `getent` can work from `/etc/hosts` alone, but clients (and Pods) only see DNS, so ask DNS directly with `dig`. Name-to-address and address-to-name must agree, with exactly one PTR per address.
- **IPv6** doesn't have to be set up on the network, but it must be switched on in the kernel; otherwise the CLDAP plug-in won't start.
- A **umask** other than 0022 gives a warning, and carrying on leaves some things broken (for example, no replica can be installed from that server). Run `umask 0022` in the shell you install from.
- **Time:** Kerberos refuses clocks more than five minutes off from the KDC, and certificate checks fail on wrong clocks. The installer sets up chronyd (section 3); IdM servers only get their time from elsewhere, they don't serve it.
- **FIPS** must be decided before installing (`fips=1` when installing the OS). In FIPS mode IdM only uses the AES-SHA2 Kerberos encryption types, and RADIUS login doesn't meet FIPS.

### 1.3 Packages

| Setup | Command |
|---|---|
| Server without built-in DNS (ours) | `sudo dnf install ipa-server` |
| Server with built-in DNS | `sudo dnf install ipa-server ipa-server-dns` |
| Server that will have an AD trust | add `ipa-server-trust-ad samba-client` |
| Encrypted DNS (DoT) | add `ipa-server-encrypted-dns ipa-client-encrypted-dns` |
| Health checks (recommended everywhere) | add `ipa-healthcheck` |

```bash
sudo dnf -y install ipa-server ipa-healthcheck bind-utils
rpm -q ipa-server 389-ds-base
ipa-server-install --help | less        # options of the exact version installed
```

`ca-certificates` is a list of trusted CAs, not a CA: installing it creates no issuer ([[pki-and-x509-certificates_en#7. Trust store versus CA server|VI-A-04 trust store vs CA server]]).

## 2. Firewall

### 2.1 Ports

| Port | Service | Who connects |
|---|---|---|
| 443/tcp | HTTPS: web page, JSON-RPC API (`ipa` command), joining, certmonger, installing replicas | Admins, clients, other servers |
| 80/tcp | Only OCSP and CRL (signed data); everything else is sent on to 443 | Anything that checks whether certificates were cancelled |
| 389/tcp | LDAP with StartTLS or GSSAPI encryption | SSSD, applications, copying between servers |
| 636/tcp | LDAPS | Applications (JupyterHub, Keycloak), LDAP tools |
| 88/tcp+udp | Kerberos KDC | Clients, servers |
| 464/tcp+udp | Kerberos password change | Clients |
| 53/tcp+udp | DNS | Only with built-in DNS (not ours) |
| 853/tcp | DNS over TLS | Only with encrypted DNS |
| 8080, 8443/tcp | Internal Dogtag (pki-tomcat) | Keep **closed** |
| 749/tcp | Remote kadmin | Keep closed |

All IdM servers must reach each other on all of the above. Clients only need to connect **out**; joining them opens no incoming ports. The firewalld service `freeipa-4` contains `http https kerberos kpasswd ldap ldaps`. **`ipa-server-install` doesn't open the firewall itself.**

### 2.2 Open the ports to known networks only (on every IdM server)

Adding a service to a zone that has no network card or source attached does nothing, so first find the active zone. Then attach the trusted networks to their own **source zone** and allow IdM there:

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

The simpler option opens IdM to everyone who can reach the network card: `sudo firewall-cmd --permanent --zone=public --add-service=freeipa-4 && sudo firewall-cmd --reload`.

- **Pods:** Pod traffic usually leaves the cluster with the node's IP as its sender address (this depends on the CNI), so allow the **node** network, not the Pod range ([[kubernetes-trust-freeipa-ca_en#6. Network path from a Pod to FreeIPA|VI-F-01 network path from a Pod]]).
- **Servers already in use:** reloading firewalld can briefly drop connections. On a live server make the changes for the running system first, then `sudo firewall-cmd --runtime-to-permanent`.

### 2.3 Check from a client

```bash
for p in 80 443 389 636 88 464; do
  timeout 2 bash -c "</dev/tcp/ipa01.idm.example.com/$p" && echo "$p open" || echo "$p CLOSED"
done
sudo nmap -sU -p 88,464 ipa01.idm.example.com      # UDP (or simply test with kinit)
```

While a replica is being installed, `ipa-replica-conncheck` tests the ports between servers in both directions.

## 3. Install the first server

Before you start: section 1 done, A and PTR for `ipa01` published, firewall open, passwords made ([[freeipa-overview-and-planning_en#5.2 Management accounts and passwords|VI-E-01 parameter sheet 5.2]]).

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
| `--hostname` | Full name of this server; must match DNS both ways. Can't be changed later |
| `--ip-address` | Already set on the network card; must match the A/PTR records |
| `--domain` / `--realm` | IdM DNS domain (lowercase) and Kerberos realm (uppercase). Can't be changed later |
| `--ca-subject`, `--subject-base`, `--ca-signing-algorithm` | The root CA's name, the ending of every issued name, and the CA's signature method. Fixed for this CA |
| `--ntp-server` | chrony time sources (repeat the option). `--ntp-pool=…` for a pool; `-N`/`--no-ntp` only if time is handled elsewhere. Without time options the installer looks for `_ntp._udp` SRV records |
| `--idstart` / `--idmax` | First UID/GID range |
| `--no-hbac-allow` | No `allow_all` rule: nobody gets in until rules allow it (section 6) |
| `--mkhomedir` | Create home folders at first login on the server itself |
| (no `--setup-dns`) | Built-in BIND isn't installed; DNS stays separate |
| (no `--external-ca`, no `--*-cert-file`) | Built-in root CA that signs its own certificate |

Answers to the prompts:

```text
Do you want to configure integrated DNS (BIND)? [no]: no        <- DNS stays external
Directory Manager password:                                     <- parameter sheet row 1 (8-63 characters), twice
IPA admin password:                                             <- parameter sheet row 2, twice
(summary of all values)
Continue to configure the system with these values? [no]: yes
```

Typing the answers keeps both passwords out of the shell history and the process list. The install takes 10–20 minutes, logs to `/var/log/ipaserver-install.log`, and ends with:

```text
Please add records in this file to your DNS system: /tmp/ipa.system.records.XXXXXXXX.db
```

**The install isn't finished until those records are published** ([[freeipa-dns-records_en#5. System records: SRV, TXT and ipa-ca|VI-E-02 DNS Records]]).

What happens inside:

1. 389 Directory Server (LDAP) and the Kerberos KDC are set up for realm `IDM.EXAMPLE.COM`.
2. **Dogtag makes the CA key pair inside its NSS database.** It's the one secret everything depends on: never exported as a loose file, never copied to Kubernetes.
3. Dogtag signs its own CA certificate, published as `/etc/ipa/ca.crt`.
4. The CA issues the certificates FreeIPA itself uses: Apache HTTPS, LDAP, KDC PKINIT, the Dogtag subsystem certificates and the RA agent certificate. certmonger keeps track of them and renews them. You don't need to make a root by hand with `openssl`.
5. Because DNS is separate, the installer writes the SRV/TXT/`ipa-ca` records to a file instead of publishing them.

## 4. What the installer created

| Item | Location / name |
|---|---|
| CA certificate (public) | `/etc/ipa/ca.crt` (mode 0644); also added to the system's trusted list |
| CA private key | Dogtag NSS database `/etc/pki/pki-tomcat/alias/`; a backup copy in `/root/cacert.p12`, locked with the Directory Manager password |
| The server's own IdM client settings | `/etc/ipa/default.conf`, `/etc/krb5.conf`, `/etc/sssd/sssd.conf` |
| Directory Server instance | `/etc/dirsrv/slapd-IDM-EXAMPLE-COM/` (config, NSS DB), `/var/lib/dirsrv/slapd-IDM-EXAMPLE-COM/` (data) |
| Dogtag instance | `/var/lib/pki/pki-tomcat/`, `/etc/pki/pki-tomcat/` |
| RA agent certificate (IdM → CA) | `/var/lib/ipa/ra-agent.pem` |
| Web server certificate | `/var/lib/ipa/certs/httpd.crt` |
| KDC certificate | `/var/kerberos/krb5kdc/kdc.crt` |
| Original system files | `/var/lib/ipa/sysrestore/` |
| Users and groups | `admin`; groups `admins`, `ipausers`, `editors`, `trust admins` |
| Rules | HBAC rule `allow_systemd-user` (and `allow_all` unless `--no-hbac-allow`); global password rules; CA ACL `hosts_services_caIPAserviceCert` |
| Special roles | `ipa01` is the **CA renewal server** and the **CRL publisher** |

The root certificate signs itself: `CN=IDM.EXAMPLE.COM Root CA,O=IDM.EXAMPLE.COM`, RSA 3072, SHA256withRSA, valid 20 years. The server certificates it issued are valid about two years, and certmonger renews them 28 days before they run out. Everything about the CA is in [[freeipa-certificate-authority_en|VI-E-08 Certificate Authority]].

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

The subject and issuer of the CA certificate must be the same (a root that signed itself), with `CA:TRUE` and `Certificate Sign, CRL Sign`. Write down its fingerprint; it's public and lets everyone check their copy:

```text
Root CA SHA-256 fingerprint: <AA:BB:CC:...>   (from openssl x509 ... -fingerprint -sha256)
```

A stricter TLS test of the web page (name and chain) is shown in [[tls-handshake-and-verification_en#5.1 openssl s_client|VI-B-01 TLS: openssl s_client]].

## 6. Day-1 settings

Run once on any server; they're copied everywhere.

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
> The `ipa` command doesn't split on commas: `--users=alice,bob` looks for a user called "alice,bob". Repeat the option (`--users=alice --users=bob`) or let bash expand braces (`--users={alice,bob}`).

More locking down, each in its own note: limit anonymous LDAP once no old client needs it ([[freeipa-ldap-and-kerberos_en|VI-E-07 LDAP]]), require two-factor login for admins ([[freeipa-users-groups-and-policy_en|VI-E-06 access policy]]), and add replicas with the CA role and backups **before** putting users on the system ([[freeipa-replicas-and-topology_en|VI-E-04 replicas]], [[freeipa-operations_en|VI-E-10 backups]]).

## 7. When the installation fails

```bash
sudo less /var/log/ipaserver-install.log             # search for the first "ERROR" or "CRITICAL"
sudo ls /var/log/pki/                                # pki-ca-spawn.*.log for CA failures
sudo less /var/log/pki/pki-tomcat/ca/debug.*.log
```

A failed run leaves files behind, and the next try reports `IPA server is already configured on this system`. Clean up, fix the cause and try again:

```bash
sudo ipa-server-install --uninstall
```

If it keeps failing, reinstall the OS: failed installs may have changed system files in ways uninstall can't undo. Common causes (host name pointing to `127.x`, IPv6 switched off, wrong umask, proxy variables) are in [[freeipa-operations_en#8. Troubleshooting|VI-E-10 Operations: troubleshooting]].

## 8. Other installation scenarios

Our domain uses separate DNS and a root CA that signs itself. The other options, for reference:

| Option | Main settings | Use it when |
|---|---|---|
| Built-in DNS + built-in CA | `--setup-dns --forwarder=… --auto-reverse` | You own a subdomain handed over to IdM |
| Install without questions | `--unattended --ds-password --admin-password …` | Scripts; better to use Ansible with passwords locked in a vault |
| Built-in CA signed by an outside CA | `--external-ca` (two runs) | The organisation's own PKI must be the root |
| No CA | `--http-cert-file --dirsrv-cert-file --ca-cert-file --no-pkinit` | Certificates come from elsewhere; IdM can't issue certificates |
| CA keys on an HSM | `--token-name --token-library-path` | Protecting the CA keys in hardware |
| Encrypted DNS | `--setup-dns --dns-over-tls …` | DNS over TLS with built-in DNS |

### 8.1 Integrated DNS

```bash
sudo dnf -y install ipa-server ipa-server-dns ipa-healthcheck
sudo firewall-cmd --permanent --add-service={freeipa-4,dns} && sudo firewall-cmd --reload
umask 0022
sudo ipa-server-install --setup-dns --forwarder=192.168.1.10 --auto-reverse
```

The questions it asks, in order:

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

Afterwards hand over the zone in its parent and publish the time source; both, plus the forwarder checks and DNSSEC options, are in [[freeipa-dns-records_en#9. Integrated DNS|VI-E-02 DNS Records: integrated DNS]].

DNS-related installer options: `--forwarder` / `--auto-forwarders` / `--no-forwarders`, `--forward-policy=only` (never fall back to the root servers), `--reverse-zone` / `--auto-reverse` / `--no-reverse`, `--zonemgr`, `--allow-zone-overlap` (the zone already exists elsewhere, for example during a move), `--no-dnssec-validation` (forwarders without DNSSEC), `--no-dns-sshfp`.

### 8.2 Unattended installation

The least you need to install without questions is `--realm`, `--ds-password`, `--admin-password` and `--unattended`. Passwords on the command line show up in the process list while the installer runs, so only do this on a fresh VM with one admin, or use the Ansible role with passwords locked in a vault ([[freeipa-operations_en#7. Automating with Ansible|VI-E-10 automation]]).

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

The IdM CA becomes a **subordinate CA** (a CA vouched for by a higher one) that still holds its own key and issues every IdM certificate. Its certificate must be renewed with the parent CA by hand before it runs out ([[freeipa-certificate-authority_en#11. The CA certificate's own life cycle|VI-E-08 CA life cycle]]).

```bash
# Step 1: generate the CSR
sudo ipa-server-install --external-ca
#   Microsoft AD CS as the parent:
#   sudo ipa-server-install --external-ca --external-ca-type=ms-cs [--external-ca-profile=SubCA-template-name]
```

The installer stops after writing **`/root/ipa.csr`**. Have the parent CA sign it with a subordinate-CA profile (`CA:TRUE`, key usage `keyCertSign, cRLSign`), get the issued certificate **and the parent CA's full chain** in PEM, then carry on with `--external-cert-file` repeated once per file:

```bash
# Step 2: resume with the signed IdM CA certificate and the parent chain
sudo ipa-server-install \
  --external-cert-file=/root/ipa-ca-signed.pem \
  --external-cert-file=/root/parent-ca-chain.pem
```

Never give the parent CA's private key to IdM. If step 1 fails with `CRITICAL failed to configure ca instance … pkispawn … returned non-zero exit status 1`, `*_proxy` environment variables are usually to blame:

```bash
for i in ftp http https; do unset ${i}_proxy; done
sudo pkidestroy -s CA -i pki-tomcat
sudo rm -rf /var/log/pki/pki-tomcat /etc/sysconfig/pki-tomcat /etc/sysconfig/pki/tomcat/pki-tomcat \
            /var/lib/pki/pki-tomcat /etc/pki/pki-tomcat /root/ipa.csr
sudo ipa-server-install --uninstall
# then start again with --external-ca
```

### 8.4 CA-less installation

Dogtag isn't installed. You bring the HTTP and LDAP server certificates (and optionally the KDC PKINIT certificate) from another CA, and **you renew them yourself**: certmonger doesn't track them, and IdM can't issue certificates to machines or apps. There's **no** `--no-ca` option; the certificate options choose this mode:

| You must provide | Options |
|---|---|
| LDAP server certificate and private key | `--dirsrv-cert-file` (repeatable), `--dirsrv-pin` |
| Apache server certificate and private key | `--http-cert-file` (repeatable), `--http-pin` |
| The issuer's CA chain, if not already in those files | `--ca-cert-file` |
| KDC PKINIT certificate, **or** no PKINIT | `--pkinit-cert-file` + `--pkinit-pin`, **or** `--no-pkinit` (without one of them the install is refused) |

Accepted formats: PEM (several items in one file is fine), DER, PKCS#7 chains, PKCS#8 keys, PKCS#12. The certificates must chain up to a real CA; server certificates that sign themselves are refused.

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

The HSMs in the documentation are **nCipher nShield Connect XC** and **Thales Luna Network HSM 7**. Install and set up the maker's client software first:

```bash
sudo ipa-server-install -r IDM.EXAMPLE.COM -N \
  --random-serial-numbers \
  --token-name=HSM-TOKEN \
  --token-library-path=/opt/nfast/toolkits/pkcs11/libcknfast.so
#   prompts for the passwords and the token password; add --setup-kra to put the KRA keys on the HSM too
sudo certutil -L -d /etc/pki/pki-tomcat/alias -h HSM-TOKEN    # keys listed with the token prefix
```

Replicas reach the same keys over the HSM's network. Uninstalling IdM does **not** wipe keys from the HSM, and an existing CA can't be moved onto an HSM.

### 8.6 Encrypted DNS (DNS over TLS)

With built-in DNS, BIND can accept DNS over TLS on the servers, and `unbound` acts as a local DNS cache on clients.

| Policy | Behaviour |
|---|---|
| `--dns-policy=relaxed` (default) | DoT when available, otherwise ordinary DNS; clients and replicas spot DoT servers automatically |
| `--dns-policy=enforced` | DoT only. Clients and replicas must trust the server's DoT certificate **before** they're installed |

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
| `--setup-kra` | Install the Key Recovery Authority (vaults) straight away |
| `--setup-adtrust`, `--netbios-name`, `--rid-base`, `--secondary-rid-base`, `--enable-compat` | Prepare a trust with Active Directory |
| `--subid` | SSSD as the source of subordinate IDs (rootless Podman) |
| `--no-ssh`, `--no-sshd`, `--ssh-trust-dns` | Change how OpenSSH is hooked up (the defaults, GSSAPI and SSH keys from IdM, are what we want) |
| `--no-ui-redirect` | Don't send `/` on to the web page |
| `--pki-config-override=file.ini`, `--dirsrv-config-file=file.ldif` | Your own Dogtag / 389-ds settings at install time |
| `--no-host-dns`, `--skip-mem-check` | Skip the host-name DNS check / the RAM check (fix DNS and RAM instead) |
| `-P`, `--master-password` | Kerberos master password: outdated, made automatically |
| `--ignore-topology-disconnect`, `--ignore-last-of-role` | Skip safety checks when uninstalling: only in emergencies |
| `-d` | Debug logging |
