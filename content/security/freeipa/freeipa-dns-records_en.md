---
title: "VI-E-02 FreeIPA DNS Records"
aliases:
  - IdM DNS records
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_dns_records_en
---

[[freeipa-dns-records_zh|VI-E-02 中文版]] · [[security/freeipa/index|VI-E FreeIPA]] · [[identity-and-pki-overview_en|VI-A-01 Identity and PKI Overview]]

IdM depends on DNS, the internet's phone book, more than on anything else: Kerberos and certificates tie identities to host names, and clients find the servers through **SRV records** (DNS entries that say "this service lives on that server").

This page lists every record IdM needs, shows how to publish them on our separate PowerDNS server (and the other options), and how to check them. Section 9 covers IdM's built-in DNS server for setups that use it. Name resolution in general (resolvers, zones, `dig`) is in [[dns-and-name-resolution_en|IV-I-01 DNS and Name Resolution]].

Our domain: zone `idm.example.com` on the organisation's PowerDNS server `dns01.example.com`, DNS resolvers `192.168.1.10` and `192.168.1.11`, IdM servers `ipa01/02/03` = `192.168.1.50/51/52`.

## 1. What IdM needs from DNS

| Record | Example | Who uses it | Why |
|---|---|---|---|
| A + PTR per host | `ipa01` → `192.168.1.50`, `50` → `ipa01.idm.example.com.` | Installer, Kerberos, TLS | Service names (`host/…`, `HTTP/…`, `ldap/…`) and certificate SANs are built from the full name; name-to-address and address-to-name must agree |
| `_ldap._tcp`, `_kerberos._tcp/_udp`, `_kerberos-master._tcp/_udp`, `_kpasswd._tcp/_udp` SRV | `0 100 389 ipa01.idm.example.com.` | `ipa-client-install`, SSSD, Kerberos libraries, replicas | Find out which servers exist, so no server name is written into clients |
| `_kerberos` TXT | `"IDM.EXAMPLE.COM"` | Kerberos libraries | Link the DNS domain to the realm |
| `ipa-ca` A (one per CA server) | `ipa-ca` → `.50`, `.51`, `.52` | Everything that checks certificates, ACME clients | The OCSP and CRL addresses in every issued certificate, and the ACME directory |
| `_ntp._udp` SRV (optional) | `0 100 123 ntp1.example.com.` | Installers without `--ntp-server` | Find the time source |

```mermaid
sequenceDiagram
    participant C as Client (SSSD / kinit)
    participant D as DNS (PowerDNS)
    participant S as IdM server
    C->>D: SRV _kerberos._udp.idm.example.com ?
    D-->>C: ipa01, ipa02, ipa03 (port 88)
    C->>D: A ipa02.idm.example.com ?
    D-->>C: 192.168.1.51
    C->>S: Kerberos AS-REQ to ipa02:88
    Note over C,S: if ipa02 does not answer, the client tries the next SRV target
```

## 2. Integrated or external DNS

| | Built-in DNS (`--setup-dns`) | Separate DNS (ours) |
|---|---|---|
| SRV, TXT and `ipa-ca` records | Created and kept up to date automatically as servers come and go | You publish them, and publish again whenever servers are added or removed |
| Clients updating their own records | `ipa-client-install --enable-dns-updates` works (GSS-TSIG) | Only if your DNS accepts GSS-TSIG updates from IdM machines; otherwise A/PTR are created when the machine is set up |
| What you need | A zone handed over to IdM (for example `idm.example.com` from `example.com`) | Someone who can add records to the existing zone |
| Not suitable for | General-purpose DNS: no views, few advanced features | – |

Use built-in DNS when you own a subdomain that's been handed to you; use separate DNS when the organisation's DNS team must own all records. **Never run both for the same zone.** Built-in DNS can be added to a server later but never removed (section 9).

## 3. Host records: A and PTR

Every IdM server and every client needs its A record (name → address) and PTR record (address → name) **before** it's installed or joined.

| Zone | Kind | Contents |
|---|---|---|
| `idm.example.com` | Name to address | A records of servers and clients; the IdM SRV and TXT records; the `ipa-ca` A records (section 5) |
| `1.168.192.in-addr.arpa` | Address to name (one per /24) | Exactly one PTR per IP address |

If `idm.example.com` is a separate zone, the parent `example.com` needs an NS record pointing to it (a delegation), and the resolvers must be able to look it up. If the DNS team keeps the names inside `example.com` instead, use `example.com` as the zone in the commands below. A client outside `192.168.1.0/24` needs a PTR in its own reverse zone.

| Host | A in `idm.example.com` | PTR in `1.168.192.in-addr.arpa` |
|---|---|---|
| ipa01 | `ipa01` → `192.168.1.50` | `50` → `ipa01.idm.example.com.` |
| ipa02 | `ipa02` → `192.168.1.51` | `51` → `ipa02.idm.example.com.` |
| ipa03 | `ipa03` → `192.168.1.52` | `52` → `ipa03.idm.example.com.` |
| k8s-cp01, k8s-w01, k8s-w02 | `.61`, `.62`, `.63` | `61`, `62`, `63` |
| ws01 | `.100` if static | `100` |

**PowerDNS Authoritative 5.x** (`pdnsutil rrset …`, absolute names), on the PowerDNS server:

```bash
pdnsutil rrset replace idm.example.com ipa01.idm.example.com A 3600 192.168.1.50
pdnsutil rrset replace 1.168.192.in-addr.arpa 50.1.168.192.in-addr.arpa PTR 3600 ipa01.idm.example.com.
```

**PowerDNS Authoritative 4.x** (`replace-rrset`, names relative to the zone):

```bash
pdnsutil replace-rrset idm.example.com ipa01 A 3600 192.168.1.50
pdnsutil replace-rrset 1.168.192.in-addr.arpa 50 PTR 3600 ipa01.idm.example.com.
```

`replace` sets the whole record set, so running it again is safe. `pdnsutil --version` (or `pdns_server --version`) tells you which syntax to use.

Check from any machine:

```bash
dig +short ipa01.idm.example.com A                       # 192.168.1.50
dig +short -x 192.168.1.50                               # ipa01.idm.example.com.
dig @dns01.example.com +short ipa01.idm.example.com A    # ask the authoritative server directly
```

## 4. Rules

- Exactly **one PTR per IP**, giving the full name. Several PTR names make httpd and other IdM parts behave unpredictably.
- **Never** create a PTR record for `ipa-ca`: it makes later replica installs fail.
- `ipa-ca` must point to **every** CA server.
- Don't publish another system's `_kerberos` or `_ldap` SRV records (for example an AD domain's) in `idm.example.com`.
- The IdM domain has several parts (`idm.example.com`), never a single part like `.lab`.
- Use a TTL (how long others may cache a record) of 3600 s or less while servers are still being added or removed.

## 5. System records: SRV, TXT and ipa-ca

### 5.1 Get the records

- After the first installation: `/tmp/ipa.system.records.*.db` (zone-file lines).
- At any time, for the **current** set of servers (better, because it includes every server added or removed since):

```bash
kinit admin
ipa dns-update-system-records --dry-run                                 # print the records
ipa dns-update-system-records --dry-run --out ipa-records.nsupdate      # the same in nsupdate format
```

Always use `--dry-run`: without built-in DNS, IdM has no zone of its own to update. Hidden replicas are left out on purpose ([[freeipa-replicas-and-topology_en|VI-E-04 Replicas]]).

### 5.2 Target state with three servers

Short names sit under `idm.example.com.`. IdM suggests TTL 86400; we use 3600.

```text
$ORIGIN idm.example.com.
$TTL 3600
ipa01                   IN A     192.168.1.50
ipa02                   IN A     192.168.1.51
ipa03                   IN A     192.168.1.52
ipa-ca                  IN A     192.168.1.50      ; one A record per CA server
ipa-ca                  IN A     192.168.1.51
ipa-ca                  IN A     192.168.1.52
_kerberos               IN TXT   "IDM.EXAMPLE.COM"
_ldap._tcp              IN SRV   0 100 389 ipa01.idm.example.com.
_ldap._tcp              IN SRV   0 100 389 ipa02.idm.example.com.
_ldap._tcp              IN SRV   0 100 389 ipa03.idm.example.com.
_kerberos._tcp          IN SRV   0 100 88  ipa01.idm.example.com.
_kerberos._tcp          IN SRV   0 100 88  ipa02.idm.example.com.
_kerberos._tcp          IN SRV   0 100 88  ipa03.idm.example.com.
_kerberos._udp          IN SRV   0 100 88  ipa01.idm.example.com.
_kerberos._udp          IN SRV   0 100 88  ipa02.idm.example.com.
_kerberos._udp          IN SRV   0 100 88  ipa03.idm.example.com.
_kerberos-master._tcp   IN SRV   0 100 88  ipa01.idm.example.com.
_kerberos-master._tcp   IN SRV   0 100 88  ipa02.idm.example.com.
_kerberos-master._tcp   IN SRV   0 100 88  ipa03.idm.example.com.
_kerberos-master._udp   IN SRV   0 100 88  ipa01.idm.example.com.
_kerberos-master._udp   IN SRV   0 100 88  ipa02.idm.example.com.
_kerberos-master._udp   IN SRV   0 100 88  ipa03.idm.example.com.
_kpasswd._tcp           IN SRV   0 100 464 ipa01.idm.example.com.
_kpasswd._tcp           IN SRV   0 100 464 ipa02.idm.example.com.
_kpasswd._tcp           IN SRV   0 100 464 ipa03.idm.example.com.
_kpasswd._udp           IN SRV   0 100 464 ipa01.idm.example.com.
_kpasswd._udp           IN SRV   0 100 464 ipa02.idm.example.com.
_kpasswd._udp           IN SRV   0 100 464 ipa03.idm.example.com.

$ORIGIN 1.168.192.in-addr.arpa.
50                      IN PTR   ipa01.idm.example.com.
51                      IN PTR   ipa02.idm.example.com.
52                      IN PTR   ipa03.idm.example.com.
; no PTR for ipa-ca
```

The `--dry-run` output is what counts: if it differs from this list, publish what it prints. Right after the first install the file only contains `ipa01`.

## 6. Publishing with PowerDNS (`pdnsutil`)

On the PowerDNS server. The script replaces each record set as a whole, so it's safe to run again every time servers change. Keep `SERVERS` and `CA_IPS` matching the `--dry-run` output.

```bash
Z=idm.example.com
TTL=3600
SERVERS="ipa01 ipa02 ipa03"                          # IdM servers clients may use (not hidden ones)
CA_IPS="192.168.1.50 192.168.1.51 192.168.1.52"      # all CA servers

rr() { pdnsutil rrset replace "$Z" "$1.$Z" "${@:2}"; }    # PowerDNS 5.x: absolute names
# rr() { pdnsutil replace-rrset "$Z" "$1" "${@:2}"; }     # PowerDNS 4.x: names relative to the zone

srv() {   # srv OWNER PORT -> one SRV record per server
  local owner=$1 port=$2 s c=()
  for s in $SERVERS; do c+=("0 100 $port $s.$Z."); done
  rr "$owner" SRV "$TTL" "${c[@]}"
}

srv _ldap._tcp            389
srv _kerberos._tcp         88
srv _kerberos._udp         88
srv _kerberos-master._tcp  88
srv _kerberos-master._udp  88
srv _kpasswd._tcp         464
srv _kpasswd._udp         464
rr _kerberos TXT "$TTL" '"IDM.EXAMPLE.COM"'
rr ipa-ca    A   "$TTL" $CA_IPS

pdnsutil zone check "$Z"              # 4.x: pdnsutil check-zone "$Z"
pdnsutil zone increase-serial "$Z"    # 4.x: pdnsutil increase-serial "$Z"; only needed if secondaries transfer the zone
```

If the zone is signed with DNSSEC, also run `pdnsutil zone rectify "$Z"` (4.x: `rectify-zone`).

## 7. Publishing with `nsupdate`, or through the DNS team

**`nsupdate` (RFC 2136 dynamic update).** Use it when the DNS server accepts updates signed with TSIG (BIND; PowerDNS only with `dnsupdate=yes` and update permissions per zone set by the DNS team). The generated file already deletes and re-adds each record set; it's only missing the target server:

```bash
kinit admin
ipa dns-update-system-records --dry-run --out ipa-records.nsupdate
sed -i '1i server dns01.example.com' ipa-records.nsupdate
nsupdate -k /etc/idm-dnsupdate.key ipa-records.nsupdate      # TSIG key file from the DNS team
```

The machines' A and PTR records aren't in this file (section 3).

**Handing it to the DNS team.** Send the `--dry-run` output (zone-file format), the A/PTR table from section 3 and the rules from section 4.

## 8. Verify, and when to republish

```bash
dig +short SRV _ldap._tcp.idm.example.com          # one line per server
dig +short SRV _kerberos._udp.idm.example.com
dig +short TXT _kerberos.idm.example.com           # "IDM.EXAMPLE.COM"
dig +short ipa-ca.idm.example.com                  # every CA server
dig +short -x 192.168.1.51                         # ipa02.idm.example.com.
sudo ipa-healthcheck --source ipahealthcheck.ipa.idns --output-type human   # every expected record resolves
```

**Publish again** after installing or removing a server, adding or removing the CA role on a server, or changing a server's IP address. Clients pick up the change on their next SRV lookup, with no changes on the client ([[freeipa-replicas-and-topology_en|VI-E-04 Replicas and Topology]]).

## 9. Integrated DNS

For setups that let IdM run DNS (installation: [[freeipa-server-installation_en#8.1 Integrated DNS|VI-E-03 Server Installation §8.1]]). Zones are stored in LDAP (`bind-dyndb-ldap`), so every IdM DNS server sees every change as it's copied around, and IdM keeps its own SRV records up to date.

### 9.1 Before installing

Check that each upstream DNS server (forwarder) supports EDNS0, and DNSSEC if checking stays on:

```bash
dig @192.168.1.10 . SOA              # status: NOERROR and the "ra" flag
dig +dnssec @192.168.1.10 . SOA      # for DNSSEC: flag "do" and an RRSIG in the ANSWER section
```

DNSSEC checking is on by default in the IdM DNS server. If the forwarders don't support DNSSEC (common with internal resolvers), install with `--no-dnssec-validation`. Later, the setting is `dnssec-validation` in `/etc/named/ipa-options-ext.conf`; on Rocky 10, `dnssec-enable no;` no longer exists, but `dnssec-validation no;` still works.

### 9.2 After installing

1. **Hand over the zone.** In the parent zone `example.com`, add an NS record for `idm.example.com` pointing at `ipa01.idm.example.com.` plus a matching A record (glue). Repeat for every IdM server that gets the DNS role, and remove the NS records of a server you remove.
2. **Publish the time source** so later replicas and clients find it:

```bash
kinit admin
ipa dnsrecord-add idm.example.com _ntp._udp --srv-rec="0 100 123 ntp1.example.com."
```

### 9.3 Everyday commands

```bash
# Zones and records
ipa dnszone-find
ipa dnszone-show idm.example.com
ipa dnsrecord-add idm.example.com node01 --a-rec=192.168.1.71 --a-create-reverse
ipa dnsrecord-add idm.example.com www --cname-rec=web01.idm.example.com.
ipa dnsrecord-find idm.example.com node01
ipa dnsrecord-del idm.example.com node01 --a-rec=192.168.1.71
ipa dnszone-add 2.168.192.in-addr.arpa.                # another reverse zone
ipa dnszone-mod idm.example.com --dynamic-update=TRUE  # accept clients' GSS-TSIG updates

# Forwarding
ipa dnsconfig-mod --forwarder=192.168.1.10 --forward-policy=only                     # global forwarders
ipa dnsserver-mod ipa02.idm.example.com --forwarder=192.168.1.11                     # per-server forwarders
ipa dnsforwardzone-add corp.example.com --forwarder=10.0.0.53 --forward-policy=only  # conditional forwarding

# Keep the service records consistent with the topology
ipa dns-update-system-records
```

- **Adding the DNS role** to an existing server: `sudo dnf install ipa-server-dns && sudo ipa-dns-install` (asks about forwarders and reverse zones). There's no uninstall: to remove DNS from a server, take the server out of service and reinstall it.
- **DNS locations** (`ipa location-add`, `ipa server-mod --location=`) make clients at each site prefer servers close by.
- **Encrypted DNS** (DNS over TLS) is an install option: [[freeipa-server-installation_en#8.6 Encrypted DNS (DNS over TLS)|VI-E-03 Server Installation §8.6]].
- **Logs:** `journalctl -u named`; `/var/named/data/named.run` if debug logging is switched on.

## 10. References

- PowerDNS: [pdnsutil (5.x)](https://doc.powerdns.com/authoritative/manpages/pdnsutil.1.html); 4.x syntax in the [4.9 manual page](https://github.com/PowerDNS/pdns/blob/rel/auth-4.9.x/docs/manpages/pdnsutil.1.rst).
- Red Hat Enterprise Linux 10 documentation, *Installing Identity Management* (host name and DNS requirements, records for external DNS) and *Working with DNS in Identity Management*: [docs.redhat.com, RHEL 10](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10).
