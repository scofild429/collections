---
title: "VI.E.08 FreeIPA Certificate Authority (Dogtag) on Rocky Linux 10"
aliases:
  - IdM CA
  - Dogtag CA
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_certificate_authority_en
---

[[freeipa-certificate-authority_zh|VI.E.08 中文版]] · [[security/access/freeipa/index|VI.E.00 FreeIPA]] · [[identity-and-pki-overview_en|VI.A.01 Identity and PKI Overview]]

FreeIPA's integrated CA is a Dogtag PKI instance that runs on every IdM server installed with the CA role. This note covers what the installer builds, how other machines come to trust it, how to issue, restrict, renew and revoke certificates, and how to recover when certificates have expired. The general concepts (CSR, chain, trust store, revocation) are in [[pki-and-x509-certificates_en|VI.A.04 PKI and X.509 Certificates]]; installing the CA is in [[freeipa-server-installation_en|VI.E.03 Server Installation]]; distributing its certificate into Kubernetes is in [[kubernetes-trust-freeipa-ca_en|VI.F.01 Kubernetes: Trusting the FreeIPA CA]].

![VI.E.09 FreeIPA CA to Kubernetes workflow (A3). Phases 2–4 (create the CA, verify it, bootstrap trust) and the lifecycle loop in band B are the subject of this note](freeipa_ca_kubernetes_workflow_a3.svg)

Our domain: integrated **self-signed root** `CN=IDM.EXAMPLE.COM Root CA,O=IDM.EXAMPLE.COM`, CA servers `ipa01` (renewal server, CRL publisher) and `ipa02`, all in `idm.example.com`.

## 1. The three CA modes

The mode is chosen at installation and decides who the root of trust is.

| Mode | What runs | What clients must trust | Pick it when |
|---|---|---|---|
| **Integrated, self-signed root** (default, ours) | Dogtag on the IdM servers, with its own root key | The IdM root certificate | An independent internal PKI is allowed |
| **Integrated, externally signed** (`--external-ca`) | Dogtag with its own key, its certificate signed by an organisational CA | The organisational root (often already present) | Central PKI policy permits subordinate CAs |
| **CA-less** (certificate files, no `--no-ca` option) | No CA; you supply the HTTP and LDAP certificates | Whatever CA issued them | Issuance is managed elsewhere; IdM cannot issue host or workload certificates |

Installation commands for each mode are in [[freeipa-server-installation_en#8. Other installation scenarios|VI.E.03 Server Installation §8]]. The integrated CA cannot be removed later. A self-signed IdM CA can later be re-signed by an organisational CA, and an externally signed one can become self-signed (section 11). A CA can be added to a CA-less deployment with `ipa-ca-install`.

## 2. How the IdM CA is built

| CA | What it is | Typical use |
|---|---|---|
| `ipa` (the IdM CA) | Dogtag CA: self-signed root or subordinate of an external CA | Server, host, service and user certificates |
| Lightweight sub-CAs | CAs created inside Dogtag, signed by `ipa` | Narrow trust: a VPN accepts only certificates from `vpn-ca` (section 8) |
| External CAs | Not managed by IdM | IdM can store their certificates on users, hosts and services, and trust their chains |

**System certificates**, shared by every CA server. The *CA renewal server* renews them once and distributes them through LDAP:

| Certificate | Nickname / location | Purpose |
|---|---|---|
| IdM CA | `caSigningCert cert-pki-ca` in `/etc/pki/pki-tomcat/alias`; `/etc/ipa/ca.crt` | Signs everything; trust flags `CT,C,C` |
| OCSP signing | `ocspSigningCert cert-pki-ca` | Signs OCSP responses |
| CA subsystem | `subsystemCert cert-pki-ca`; LDAP `uid=pkidbuser,ou=people,o=ipaca` | Dogtag authenticates to LDAP |
| Audit signing | `auditSigningCert cert-pki-ca` | Signs the CA audit log |
| IPA RA agent | `/var/lib/ipa/ra-agent.pem`; LDAP `uid=ipara,ou=people,o=ipaca` | The IdM framework and certmonger authenticate to the CA |
| KRA transport / storage | KRA NSS entries | Vault encryption (only with a KRA, section 15) |

**Per-server service certificates**, with a different key and subject on every server:

| Certificate | Location | Must contain |
|---|---|---|
| Dogtag Tomcat server | `Server-Cert cert-pki-ca` | `CN=<hostname>` |
| Apache (Web UI, API) | `/var/lib/ipa/certs/httpd.crt` | SAN `DNS:<hostname>`, principal `HTTP/<hostname>@IDM.EXAMPLE.COM` |
| LDAP (389-ds TLS/StartTLS) | `Server-Cert` in `/etc/dirsrv/slapd-IDM-EXAMPLE-COM/` | SAN `DNS:<hostname>`, principal `ldap/<hostname>@IDM.EXAMPLE.COM` |
| KDC (PKINIT) | `/var/kerberos/krb5kdc/kdc.crt` | EKU `id-pkinit-KPkdc`, principal `krbtgt/IDM.EXAMPLE.COM@IDM.EXAMPLE.COM` |

**Revocation endpoints** written into every issued certificate (port 80, signed data):

- CRL: `http://ipa-ca.idm.example.com/ipa/crl/MasterCRL.bin`
- OCSP: `http://ipa-ca.idm.example.com/ca/ocsp`

`ipa-ca.idm.example.com` must resolve to every CA server ([[freeipa-dns-records_en#5. System records: SRV, TXT and ipa-ca|VI.E.02 DNS Records]]).

**Default lifetimes:**

| Certificate | Validity | Renewal |
|---|---|---|
| Self-signed IdM CA | 20 years | certmonger on the renewal server |
| Service and system certificates | about 2 years | certmonger, **28 days** before expiry |
| ACME certificates | 90 days | by the ACME client |

## 3. Inspecting the CA

```bash
kinit admin
ipa ca-find                                  # ipa + any sub-CAs
ipa ca-show ipa --all
ipa config-show | grep -i 'CA renewal'       # which server renews the system certificates
sudo ipa-crlgen-manage status                # on each CA server: does this one publish the CRL?
sudo certutil -L -d /etc/pki/pki-tomcat/alias
sudo getcert list | grep -E 'Request ID|status:|subject:|expires:|CA:'
sudo ipa-cacert-manage list                  # CA certificates stored in LDAP (on a server)
openssl x509 -in /etc/ipa/ca.crt -noout -subject -issuer -dates -fingerprint -sha256
openssl crl2pkcs7 -nocrl -certfile /etc/ipa/ca.crt | openssl pkcs7 -print_certs -noout   # every cert in the bundle
```

`/etc/ipa/ca.crt` (mode 0644) is public. It may hold several certificates after a CA renewal or with an externally signed CA; `openssl x509` shows only the first one, hence the `crl2pkcs7` pipeline. The signing key itself never leaves the Dogtag NSS database (and its encrypted backup `/root/cacert.p12`).

## 4. The CA renewal server and the CRL publisher

Exactly **one** CA server is the **CA renewal server**, and exactly one should publish the **CRL**. Both roles belong to the first CA server unless you move them. The renewal server must be online and replicating: if it misses the renewal window, the other CA servers keep reinstalling the soon-to-expire certificates until they expire, and IdM stops.

```bash
# Who holds the roles?
ipa server-role-find --role='CA server'
ipa config-show | grep 'CA renewal'
sudo ipa-crlgen-manage status                                   # on each CA server

# Move the renewal role
ipa config-mod --ca-renewal-master-server=ipa02.idm.example.com

# Move CRL publishing
sudo ipa-crlgen-manage disable                                  # on the current publisher (ipa01)
sudo ipa-crlgen-manage enable                                   # on the new publisher (ipa02)
```

`ipa-cacert-manage renew` and `ipa-cert-fix` also make the server they run on the renewal server.

The CRL is regenerated every four hours. To change the interval on the CRL publisher, stop `pki-tomcatd@pki-tomcat`, set `ca.crl.MasterCRL.autoUpdateInterval=60` (minutes) in `/var/lib/pki/pki-tomcat/conf/ca/CS.cfg`, and start it again.

**Decommissioning the server that holds both roles:**

```bash
kinit admin
ipa config-mod --ca-renewal-master-server=ipa02.idm.example.com
sudo pki-server ca-config-set ca.certStatusUpdateInterval 0 && sudo ipactl restart     # on ipa01 (old)
sudo pki-server ca-config-unset ca.certStatusUpdateInterval && sudo ipactl restart     # on ipa02 (new)
sudo ipa-crlgen-manage disable                                  # on ipa01
sudo ipa-crlgen-manage enable                                   # on ipa02
sudo ipactl stop                                                # on ipa01
ipa server-del ipa01.idm.example.com                            # on ipa02
sudo ipa-server-install --uninstall                             # on ipa01
```

The general procedure for removing a server is in [[freeipa-replicas-and-topology_en|VI.E.04 Replicas and Topology]].

## 5. Bootstrap trust in the IdM CA

**The first copy of `ca.crt` is the most security-critical copy in the whole system.** Whoever controls it controls everything that will later trust it.

**Enrolled hosts** need nothing manual. `ipa-client-install` writes `/etc/ipa/ca.crt` and adds the IdM CA to the system trust store, and `sudo ipa-certupdate` refreshes both after a CA change. Do not add a second, manual anchor on such hosts.

**Non-enrolled machines** (an admin workstation, an appliance, a build host):

```bash
# 1. Copy over an already authenticated channel (SSH with a verified host key, or the VM console)
scp alice-adm@ipa01.idm.example.com:/etc/ipa/ca.crt ./freeipa-ca.crt

# 2. Compare with the fingerprint recorded at installation (Server Installation §5)
openssl x509 -in ./freeipa-ca.crt -noout -fingerprint -sha256

# 3. Test without touching the system trust store
curl -sS --cacert ./freeipa-ca.crt -o /dev/null -w '%{http_code}\n' https://ipa01.idm.example.com/ipa/ui/
echo "curl exit code: $?"
```

- Exit code 0 means TLS succeeded, whatever the HTTP status (a redirect or 401 is still a TLS success, and still no login). A certificate failure prints `000` and exit code 60 ([[tls-handshake-and-verification_en#5.3 Error messages and what they mean|VI.B.01 TLS errors]]).
- Never trust a file freshly downloaded over unverified HTTPS. For a bundle, authenticate the whole file and check every certificate in it, not just the first fingerprint.
- To trust the CA system-wide on a non-enrolled machine, install it as an anchor with `update-ca-trust` (Rocky) or `update-ca-certificates` (Ubuntu), as shown in [[pki-and-x509-certificates_en#7. Trust store versus CA server|VI.A.04 PKI §7]]. A global anchor extends what the whole machine trusts, so prefer application-specific trust (`--cacert`, `REQUESTS_CA_BUNDLE`, a Java truststore) where that is enough.
- Installing the CA certificate does not enrol the host: no SSSD, no keytab, no IdM users. That is [[freeipa-client-enrollment_en|VI.E.05 Client Enrollment]].
- **Kubernetes** consumes the same verified file through a ConfigMap: [[kubernetes-trust-freeipa-ca_en|VI.F.01 Kubernetes: Trusting the FreeIPA CA]].

## 6. Issuing certificates

**Default policy:** `ipa cert-request` uses profile `caIPAserviceCert` on CA `ipa`. The default CA ACL `hosts_services_caIPAserviceCert` lets every host and service request that profile; users need a CA ACL that grants them a profile (section 7). Every SAN in a request must belong to the requesting principal or its aliases, otherwise the request is rejected.

| Method | Key generated | Renewal | Use it for |
|---|---|---|---|
| certmonger (`ipa-getcert`) | On the enrolled host | Automatic | Services on enrolled hosts |
| CSR + `ipa cert-request` | Wherever the key will live | **Manual**: track expiry yourself | Appliances, non-enrolled systems, a one-off workload |
| ACME (section 9) | By the ACME client | Automatic (client) | Web servers, cert-manager in Kubernetes |

### 6.1 A service on an enrolled host (certmonger)

```bash
ipa service-add HTTP/web01.idm.example.com             # optional; certmonger can create it

# On web01 (enrolled client), as root
sudo ipa-getcert request \
  -K HTTP/web01.idm.example.com \
  -k /etc/pki/tls/private/web01.key \
  -f /etc/pki/tls/certs/web01.crt \
  -g 3072 \
  -D web01.idm.example.com \
  -C "systemctl reload httpd"
sudo ipa-getcert list -f /etc/pki/tls/certs/web01.crt  # status: MONITORING
```

| Option | Meaning |
|---|---|
| `-K` | Kerberos principal the certificate belongs to |
| `-k` / `-f` | Private key file / certificate file (`ipa-getcert` = `getcert … -c IPA`) |
| `-g` | Key size, if a new key must be generated |
| `-D` / `-N` | DNS SAN / subject |
| `-C` | Command run after every (re)issue, e.g. reload the service |
| `-T` / `-X` | Certificate profile / issuing sub-CA |

```bash
sudo getcert resubmit -i 20261202101500            # renew now (e.g. after adding a SAN)
sudo getcert stop-tracking -i 20261202101500       # stop monitoring (files stay)
sudo getcert start-tracking -c IPA -f /path/cert.pem -k /path/key.pem   # without -c IPA it ends in NEED_CA
```

### 6.2 From a CSR

```bash
# On the machine that will use the key
openssl req -new -newkey rsa:3072 -nodes \
  -keyout app.key -out app.csr \
  -subj "/CN=app.idm.example.com" \
  -addext "subjectAltName=DNS:app.idm.example.com"

# On an admin workstation, with a ticket
ipa host-add app.idm.example.com --force               # --force if the name is not (yet) in DNS
ipa service-add HTTP/app.idm.example.com --force
ipa cert-request app.csr --principal=HTTP/app.idm.example.com --certificate-out=app.crt
openssl x509 -in app.crt -noout -subject -issuer -ext subjectAltName -dates
```

Create the CSR where the key will be used; never copy service private keys to IdM servers. Add `--profile-id=…` for another profile and `--ca=…` for a sub-CA. This is the path for a Kubernetes workload that needs its own IdM certificate: [[kubernetes-workload-certificates_en|VI.F.02 Kubernetes Workload Certificates]].

### 6.3 Find, export, revoke

```bash
ipa cert-find --subject=app.idm.example.com
ipa cert-find --validnotafter-to=2027-03-01        # expiring before a date
ipa cert-show 0x1F4A9C3D --out=cert.pem            # decimal or 0x-hex serial
ipa cert-revoke 0x1F4A9C3D --revocation-reason=4   # 4 = superseded
ipa cert-remove-hold 0x1F4A9C3D                    # only for reason 6
```

| Code | Reason | Code | Reason |
|---|---|---|---|
| 0 | Unspecified (default) | 5 | Cessation of operation |
| 1 | Key compromise | 6 | Certificate hold (the only reversible one) |
| 2 | CA compromise | 8 | Remove from CRL |
| 3 | Affiliation changed | 9 | Privilege withdrawn |
| 4 | Superseded | 10 | Attribute authority compromise |

Revocation is published through the CRL and OCSP (section 2), so a client that checks revocation needs DNS for `ipa-ca` and port 80. Whether a client actually rejects a revoked certificate depends on its library and configuration; revocation replaces neither expiry monitoring nor incident response after a key leak.

## 7. Certificate profiles and CA ACLs

A **profile** defines what a certificate looks like: validity, key usage, extended key usage, extensions. A **CA ACL** decides who may use which profile on which CA. Built-in profiles include `caIPAserviceCert` (TLS server/client), `IECUserRoles`, `KDCs_PKINIT_Certs` and `acmeIPAServerCert` (used by ACME).

Example: a 90-day TLS profile for one group of services.

```bash
ipa certprofile-show caIPAserviceCert --out=svc90d.cfg
# Edit svc90d.cfg:
#   profileId=svc90d
#   grep -n 'range' svc90d.cfg   -> set the ValidityDefault ...default.params.range=90
#                                   and its ...constraint.params.range=90
ipa certprofile-import svc90d --file=svc90d.cfg --desc="TLS server, 90 days" --store=TRUE

ipa caacl-add svc90d_acl
ipa caacl-add-profile svc90d_acl --certprofile=svc90d
ipa caacl-add-ca svc90d_acl --cas=ipa
ipa caacl-add-host svc90d_acl --hostgroups=k8s-ingress
ipa caacl-add-service svc90d_acl --services=HTTP/app.idm.example.com
ipa caacl-show svc90d_acl

ipa cert-request app.csr --principal=HTTP/app.idm.example.com --profile-id=svc90d
```

Example: S/MIME user certificates ([[smime-email-encryption_en|VI.A.06 S/MIME]]). Copy a profile, set the extended key usage to email protection (`policyset.serverCertSet.7.default.params.exKeyUsageOIDs=1.3.6.1.5.5.7.3.4`), import it as `smime`, then grant it to a group:

```bash
ipa caacl-add smime_acl
ipa caacl-add-user smime_acl --group=smime_users
ipa caacl-add-profile smime_acl --certprofile=smime
ipa cert-request user.csr --principal=alice --profile-id=smime
```

- Update a profile in place with `ipa certprofile-mod svc90d --file=svc90d.cfg`.
- `admin`, and users with the permission *Request Certificate ignoring CA ACLs*, bypass CA ACL checks.
- To stop a class of certificates quickly: `ipa caacl-disable ACL`, or disable the sub-CA.

## 8. Lightweight sub-CAs

```bash
ipa ca-add vpn-ca --subject="CN=VPN CA,O=IDM.EXAMPLE.COM" --desc="VPN client certificates"
sudo ipa-certupdate                 # on a CA server: creates the certmonger tracking for the sub-CA
ipa ca-show vpn-ca --chain --certificate-out=vpn-ca-chain.pem

ipa caacl-add vpn_acl
ipa caacl-add-ca vpn_acl --cas=vpn-ca
ipa caacl-add-profile vpn_acl --certprofile=IECUserRoles
ipa caacl-add-user vpn_acl --group=vpn-users
ipa cert-request alice.csr --principal=alice --ca=vpn-ca --profile-id=IECUserRoles
```

- Configure the VPN server to trust **only** `vpn-ca`, not the whole IdM CA: that is the point of a sub-CA.
- Without `ipa-certupdate`, nothing renews the sub-CA certificate; when it expires, everything it issued becomes invalid.
- Sub-CA subject DNs must be unique. On an HSM-backed CA, sub-CA keys are generated on the same token.
- Retiring: `ipa ca-disable vpn-ca` while its certificates are still valid; `ipa ca-del vpn-ca` only after they have all expired (deleting it breaks revocation checking). The `ipa` CA itself cannot be disabled or deleted.

## 9. ACME

IdM includes an ACME responder (RFC 8555), so certbot, mod_md, cert-manager and other ACME clients can obtain certificates automatically. It supports the `http-01` and `dns-01` challenges, issues 90-day certificates with profile `acmeIPAServerCert`, and requires random serial numbers (section 10). It is deployed, disabled, on every CA server; enabling it once enables it everywhere.

```bash
sudo ipa-acme-manage enable
sudo ipa-acme-manage pruning --enable --cron "0 0 1 * *"   # remove expired certificates
sudo ipa-acme-manage status
```

- Directory URL: `https://ipa-ca.idm.example.com/acme/directory`. Requests are spread over the CA servers through the `ipa-ca` name.
- Logs: `/var/log/pki/pki-tomcat/acme/`.

```bash
# On an enrolled client (certbot comes from EPEL)
sudo dnf install certbot
sudo certbot certonly --standalone \
  --server https://ipa-ca.idm.example.com/acme/directory \
  -d web01.idm.example.com --register-unsafely-without-email
```

- An enrolled client already trusts the IdM CA. On a non-enrolled machine, point the ACME client at the CA file first (for certbot: `REQUESTS_CA_BUNDLE=/etc/ipa/ca.crt` in root's environment).
- ACME authorises by demonstrated control of the **DNS name**, not by Kerberos identity. Restrict who can reach the ACME endpoint if that matters in your network.
- In Kubernetes, a cert-manager ACME issuer points at the same directory URL ([[kubernetes-workload-certificates_en|VI.F.02 Workload Certificates]]).

## 10. Random serial numbers and pruning

With **RSNv3**, the default for a new CA in FreeIPA 4.13 and therefore on Rocky 10, serial numbers are random, there is no serial-range management between replicas, and expired certificates and requests can be removed automatically. Pruning is enabled by default on new Rocky 10 servers, with a retention of 30 days after expiry. This keeps the `o=ipaca` database small, which matters once short-lived ACME certificates are issued. RSNv3 can only be chosen when the CA is created; an existing CA keeps sequential serials.

## 11. The CA certificate's own life cycle

### 11.1 Events and what they change

| Event | Action | Must trust anchors change? |
|---|---|---|
| IdM's own service certificates near expiry | certmonger renews them; watch `getcert list` | No |
| A leaf issued from a CSR near expiry | Re-issue (or move it to certmonger/ACME), deploy, reload the service | No |
| IdM CA certificate renewed, same key | `ipa-cacert-manage renew`, then `ipa-certupdate` everywhere; update every non-enrolled copy | **Yes, before the old certificate expires** |
| CA key rotation or a new root | Distribute **old + new** roots together, migrate the leaves, then remove the old root | Yes |
| A leaf private key compromised | `ipa cert-revoke SERIAL --revocation-reason=1`, new key and certificate, investigate | No |
| The CA private key compromised | Incident plan: new CA, re-issue everything, remove the old anchor everywhere | Yes, urgently |

"Non-enrolled copies" are Kubernetes ConfigMaps ([[kubernetes-trust-freeipa-ca_en|VI.F.01 Kubernetes trust]]), Java truststores, container images that embed the CA, and browsers on non-enrolled machines. Distribute a new CA certificate **before** anything is issued by it, and keep the old one in bundles until every server presents a leaf from the new CA.

### 11.2 Renewing

**Self-signed IdM CA (ours):** certmonger on the renewal server renews it automatically. To renew on demand:

```bash
sudo ipa-cacert-manage renew --self-signed     # on the CA renewal server
```

**Externally signed IdM CA:** renew it yourself, well before it expires. The same commands turn a self-signed CA into an externally signed one:

```bash
sudo ipa-cacert-manage renew --external-ca                     # writes /var/lib/ipa/ca.csr
#   AD CS parent: add --external-ca-type=ms-cs [--external-ca-profile=…]
# … have the parent CA sign /var/lib/ipa/ca.csr …
sudo ipa-cacert-manage renew \
  --external-cert-file=/root/ipa-ca-renewed.pem \
  --external-cert-file=/root/parent-ca-chain.pem
```

**Externally signed → self-signed:** `sudo ipa-cacert-manage renew --self-signed`. Certificates issued earlier stay valid; only the CA certificate changes.

**The parent CA renewed its own certificate:** install each certificate of the new parent chain, **one file per certificate** (only the first certificate in a file is read):

```bash
sudo ipa-cacert-manage install /root/new-intermediate.pem
sudo ipa-cacert-manage install /root/new-root.pem
```

### 11.3 After every CA certificate change

Run `ipa-certupdate` on every server (renewal server first), then on every client. It rewrites `/etc/ipa/ca.crt`, the IdM NSS databases and the system trust store from LDAP. Then check that the new certificate is listed:

```bash
sudo ipa-certupdate
openssl crl2pkcs7 -nocrl -certfile /etc/ipa/ca.crt | openssl pkcs7 -print_certs -noout
```

Then update the non-enrolled copies listed in 11.1.

## 12. Third-party certificates for the Web UI and LDAP

Use this when the Web UI or LDAP must present a certificate from a public or corporate CA. It is done per server, because each server has its own HTTP and LDAP keys, and at least one other server must still have valid certificates (the command talks to it over TLS).

```bash
# 1. Trust the issuing chain (one certificate per file), then refresh the local databases
sudo ipa-cacert-manage install /root/corp-intermediate.pem
sudo ipa-cacert-manage install /root/corp-root.pem
sudo ipa-certupdate

# 2. Key and CSR
openssl req -new -newkey rsa:4096 -nodes -keyout ipa01.key -out ipa01.csr \
  -subj "/CN=ipa01.idm.example.com" -addext "subjectAltName=DNS:ipa01.idm.example.com"
# … have the external CA sign it as ipa01.crt …

# 3. Install (prompts for the Directory Manager password)
sudo ipa-server-certinstall -w --pin=KEY_PASSWORD ipa01.key ipa01.crt   # -w = web server
sudo ipa-server-certinstall -d --pin=KEY_PASSWORD ipa01.key ipa01.crt   # -d = directory server
sudo systemctl restart httpd dirsrv@IDM-EXAMPLE-COM
sudo ipa-certupdate        # also on the clients, if the chain changed
```

certmonger does not renew third-party certificates. Put their expiry in monitoring; `ipa-healthcheck` warns 28 days ahead.

## 13. Recovering from expired certificates

Symptoms: IdM does not start, `pki-tomcatd` fails, the Web UI returns errors, `getcert list` shows `CA_UNREACHABLE` or past dates.

```bash
# On the CA renewal server. Back up first: ipa-cert-fix makes irreversible changes.
sudo ipactl start --ignore-service-failures    # LDAP must be running
sudo ipa-cert-fix                              # lists the expired certificates; answer "yes"
sudo ipactl status

# Then on every other server
sudo ipactl restart --force
sudo getcert list | grep -E 'Request ID|status:|subject:'
# A CA server still showing CA_UNREACHABLE for its own Server-Cert:
sudo ipa-cert-fix
```

With several broken CA servers: make sure LDAP replication works, run `ipa-cert-fix` on one CA server, trigger renewal of the shared certificates on the others with `getcert resubmit`, and only then run `ipa-cert-fix` there. Running `ipa-cert-fix` on a non-renewal CA server makes it the renewal server.

**Expired IdM CA certificate** (the worst case):

```bash
# On the renewal server
sudo ipa-cacert-manage renew --self-signed
sudo ipactl stop
sudo ipa-cert-fix
sudo ipa-certupdate
sudo ipactl start
# Externally signed CA: renew --external-ca, get it signed, renew --external-cert-file=…
# Finally ipa-certupdate on the renewal server, then on all replicas, then on all clients
```

## 14. Monitoring expiry

Prevention beats `ipa-cert-fix`. Watch:

```bash
sudo getcert list | grep -E 'status:|expires:'          # every request MONITORING
sudo ipa-healthcheck --source ipahealthcheck.ipa.certs --failures-only
ipa cert-find --validnotafter-to=2027-03-01             # what expires before a date

# The CA certificate needs a long lead time for redistributing trust: alarm at 365 days
openssl x509 -in /etc/ipa/ca.crt -noout -checkend 31536000 \
  && echo "CA valid for more than a year" || echo "CA expires within a year: plan the renewal"
# A leaf issued from a CSR: alarm at 30 days
openssl x509 -in app.crt -noout -checkend 2592000 || echo "app.crt expires within 30 days"
```

`-checkend N` exits 0 if the certificate is still valid N seconds from now. Also keep the renewal server healthy and replicating (section 4). The healthcheck timer and alerting are set up in [[freeipa-operations_en|VI.E.10 Operations]].

## 15. KRA and vaults

The Key Recovery Authority stores secrets ("vaults") encrypted by the CA infrastructure.

```bash
sudo ipa-kra-install                       # on a CA server; asks for the Directory Manager password
ipa vault-add db-secret --type=standard
ipa vault-archive db-secret --in=db-password.txt
ipa vault-retrieve db-secret --out=db-password.txt
ipa vault-add-member db-secret --users=bob
```

Install the KRA on at least two servers, and include a KRA server in snapshots and backups: losing the last one loses the storage key and every vault.

## 16. References

- Red Hat Enterprise Linux 10 documentation, *Managing certificates in IdM* (profiles, CA ACLs, sub-CAs, renewal server, CRL, external CA, `ipa-cert-fix`, certmonger, ACME): [docs.redhat.com, RHEL 10](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10).
- FreeIPA: [Certmonger](https://www.freeipa.org/page/Certmonger), [ACME design](https://www.freeipa.org/page/V4/ACME).
- IETF: [RFC 5280](https://www.rfc-editor.org/rfc/rfc5280) (certificates and CRLs), [RFC 8555](https://www.rfc-editor.org/rfc/rfc8555) (ACME).
- Man pages: `ipa-cacert-manage(1)`, `ipa-cert-fix(1)`, `ipa-certupdate(1)`, `ipa-acme-manage(1)`, `ipa-crlgen-manage(1)`, `ipa-server-certinstall(1)`, `getcert(1)`.
