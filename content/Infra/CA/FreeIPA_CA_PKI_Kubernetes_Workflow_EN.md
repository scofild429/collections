# Certificate Authorities (CA), FreeIPA and Kubernetes

**An end-to-end guide to PKI, certificate issuance, TLS verification and Pod integration**

Scope: Rocky Linux 9 VM on Proxmox, FreeIPA with an integrated CA, existing DNS, and a Kubernetes cluster managed separately (Kubespray is assumed where it matters). The examples use fictional names and addresses; replace them with your actual infrastructure. The concepts apply beyond FreeIPA. Commands are reference procedures, not results from an installation on your cluster.

Revision 2026-12-01: command arguments reviewed and corrected; missing steps added. The change list and a phase-by-phase explanation are in `FreeIPA_CA_Workflow_Explained.md`; the one-page workflow diagram is `FreeIPA_CA_Kubernetes_Workflow_A3.svg`.

## Contents

1. [The problem a CA solves](#1-the-problem-a-ca-solves)
2. [Keys, signatures, certificates and CSRs](#2-keys-signatures-certificates-and-csrs)
3. [Certificate chains and the trust store](#3-certificate-chains-and-the-trust-store)
4. [The complete TLS communication workflow](#4-the-complete-tls-communication-workflow)
5. [Rocky Linux and FreeIPA: which CA already exists?](#5-rocky-linux-and-freeipa-which-ca-already-exists)
6. [Install FreeIPA and create the CA](#6-install-freeipa-and-create-the-ca)
7. [Distribute and verify the CA certificate](#7-distribute-and-verify-the-ca-certificate)
8. [Kubernetes Pod as a TLS client](#8-kubernetes-pod-as-a-tls-client)
9. [LDAP, Keycloak, SSSD and JupyterHub](#9-ldap-keycloak-sssd-and-jupyterhub)
10. [Kubernetes workload as a TLS server](#10-kubernetes-workload-as-a-tls-server)
11. [Independent Kubernetes CA and other trust systems](#11-independent-kubernetes-ca-and-other-trust-systems)
12. [Certificate lifecycle and production operations](#12-certificate-lifecycle-and-production-operations)
13. [Troubleshooting and deployment checklist](#13-troubleshooting-and-deployment-checklist)
14. [Summary and references](#14-summary-and-references)

---

## 1. The problem a CA solves

Imagine a Pod connects to `https://ipa01.hpc.example.org`. It must establish three things:

- **Confidentiality:** other parties cannot read the traffic.
- **Integrity:** other parties cannot silently modify it.
- **Authentication:** the remote endpoint really is the intended FreeIPA server, rather than an impostor.

Encryption alone does not establish server identity. An attacker could present their own public key and establish an encrypted connection with an unsuspecting client. The client therefore needs a reliable way to associate a public key with a server name.

A **Certificate Authority (CA)** is an entity trusted to make that association. A CA signs a certificate that binds an identity (such as a DNS name) to a public key, subject to its issuance policies. **PKI** (Public Key Infrastructure) is the broader system of authorities, certificates, trust anchors, policies, key management, renewal and revocation.

A CA does not normally relay traffic or encrypt every message. It establishes trust in identities before communication takes place. Once issued, certificates can generally be verified locally without contacting the CA for each connection, although revocation checking may require additional information.

## 2. Keys, signatures, certificates and CSRs

### 2.1 Key pairs and digital signatures

A public/private key pair consists of a private key, which must be protected, and a public key, which can be distributed. A digital signature made with the private key can be verified with the corresponding public key.

Conceptually:

```text
Signer:    data + signing private key -> signature
Verifier:  data + signature + signing public key -> valid / invalid
```

A signature does not encrypt the data for confidentiality. It demonstrates that the signer possessed the appropriate private key and that the signed data has not been altered. The identity of that signer still depends on how its public key became trusted.

Modern TLS normally uses asymmetric cryptography to authenticate endpoints and establish shared session secrets, then symmetric authenticated encryption for application data. In TLS 1.3, the server's certificate private key normally signs handshake data rather than decrypting all application traffic.

### 2.2 The six objects you must distinguish

| Object | Typical filename | Contains | Must remain secret? |
|---|---|---|---|
| CA private key | Conceptually `ca.key` | Authority's signing key | **Yes — extremely sensitive** |
| CA certificate | `ca.crt` | CA identity, public key and signature | No; distribute with integrity protection |
| Server private key | `server.key`, `tls.key` | Server's own private key | **Yes** |
| Server certificate | `server.crt`, `tls.crt` | Server identity, public key, validity, issuer signature | No |
| Certificate Signing Request (CSR) | `server.csr` | Requested identity, public key, proof of possession | Normally no; protect request integrity |
| CA bundle | `ca-bundle.crt` | Multiple CA certificates | No; protect against unauthorized changes |

File extensions alone do not guarantee contents or encoding. FreeIPA typically manages its internal CA key through Dogtag/NSS rather than a loose file named `ca.key`.

A TLS server certificate is an X.509 data structure. It normally includes the subject, issuer, serial number, validity period, public key, key usage, extended key usage, Subject Alternative Name (SAN), and the issuer's signature. Modern hostname verification relies on the SAN; a Common Name by itself is not a robust replacement.

A CA certificate is also an X.509 certificate, with CA-specific constraints such as `CA:TRUE` and appropriate key usage. Its public key verifies certificates issued by that CA.

### 2.3 How a certificate is issued

```mermaid
sequenceDiagram
    participant S as Server / certificate requester
    participant CA as Certificate Authority
    participant C as TLS client
    Note over S: Generate server private key and public key
    S->>CA: CSR containing public key and requested identity
    Note over CA: Verify requester, identity and issuance policy
    Note over CA: Sign certificate with CA private key
    CA-->>S: Signed server certificate
    Note over S: Retain server private key locally
    Note over C: Obtain trusted CA certificate separately
    C->>S: Start TLS connection
    S-->>C: Present certificate and prove possession of server key
    Note over C: Verify trust chain, name and handshake signature
```

The CA needs the CSR, not the server's private key. The CSR's own signature proves possession of the requested key; the CA must separately authorize the requested identity. A CSR is not yet a trusted server certificate.

## 3. Certificate chains and the trust store

### 3.1 Root and intermediate CAs

```mermaid
flowchart TD
    R[Root CA certificate / trust anchor] -->|Signs| I[Intermediate CA certificate]
    I -->|Signs| L[Leaf server certificate]
    R2[Independent FreeIPA root CA] -->|Signs directly in this example| L2[FreeIPA HTTPS certificate]
```

A root CA commonly has a self-signed certificate. An intermediate CA is signed by a parent CA and may issue further certificates within its constraints. A leaf certificate identifies an endpoint and is not authorized to sign other certificates.

A root's self-signature alone does not make it trusted. Trust is established by installing its certificate as a trust anchor through a secure administrative process. A server sending its own root certificate during a handshake does not force the client to trust that root.

When a server uses an intermediate CA, it should present its leaf plus the required intermediate certificates; clients normally already hold the root. When a client trusts the correct root but the server omits an intermediate, validation may still fail.

### 3.2 Public CA versus private CA

| | Public Web PKI | Private PKI (e.g. FreeIPA) |
|---|---|---|
| Trust distribution | Root programs of OS/browser vendors | Your administrators |
| Main usage | Public HTTPS endpoints | Internal hosts and services |
| Trust by a new Pod | Depends on image/application public CA bundle | Usually must be added explicitly |
| Example | Let's Encrypt chain to a publicly trusted root | FreeIPA integrated root CA |

A private CA can provide cryptographically strong TLS. Its difference is the trust distribution model, not inherently weaker encryption. Public CAs cannot issue ordinary public TLS certificates for arbitrary private internal names; an organization can use publicly registered names and appropriate validation for eligible endpoints.

### 3.3 Trust store versus CA server

A **trust store** is a collection of certificates trusted for verification. A **CA server** holds or accesses signing keys and applies policies to issue certificates.

Rocky Linux's `ca-certificates` package provides a set of trusted CA certificates, not the private signing keys for those CAs. Installing that package does not create an issuing authority. Similarly, mounting a CA certificate in a Pod does not turn the Pod into a CA.

Typical Rocky Linux locations:

```text
/etc/pki/tls/certs/ca-bundle.crt                  # system CA bundle (compatibility symlink)
/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem  # generated file the symlink points to
/etc/pki/ca-trust/source/anchors/                 # locally added trust anchors (input)
```

Never edit the generated files under `extracted/` directly: add anchors to `source/anchors/` and run `update-ca-trust`, which regenerates them.

Applications can use an OS trust store, an application-specific store (for example, Java), a bundled set of roots (for example, Python certifi), or an explicitly configured CA file. These choices matter inside containers.

## 4. The complete TLS communication workflow

The example is HTTPS from a Kubernetes Pod to FreeIPA. Ordinary TLS authenticates the server; a client certificate is not needed for this example.

```mermaid
sequenceDiagram
    participant P as Application in Pod
    participant DNS as DNS resolver
    participant F as FreeIPA HTTPS server
    P->>DNS: Resolve ipa01.hpc.example.org
    DNS-->>P: FreeIPA IP address
    P->>F: TCP connection, TLS ClientHello (SNI, key share)
    F-->>P: TLS handshake, certificate chain, proof of key possession
    Note over P: Validate chain against local trust anchors, DNS SAN, time and policy
    Note over P,F: Complete key agreement and handshake authentication
    P->>F: Encrypted HTTP request
    F-->>P: Encrypted HTTP response
    Note over P,F: Application authentication and authorization occur as required
```

Simplified verification checklist:

1. Resolve the intended DNS name and reach the endpoint.
2. Check that the certificate chains to a locally trusted authority and that certificate signatures and constraints are valid.
3. Check that the certificate is valid at the current time.
4. Check that the requested hostname matches a DNS SAN (or an IP SAN when connecting by IP).
5. Check certificate purposes and algorithms, plus revocation information where the client is configured to enforce it.
6. Verify that the server possesses the private key corresponding to its certificate and finish the authenticated handshake.
7. Exchange encrypted application data.

The CA private key is not sent to the Pod, and the CA does not generate a new certificate for every connection. A single trusted CA certificate can validate many leaf certificates issued by that authority.

**TLS is not application authorization.** A verified HTTPS/LDAPS endpoint may still reject an unauthenticated or unauthorized caller. TLS success does not prove that the caller is a FreeIPA user, a member of an HPC project, or authorized to access CephFS.

### 4.1 One-way TLS and mutual TLS (mTLS)

| | Ordinary server-authenticated TLS | Mutual TLS |
|---|---|---|
| Server presents certificate and proves key possession | Yes | Yes |
| Client presents certificate and proves key possession | Normally no | Yes |
| Client trusts server's CA | Yes | Yes |
| Server trusts client's CA | Not for TLS client authentication | Yes |
| Application permissions still needed | As appropriate | As appropriate |

Do not issue client certificates to all Pods merely to connect to FreeIPA over HTTPS or LDAPS. Use mTLS only when both sides support it and the intended authentication model requires it.

## 5. Rocky Linux and FreeIPA: which CA already exists?

FreeIPA (called Identity Management or IdM in RHEL documentation) includes an integrated certificate system, **Dogtag PKI**, as well as LDAP, Kerberos and management services. Its installer can provision a CA and the certificates used internally by FreeIPA [1–3].

| Installation mode | CA preparation before installation | Suitable when |
|---|---|---|
| Integrated, self-signed root (default) | None; installer creates the authority | Independent internal HPC PKI |
| Integrated, externally signed CA (`--external-ca`) | Arrange for existing organizational CA to sign FreeIPA's CA CSR | Central PKI policy permits subordinate CA issuance |
| CA-less (no Dogtag CA). There is **no** `--no-ca` option: the mode is selected by supplying `--http-cert-file`, `--dirsrv-cert-file`, `--pkinit-cert-file` (or `--no-pkinit`) and `--ca-cert-file` | Supply appropriate external server certificates, private keys and CA chain | Organization manages service issuance separately |

An externally signed integrated CA still runs Dogtag and holds its own signing key; CA-less mode does not. In externally signed mode the installation is a two-stage process:

1. `ipa-server-install --external-ca` (add `--external-ca-type=ms-cs` when the parent is Microsoft AD CS) stops after writing the FreeIPA CA's CSR to `/root/ipa.csr`.
2. After the approved parent signs it, rerun the installer with the option repeated, once for the newly signed FreeIPA CA certificate and once for the parent chain: `ipa-server-install --external-cert-file=/root/ipa.crt --external-cert-file=/root/parent-ca-chain.crt`.

Do not give the parent CA's private key to FreeIPA. Use the exact instructions in [1] if that architecture is mandated.

A CA-less installation, for comparison (certificate files may be PKCS#12 or PEM certificate plus key; the installer prompts for the private-key PINs, so do not put them on the command line):

```bash
sudo ipa-server-install \
  --hostname=ipa01.hpc.example.org \
  --domain=hpc.example.org \
  --realm=HPC.EXAMPLE.ORG \
  --http-cert-file=/root/ipa01-http.p12 \
  --dirsrv-cert-file=/root/ipa01-ldap.p12 \
  --no-pkinit \
  --ca-cert-file=/root/org-ca-chain.crt
```

The HTTP and LDAP certificates plus `--ca-cert-file` must together form the full chain to the issuing root. Without `--pkinit-cert-file` or `--no-pkinit`, a CA-less install is rejected.

**Recommended example:** integrated self-signed FreeIPA CA on the Rocky Linux VM. Before adopting it in production, ask the university's PKI/security team whether private roots or delegated subordinate CAs are permitted. Ordinary externally issued HTTPS leaf certificates are not interchangeable with CA certificates.

## 6. Install FreeIPA and create the CA

### 6.1 Example topology and prerequisites

| Item | Example value (replace before use) |
|---|---|
| FreeIPA VM | `ipa01.hpc.example.org` |
| IP address | `192.0.2.10` (documentation-only address) |
| IPA DNS domain | `hpc.example.org` |
| Kerberos realm | `HPC.EXAMPLE.ORG` |
| Existing authoritative DNS | Managed outside FreeIPA |
| Kubernetes test namespace | `pki-demo` |

Use a clean Rocky Linux 9 VM, a stable IP, sufficient resources (at least 4 GB RAM with the integrated CA, more for large directories), SELinux enforcing, working package repositories, and synchronized time. A stable, lowercase FQDN must resolve correctly from the VM and intended clients; it must not equal the DNS domain itself. Configure forward and reverse DNS using your existing DNS service. Keep IPv6 enabled in the kernel (an IPv6 network is not required, but FreeIPA services need the IPv6 stack, at least on loopback). `/etc/hosts` must not map the FQDN to `127.0.0.1`. Avoid installing FreeIPA on an ephemeral Pod or changing its hostname after installation. Review the release-specific requirements in [1].

On the VM:

```bash
sudo hostnamectl set-hostname ipa01.hpc.example.org
hostname -f                                   # must print the FQDN
getent ahostsv4 ipa01.hpc.example.org         # resolver view (includes /etc/hosts)
# Replace IP with the real address; install bind-utils if dig is missing.
dig +short ipa01.hpc.example.org A            # DNS-only view: clients need this record
dig +short -x 192.0.2.10                      # reverse record must return the FQDN
sysctl net.ipv6.conf.lo.disable_ipv6          # expect 0
timedatectl status
chronyc tracking
```

`getent` can succeed from `/etc/hosts` alone, so also query DNS directly with `dig`: Pods and other clients do not see the VM's `/etc/hosts`.

### 6.2 Install packages and configure networking

```bash
sudo dnf update -y
sudo dnf install -y ipa-server ipa-healthcheck ca-certificates bind-utils
rpm -q ipa-server ipa-healthcheck ca-certificates
```

`ipa-server-dns` is not needed because DNS stays external. If a kernel update requires a reboot, complete it before proceeding. Check the active firewall zone and open only the necessary IPA service ports to authorized client networks. For a standard installation using firewalld and external DNS, the predefined IPA service is useful. On a default Rocky Linux install the active zone is usually `public`; adding the service to a zone that has no interface or source bound to it has no effect.

```bash
sudo firewall-cmd --get-active-zones          # note the zone bound to the VM's interface
sudo firewall-cmd --info-service=freeipa-4    # http https kerberos kpasswd ldap ldaps
ZONE=public                                   # set to the active zone printed above
sudo firewall-cmd --permanent --zone="$ZONE" --add-service=freeipa-4
sudo firewall-cmd --reload
sudo firewall-cmd --zone="$ZONE" --list-services
```

To admit IPA traffic only from named client networks instead of everything in the interface zone, bind those networks to a dedicated source zone and do not add `freeipa-4` to the interface zone:

```bash
sudo firewall-cmd --permanent --new-zone=ipa-clients
sudo firewall-cmd --permanent --zone=ipa-clients --add-source=10.10.0.0/16   # example client/node network
sudo firewall-cmd --permanent --zone=ipa-clients --add-service=freeipa-4
sudo firewall-cmd --reload
```

Traffic from Pods usually leaves the cluster source-NATed to the node IP (CNI-dependent), so the source to allow is normally the Kubernetes node network, not the Pod CIDR.

HTTPS (443), HTTP (80 where required by IPA), LDAP/LDAPS (389/636), Kerberos (88 TCP/UDP) and Kerberos password change (464 TCP/UDP) are relevant to different IPA operations. Check the actual service definition and installer requirements; do not expose unnecessary ports publicly. DNS port 53 is additionally relevant when FreeIPA itself provides DNS. A Pod performing only HTTPS or LDAPS needs correspondingly narrower egress.

### 6.3 Install with the default integrated CA

```bash
sudo ipa-server-install \
  --hostname=ipa01.hpc.example.org \
  --domain=hpc.example.org \
  --realm=HPC.EXAMPLE.ORG
```

| Argument | Meaning |
|---|---|
| `--hostname` | FQDN of this server; must match forward and reverse DNS. It cannot be changed later. |
| `--domain` | IPA DNS domain (lowercase). |
| `--realm` | Kerberos realm, conventionally the domain in uppercase. It cannot be changed later. |
| (no `--setup-dns`) | Integrated BIND is not installed; DNS stays external. Answer `no` if the interactive installer asks. |

Follow the interactive prompts for Directory Manager and IPA admin passwords. Do not put passwords in shell history or Git, which means avoiding `-p`/`-a` together with `--unattended`. If the installer reports DNS or time problems, resolve them before continuing.

Decide the CA options that are fixed at installation time **before** the first run. All are optional; leaving them out gives the defaults shown:

| Option | Default | Why it matters |
|---|---|---|
| `--ca-subject` | `CN=Certificate Authority,O=HPC.EXAMPLE.ORG` | Subject DN of the root that every client will trust. |
| `--subject-base` | `O=HPC.EXAMPLE.ORG` | Base appended to the subject of every certificate FreeIPA issues. |
| `--ca-signing-algorithm` | `SHA256withRSA` | Signature algorithm of the CA certificate. |
| `--random-serial-numbers` | Off on early RHEL 9 releases; default on newer releases | Random Serial Numbers v3 (available from RHEL 9.1 / FreeIPA 4.10). It can only be chosen for a new CA. Check `ipa-server-install --help`. |
| `-N`, `--no-ntp` | Installer configures chrony | Use only if time synchronization is already centrally managed and verified. |

FreeIPA then creates its CA signing key and self-signed CA certificate, the Dogtag subsystem certificates (OCSP signing, audit signing, subsystem, Dogtag server), the IPA RA agent certificate, and service certificates for its Apache HTTPS, LDAP (389 Directory Server) and KDC PKINIT endpoints. These have distinct purposes and keys. No manual `openssl` root generation is required.

If using existing external DNS, create the additional IPA DNS records the installer requests (not just the server A/PTR records). These include the `_kerberos`/`_ldap` SRV records, the `_kerberos` TXT record and the `ipa-ca` A/AAAA record. `ipa-ca.hpc.example.org` is the name embedded in issued certificates for OCSP and CRL access, and it is also the ACME endpoint. For example, with an authenticated admin session:

```bash
kinit admin
ipa dns-update-system-records --dry-run --out ipa-dns-records.nsupdate
# After the DNS administrator has published them, check from a client:
dig +short SRV _ldap._tcp.hpc.example.org
dig +short SRV _kerberos._udp.hpc.example.org
dig +short ipa-ca.hpc.example.org
```

Review and transfer the generated records to the DNS administrator; verify the SRV records from clients. Do not blindly apply DNS updates to an unrelated zone.

### 6.4 Verify services and the newly generated CA

```bash
sudo ipactl status
sudo getcert list | grep -E 'Request ID|status:|subject:|expires:'
sudo ipa-healthcheck --failures-only
ls -l /etc/ipa/ca.crt
openssl x509 -in /etc/ipa/ca.crt -noout \
  -subject -issuer -dates -fingerprint -sha256
openssl x509 -in /etc/ipa/ca.crt -noout -text
# List every certificate in the file, not only the first one:
openssl crl2pkcs7 -nocrl -certfile /etc/ipa/ca.crt | \
  openssl pkcs7 -print_certs -noout
kinit admin && ipa ca-show ipa
```

In the default root setup, expect the CA subject and issuer to match, `CA:TRUE` in Basic Constraints, and `Certificate Sign, CRL Sign` in Key Usage. Every `getcert list` entry should report `status: MONITORING`. The file `/etc/ipa/ca.crt` (mode 0644) contains public CA certificate material. It may contain several certificates in externally signed or renewed-CA architectures. `openssl x509` displays only the first certificate of a multi-certificate bundle, so the `crl2pkcs7 | pkcs7 -print_certs` pipeline is used to list them all. The CA's actual signing key remains under Dogtag's protected management (NSS database under `/etc/pki/pki-tomcat/alias`).

Inspect the FreeIPA HTTPS endpoint from the VM:

```bash
openssl s_client \
  -connect ipa01.hpc.example.org:443 \
  -servername ipa01.hpc.example.org \
  -verify_hostname ipa01.hpc.example.org \
  -CAfile /etc/ipa/ca.crt \
  -verify_return_error -showcerts </dev/null
```

Expected: `Verify return code: 0 (ok)` on a successful connection.

| Argument | Purpose |
|---|---|
| `-connect host:port` | TCP endpoint to test. |
| `-servername` | Sends SNI so the server can select the right certificate; it does **not** check the name. |
| `-verify_hostname` | Checks the certificate's DNS SAN against this name (OpenSSL error 62 `hostname mismatch` if wrong). |
| `-CAfile` | Trust anchor(s) to verify against, instead of relying on the default store. |
| `-verify_return_error` | Aborts the handshake on any verification error; without it s_client only reports the error and continues. |
| `-showcerts` | Prints every certificate the server sends, to check the presented chain. |
| `</dev/null` | Closes stdin so the command exits after the handshake. |

## 7. Distribute and verify the CA certificate

### 7.1 Bootstrap trust securely

The first trusted copy of the CA certificate is critical. Do not download it from an unverified HTTPS endpoint and immediately trust it. Obtain it from an authenticated administrative channel (e.g. SSH with a verified host key or the VM console), and compare its SHA-256 fingerprint with the one obtained on the FreeIPA VM through a trusted channel.

On an administration workstation (assumes authorized SSH access and readable CA file):

```bash
scp ipaadmin@ipa01.hpc.example.org:/etc/ipa/ca.crt ./freeipa-ca.crt
openssl x509 -in ./freeipa-ca.crt -noout -fingerprint -sha256
```

Compare the fingerprint before proceeding. If distributing a multi-certificate CA bundle, authenticate the entire bundle and verify each intended trust anchor; do not rely only on the first fingerprint.

Test without modifying your OS trust store:

```bash
curl -sS --cacert ./freeipa-ca.crt \
  https://ipa01.hpc.example.org/ipa/ui/ -o /dev/null -w '%{http_code}\n'
echo "curl exit code: $?"
```

An HTTP response (including a redirect or an authentication error) demonstrates the TLS connection succeeded if curl itself exits with code 0. A certificate failure prints `000` and exits with code 60. Success does not establish a FreeIPA login.

### 7.2 Optional: install system-wide trust on managed clients

Rocky Linux:

```bash
sudo install -m 0644 ./freeipa-ca.crt \
  /etc/pki/ca-trust/source/anchors/freeipa-ca.crt
sudo update-ca-trust extract
trust list --filter=ca-anchors | grep -A3 -i 'Certificate Authority'
```

Ubuntu/Debian (for a single PEM certificate; split bundles into individual `.crt` files if needed):

```bash
sudo install -m 0644 ./freeipa-ca.crt \
  /usr/local/share/ca-certificates/freeipa-ca.crt
sudo update-ca-certificates
```

Test using `curl https://ipa01.hpc.example.org/ipa/ui/`. Applications with independent trust stores may need separate configuration. Adding a private CA globally extends what the machine trusts, so do this only on approved systems. Prefer application-specific trust where broad trust is unnecessary.

A fully enrolled FreeIPA client (`ipa-client-install`) normally configures IPA trust and identity integration as part of enrollment. It writes `/etc/ipa/ca.crt` and adds the IPA CA to the system store, and `ipa-certupdate` later refreshes them after a CA renewal. Do not also add a manual anchor on such hosts. Installing a CA certificate alone does not enroll the host, configure SSSD, or acquire a Kerberos keytab.

## 8. Kubernetes Pod as a TLS client

This is the most common requirement for the proposed HPC cluster: a Pod connects to a FreeIPA server outside Kubernetes. The Pod needs the trusted **public CA certificate**, not a new server certificate, CA key or Kubernetes client certificate.

```mermaid
flowchart LR
    subgraph VM[Rocky Linux VM]
      CA[Dogtag CA signing key protected]
      IPA[FreeIPA HTTPS / LDAPS]
      CAC[Public IPA CA certificate]
      CA -->|Signs leaf certificate| IPA
    end
    CAC -->|Authenticated administrative copy| CM
    subgraph K8S[Kubernetes]
      CM[Namespace ConfigMap freeipa-ca] -->|Read-only volume| POD[Client Pod / application trust store]
    end
    POD -->|TLS connection| IPA
    IPA -->|Leaf certificate and proof of key possession| POD
```

### 8.1 Create a namespace and a ConfigMap

Run on the administrator machine, with the correct Kubernetes context and the verified CA certificate from section 7:

```bash
kubectl config current-context
kubectl create namespace pki-demo --dry-run=client -o yaml | kubectl apply -f -
kubectl label namespace pki-demo \
  pod-security.kubernetes.io/enforce=restricted --overwrite
kubectl -n pki-demo create configmap freeipa-ca \
  --from-file=ca.crt=./freeipa-ca.crt \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl -n pki-demo get configmap freeipa-ca
# The stored copy must have the fingerprint verified in section 7.1:
kubectl -n pki-demo get configmap freeipa-ca -o jsonpath='{.data.ca\.crt}' | \
  openssl x509 -noout -fingerprint -sha256
```

| Argument | Purpose |
|---|---|
| `--from-file=ca.crt=./freeipa-ca.crt` | Key name `ca.crt` inside the ConfigMap, then `=`, then the local source file. The key becomes the file name in the Pod. |
| `--dry-run=client -o yaml \| kubectl apply -f -` | Renders the object locally and applies it, so the same command creates it the first time and updates it later. |
| `pod-security.kubernetes.io/enforce=restricted` | Pod Security Admission rejects Pods that do not meet the restricted profile; the test Pod below complies. |
| `jsonpath='{.data.ca\.crt}'` | Reads the stored key back; the dot in the key name must be escaped. |

The namespace command is idempotent. The ConfigMap is not confidential; the critical property is that unauthorized users cannot modify it. Protect its write access with RBAC. A ConfigMap is namespaced, so repeat the managed distribution in each namespace that requires trust. For many namespaces, a controller such as cert-manager's trust-manager (a `Bundle` resource) can publish one verified bundle into selected namespaces, so you do not copy it by hand.

### 8.2 Create a test Pod

Save the following as `ca-test-pod.yaml`. The curl image tag is an example, not a claim that it is the latest; use your approved image and pin a verified digest for production.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: ca-test
  namespace: pki-demo
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  containers:
    - name: curl
      image: curlimages/curl:8.12.1
      command: ["/bin/sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        runAsNonRoot: true
        runAsUser: 100        # numeric UID required: the image's USER is the name "curl_user"
        runAsGroup: 101
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
        seccompProfile:
          type: RuntimeDefault
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      volumeMounts:
        - name: freeipa-ca
          mountPath: /etc/freeipa-ca
          readOnly: true
  volumes:
    - name: freeipa-ca
      configMap:
        name: freeipa-ca
        items:
          - key: ca.crt
            path: ca.crt
```

```bash
kubectl apply -f ca-test-pod.yaml
kubectl -n pki-demo wait --for=condition=Ready pod/ca-test --timeout=120s
kubectl -n pki-demo exec ca-test -- ls -lL /etc/freeipa-ca
```

Why `runAsUser` is set: `runAsNonRoot: true` alone makes kubelet check the image's `USER`. `curlimages/curl` declares it by name (`curl_user`, UID 100), and kubelet cannot prove a name is non-root, so the Pod would fail with `CreateContainerConfigError: container has runAsNonRoot and image has non-numeric user`. Any non-zero numeric UID works, because the mounted CA file is world-readable. `ls -lL` follows the `..data` symlinks that ConfigMap volumes use.

The application now has a file containing the public trust anchor. Merely mounting it has **not** yet changed curl's default trust store.

### 8.3 Compare before and after explicit trust

First try default trust:

```bash
kubectl -n pki-demo exec ca-test -- \
  curl -v --connect-timeout 5 --max-time 15 \
  https://ipa01.hpc.example.org/ipa/ui/ -o /dev/null
```

With a new private IPA root not present in the image trust store, expect certificate verification to fail with curl exit code 60. The OpenSSL reason is `unable to get local issuer certificate (20)` when the server sends only its leaf, or `self-signed certificate in certificate chain (19)` when it also sends the root. If it already succeeds, investigate whether the image already trusts the root or the endpoint uses another trusted certificate. A DNS failure or timeout is not a certificate failure.

Now explicitly use the trusted FreeIPA CA:

```bash
kubectl -n pki-demo exec ca-test -- \
  curl -v --connect-timeout 5 --max-time 15 \
  --cacert /etc/freeipa-ca/ca.crt \
  https://ipa01.hpc.example.org/ipa/ui/ -o /dev/null
```

Expected: certificate verification succeeds and the HTTP server responds. Do not use `curl -k` or disable certificate checks as a solution.

### 8.4 How real applications consume trust

| Application | Example trust configuration | Replaces or adds to default roots? |
|---|---|---|
| curl | `--cacert /etc/freeipa-ca/ca.crt` or env `CURL_CA_BUNDLE` | Replaces |
| Python Requests | `requests.get(url, verify="/etc/freeipa-ca/ca.crt", timeout=10)` or env `REQUESTS_CA_BUNDLE` | Replaces certifi roots |
| Python standard library | `ssl.create_default_context(cafile=...)` trusts **only** that file; the additive pattern is shown below | Replaces (with `cafile=`) |
| OpenSSL-based programs, Go on Linux | env `SSL_CERT_FILE=<bundle>` (Go also reads `SSL_CERT_DIR`) | Replaces the default bundle file, so point it at a combined bundle |
| Node.js | env `NODE_EXTRA_CA_CERTS=/etc/freeipa-ca/ca.crt` | Adds |
| Keycloak (24+) | `KC_TRUSTSTORE_PATHS=/etc/freeipa-ca/ca.crt` | Adds to the JVM default truststore |
| OpenLDAP client | `TLS_CACERT /etc/freeipa-ca/ca.crt` and `TLS_REQCERT demand` (env `LDAPTLS_CACERT`, `LDAPTLS_REQCERT`) | Replaces |
| Generic Java application | PKCS#12 truststore built with `keytool`, passed as `-Djavax.net.ssl.trustStore=...` | Replaces, unless you start from a copy of `cacerts` |

For Java, build the truststore from a copy of the JDK's `cacerts` so public roots stay available. The password is read from an environment variable rather than typed on the command line:

```bash
cp "$JAVA_HOME/lib/security/cacerts" ./truststore.p12
keytool -importcert -noprompt -alias freeipa-ca \
  -file ./freeipa-ca.crt -keystore ./truststore.p12 \
  -storetype PKCS12 -storepass:env TRUSTSTORE_PASS
# JVM options for the application:
#   -Djavax.net.ssl.trustStore=/path/truststore.p12 -Djavax.net.ssl.trustStoreType=PKCS12
```

The default `cacerts` password is the publicly known `changeit`. If you keep it, the truststore is protected only by its file permissions and by who can write its ConfigMap or Secret.

Some explicit CA-file settings replace rather than extend default public roots. If the same process needs public HTTPS and FreeIPA, retain its original public roots and add the IPA certificate, or scope the explicit CA file to the IPA connection only. Do not overwrite the entire system CA bundle with a single IPA CA certificate.

For Python, an additive standard-library example is:

```python
import ssl
import urllib.request

context = ssl.create_default_context()
context.load_verify_locations(cafile="/etc/freeipa-ca/ca.crt")
with urllib.request.urlopen(
    "https://ipa01.hpc.example.org/ipa/ui/", context=context, timeout=10
) as response:
    print(response.status)
```

Alternative production pattern: build a managed container image that adds the approved CA to its normal trust store, or use an init container to build a combined trust bundle in an `emptyDir` from the correct base trust store. The main container must actually consume that bundle. Updating a Kubernetes node's CA store does **not** automatically update every container image or running application.

Init-container fragment (Pod spec; use the **same base image** as the application so the system bundle path is right. It is `/etc/ssl/certs/ca-certificates.crt` on Debian, Ubuntu and Alpine, and `/etc/pki/tls/certs/ca-bundle.crt` on RHEL, UBI and Rocky):

```yaml
initContainers:
  - name: build-trust-bundle
    image: registry.example.org/my-app:1.0      # same base image as the app
    command: ["/bin/sh", "-c"]
    args:
      - cat /etc/ssl/certs/ca-certificates.crt /etc/freeipa-ca/ca.crt > /trust/ca-bundle.crt
    volumeMounts:
      - { name: freeipa-ca, mountPath: /etc/freeipa-ca, readOnly: true }
      - { name: trust, mountPath: /trust }
containers:
  - name: app
    image: registry.example.org/my-app:1.0
    env:
      - { name: SSL_CERT_FILE, value: /trust/ca-bundle.crt }
      - { name: REQUESTS_CA_BUNDLE, value: /trust/ca-bundle.crt }
    volumeMounts:
      - { name: trust, mountPath: /trust, readOnly: true }
volumes:
  - name: freeipa-ca
    configMap: { name: freeipa-ca }
  - name: trust
    emptyDir: {}
```

The combined bundle is built once at Pod start. After a CA ConfigMap change, restart the workload to rebuild it.

### 8.5 Network requirements

The Pod must resolve the FreeIPA FQDN through CoreDNS/upstream DNS, reach the VM over the CNI and network/firewall path, and be allowed egress by any NetworkPolicy. DNS resolution does not establish certificate trust. Conversely, correct CA trust cannot fix routing or DNS.

**DNS.** If the nodes' upstream resolvers do not already serve `hpc.example.org`, forward that zone explicitly. With Kubespray, use the `coredns_external_zones` variable, or `nodelocaldns_external_zones` when NodeLocal DNSCache is enabled (see the Kubespray DNS stack documentation). Check from inside the cluster:

```bash
kubectl -n pki-demo exec ca-test -- nslookup ipa01.hpc.example.org
```

**NetworkPolicy.** If the namespace uses default-deny egress, allow DNS and only the FreeIPA ports the workload needs. Example (adjust the DNS selector: Kubespray's CoreDNS Pods carry `k8s-app: kube-dns`, while NodeLocal DNSCache listens on a link-local address such as `169.254.25.10` and needs an `ipBlock` rule instead):

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-freeipa-egress
  namespace: pki-demo
spec:
  podSelector: {}                 # all Pods in the namespace
  policyTypes: ["Egress"]
  egress:
    - to:
        - ipBlock:
            cidr: 192.0.2.10/32   # FreeIPA VM
      ports:
        - { protocol: TCP, port: 443 }   # HTTPS / JSON-RPC
        - { protocol: TCP, port: 636 }   # LDAPS
        - { protocol: TCP, port: 389 }   # LDAP + StartTLS
        - { protocol: TCP, port: 80 }    # OCSP/CRL via ipa-ca, only if clients check revocation
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - { protocol: UDP, port: 53 }
        - { protocol: TCP, port: 53 }
```

Once any egress policy selects a Pod, all egress the policies do not list is denied, so add the workload's other destinations as well.

## 9. LDAP, Keycloak, SSSD and JupyterHub

### 9.1 LDAPS and StartTLS

FreeIPA provides directory services over LDAP. When an application needs directory data, use verified TLS either via LDAPS (636) or LDAP with mandatory StartTLS (389). Do not send passwords in plaintext LDAP or allow a fallback to unencrypted binds.

From a host with OpenSSL and the verified CA file:

```bash
openssl s_client -connect ipa01.hpc.example.org:636 \
  -servername ipa01.hpc.example.org \
  -verify_hostname ipa01.hpc.example.org \
  -CAfile ./freeipa-ca.crt -verify_return_error </dev/null

openssl s_client -starttls ldap -connect ipa01.hpc.example.org:389 \
  -servername ipa01.hpc.example.org \
  -verify_hostname ipa01.hpc.example.org \
  -CAfile ./freeipa-ca.crt -verify_return_error </dev/null
```

If using `ldapsearch` from a container that has OpenLDAP tools and the CA mount, an anonymous root DSE query can test protocol connectivity without using credentials (server policy may restrict it):

```bash
LDAPTLS_CACERT=/etc/freeipa-ca/ca.crt LDAPTLS_REQCERT=demand \
  ldapsearch -x -H ldaps://ipa01.hpc.example.org:636 \
  -b '' -s base '(objectClass=*)' namingContexts
```

| Argument | Purpose |
|---|---|
| `LDAPTLS_CACERT` / `LDAPTLS_REQCERT=demand` | Per-command equivalents of `TLS_CACERT` / `TLS_REQCERT` in `ldap.conf`; `demand` aborts when the certificate is not trusted or the name does not match. |
| `-x` | Simple authentication (here anonymous, because no `-D` is given). |
| `-H ldaps://host:636` | LDAP URI; `ldaps://` means TLS from the first byte. |
| `-b '' -s base` | Search the root DSE (empty base, scope base). |
| `'(objectClass=*)' namingContexts` | Filter that matches everything, and the single attribute to return. |
| `-ZZ` (StartTLS variant) | Issue StartTLS and **fail** if it does not succeed (`-Z` alone would continue unencrypted). |

For StartTLS use `-H ldap://ipa01.hpc.example.org:389 -ZZ` instead. Application LDAP authentication/queries subsequently require the appropriate bind or SASL identity and permissions. Store any bind credentials in a protected Secret or external secret manager, not in the CA ConfigMap.

FreeIPA's directory layout, for `hpc.example.org`:

| Item | DN |
|---|---|
| Base DN | `dc=hpc,dc=example,dc=org` |
| Users | `cn=users,cn=accounts,dc=hpc,dc=example,dc=org` |
| Groups | `cn=groups,cn=accounts,dc=hpc,dc=example,dc=org` |
| Service bind accounts | `uid=<name>,cn=sysaccounts,cn=etc,dc=hpc,dc=example,dc=org` |

Applications that need an authenticated bind should use a dedicated system account, not a person's account or `cn=Directory Manager`. One way to create one on the IPA server, entering the LDIF on standard input:

```bash
ldapmodify -H ldaps://ipa01.hpc.example.org -x -D 'cn=Directory Manager' -W <<'EOF'
dn: uid=keycloak,cn=sysaccounts,cn=etc,dc=hpc,dc=example,dc=org
changetype: add
objectclass: account
objectclass: simplesecurityobject
uid: keycloak
userPassword: REPLACE-WITH-GENERATED-SECRET
passwordExpirationTime: 20380119031407Z
nsIdleTimeout: 0
EOF
```

Replace the placeholder with a generated secret and do not keep it in shell history or scripts; store it only in the consumer's Secret. Newer FreeIPA releases may provide dedicated system-account commands, so check the release documentation first.

### 9.2 Keycloak (only if needed)

If Keycloak provides OIDC and obtains user/group information through FreeIPA LDAP, Keycloak must trust the LDAP endpoint's CA. A fragment of its container configuration (merge into the actual Deployment/Helm configuration):

```yaml
# Pod template spec fragment; ConfigMap must exist in this namespace.
containers:
  - name: keycloak
    env:
      - name: KC_TRUSTSTORE_PATHS
        value: /etc/freeipa-ca/ca.crt
    volumeMounts:
      - name: freeipa-ca
        mountPath: /etc/freeipa-ca
        readOnly: true
volumes:
  - name: freeipa-ca
    configMap:
      name: freeipa-ca
```

Configure LDAP federation to use `ldaps://ipa01.hpc.example.org:636` or mandatory StartTLS as supported by the deployed version. Verify LDAP connectivity and authentication separately. Keycloak always checks hostnames strictly on LDAP TLS connections; the `tls-hostname-verifier` option covers outgoing HTTPS and SMTP only, and must not be set to `ANY` [8]. This fragment is not a complete Keycloak installation or Helm values file.

Typical LDAP user-federation settings for FreeIPA (Keycloak admin console, User federation, LDAP):

| Setting | Value |
|---|---|
| Vendor | Red Hat Directory Server |
| Connection URL | `ldaps://ipa01.hpc.example.org:636` |
| Use Truststore SPI | On (uses `KC_TRUSTSTORE_PATHS`) |
| Bind type / Bind DN | `simple` / `uid=keycloak,cn=sysaccounts,cn=etc,dc=hpc,dc=example,dc=org` |
| Edit mode | `READ_ONLY` (FreeIPA stays the source of truth) |
| Users DN | `cn=users,cn=accounts,dc=hpc,dc=example,dc=org` |
| Username / RDN LDAP attribute | `uid` / `uid` |
| UUID LDAP attribute | `ipaUniqueID` |
| User object classes | `inetOrgPerson, organizationalPerson` |
| Group mapper | `group-ldap-mapper`, Groups DN `cn=groups,cn=accounts,dc=hpc,dc=example,dc=org`, membership attribute `member` (type `DN`) |

Keycloak's HTTPS certificate for its own OIDC endpoint can be issued by another CA. JupyterHub must trust the CA of the actual OIDC endpoint it contacts; it does not automatically need the FreeIPA CA just because Keycloak uses FreeIPA behind the scenes. If that endpoint uses a private CA, give the Hub Pod a combined bundle through `SSL_CERT_FILE`, using the init-container pattern in section 8.4.

If JupyterHub authenticates directly against FreeIPA LDAP instead (`jupyterhub-ldapauthenticator` 2.x), certificate validation must be switched on explicitly. The underlying `ldap3` library defaults to `validate=ssl.CERT_NONE`:

```python
# jupyterhub_config.py fragment (ldapauthenticator >= 2.0)
import ssl
c.JupyterHub.authenticator_class = "ldapauthenticator.LDAPAuthenticator"
c.LDAPAuthenticator.server_address = "ipa01.hpc.example.org"
c.LDAPAuthenticator.tls_strategy = "on_connect"   # LDAPS 636; "before_bind" = StartTLS on 389
c.LDAPAuthenticator.tls_kwargs = {
    "ca_certs_file": "/etc/freeipa-ca/ca.crt",
    "validate": ssl.CERT_REQUIRED,
}
c.LDAPAuthenticator.bind_dn_template = [
    "uid={username},cn=users,cn=accounts,dc=hpc,dc=example,dc=org",
]
```

Never use `tls_strategy = "insecure"`. The deprecated 1.x option `use_ssl` maps to `tls_strategy = "on_connect"`.

If an upstream platform already provides authentication/OIDC and FreeIPA is only used for POSIX identities or project groups, a separate Keycloak installation may not be necessary. Choose based on the actual identity flows, not on the existence of the FreeIPA CA.

### 9.3 SSSD, Slurm and Linux identities

SSSD can obtain POSIX user/group information from FreeIPA and participate in its authentication policies. An enrolled host usually receives the IPA CA configuration and host credentials through `ipa-client-install`. A container that performs its own IPA/SSSD integration requires appropriate identity configuration, TLS trust and, where required, Kerberos credentials/keytabs; the CA file alone is insufficient.

A non-enrolled SSSD configuration that uses the plain `ldap` provider needs `ldap_tls_cacert = /etc/freeipa-ca/ca.crt` and `ldap_tls_reqcert = demand` in `sssd.conf`.

Do not blindly enroll each short-lived Jupyter or Slurm Pod as a distinct IPA host, or copy a privileged host keytab into all user Pods. Establish a controlled identity integration design with stable identities and least privilege. Also note that a host's NSS/SSSD configuration does not automatically become the NSS configuration of every container.

For shared CephFS homes, align UID/GID mappings across Slurm and Jupyter workloads and enforce filesystem permissions and CephX authorization separately. The FreeIPA CA does not mount filesystems, grant project membership, or replace CephX or Slurm's authentication mechanisms.

## 10. Kubernetes workload as a TLS server

Sections 6–9 covered a Pod consuming an existing FreeIPA-issued server certificate. Now reverse the relationship: an internal web application running in Kubernetes needs its own FreeIPA-issued HTTPS certificate. This is **optional**, not a requirement for Pods to access FreeIPA.

### 10.1 Example architecture

```mermaid
flowchart LR
    W[Secure certificate requester] -->|CSR: public key and DNS name| F[FreeIPA CA]
    F -->|Signed leaf certificate| W
    W -->|Leaf certificate and workload private key| S[Kubernetes TLS Secret]
    S --> T[Ingress controller or TLS-enabled Pod]
    C[Client with trusted FreeIPA CA] -->|HTTPS to app.hpc.example.org| T
```

Assume an existing HTTPS-capable Ingress controller and application Service named `my-app` on port 80 in namespace `pki-demo`. The application DNS name `app.hpc.example.org` must resolve to the ingress address; the actual certificate identity is this stable service name, not a transient Pod IP.

### 10.2 Generate a workload key and CSR

Run from a secured administration environment; keep the private key there until securely importing it into Kubernetes. In a production issuance workflow, prefer generating the private key at its intended destination or through an approved controller.

```bash
umask 077
openssl req -new -newkey rsa:3072 -nodes \
  -keyout app.key -out app.csr \
  -subj '/CN=app.hpc.example.org' \
  -addext 'subjectAltName=DNS:app.hpc.example.org'
openssl req -in app.csr -noout -verify -text
```

| Argument | Purpose |
|---|---|
| `umask 077` | New files (the key) are created readable by the owner only. |
| `req -new -newkey rsa:3072` | Create a new CSR and, in the same step, a new 3072-bit RSA key. |
| `-nodes` | Do not encrypt the private key (needed for unattended TLS). OpenSSL 3 prefers the new spelling `-noenc`; both work. |
| `-keyout` / `-out` | Private key file / CSR file. |
| `-subj '/CN=…'` | Subject. FreeIPA's default profile keeps the CN and appends its subject base, so the issued subject is `CN=app.hpc.example.org,O=HPC.EXAMPLE.ORG`. |
| `-addext 'subjectAltName=DNS:…'` | Requested SAN; clients match the hostname against the SAN. |
| `req -in app.csr -noout -verify -text` | Checks the CSR's self-signature (proof of possession) and prints the request. |

Here `-nodes` creates an unencrypted private key for unattended TLS use; protect it with restrictive permissions and secure storage. Do not commit it to Git or send it to the CA.

### 10.3 Authorize the name and request issuance

Run the following on an IPA-admin CLI environment with access to `app.csr` (copy only the CSR there if using a separate machine). First ensure the DNS name exists and that creation of the IPA identity is authorized. For a new name, register the logical host/service once:

```bash
kinit admin
ipa host-add app.hpc.example.org --desc="Kubernetes ingress name (not an enrolled host)"
ipa service-add HTTP/app.hpc.example.org
ipa cert-request app.csr \
  --principal=HTTP/app.hpc.example.org \
  --profile-id=caIPAserviceCert \
  --certificate-out=app.crt
```

| Argument | Purpose |
|---|---|
| `host-add <fqdn>` | Creates the host identity. With external DNS, IPA checks that the name has an A/AAAA record. Use `--force` only if you deliberately publish DNS later. |
| `service-add HTTP/<fqdn>` | Creates the Kerberos service principal that the certificate is issued to. |
| `cert-request <csr-file>` | Submits the CSR file (positional argument). |
| `--principal` | Subject principal. Every DNS SAN in the CSR must match this principal's host (or a host the principal manages). |
| `--profile-id=caIPAserviceCert` | Default TLS server profile, stated explicitly; the CA ACL `hosts_services_caIPAserviceCert` permits it. |
| `--certificate-out` | Writes the issued PEM certificate to a file. |

The IPA host/service entries authorize the identity; they do not mean the ingress controller or Pod is a fully enrolled IPA host. For an existing entry, use `ipa host-show` / `ipa service-show` instead of trying to add it again. The default certificate profile and CA ACLs must permit the request and its SAN. If issuance is rejected, inspect `ipa cert-request --help`, the service principal, certificate profile and CA ACLs; do not weaken policy to force issuance. In production delegate narrow enrollment permissions rather than use `admin` for recurring issuance [3, 5]. A common pattern is one enrolled certificate host that may manage only the services it renews. That host can then request and auto-renew them with certmonger (`ipa-getcert request`) using its own keytab:

```bash
ipa service-add-host HTTP/app.hpc.example.org --hosts=certops.hpc.example.org
```

Return the signed certificate to the protected key workspace, then verify both trust and hostname:

```bash
openssl x509 -in app.crt -noout -subject -issuer -dates -ext subjectAltName
openssl verify -purpose sslserver -verify_hostname app.hpc.example.org \
  -CAfile ./freeipa-ca.crt app.crt
# These two public-key hashes must match:
openssl pkey -in app.key -pubout -outform DER | openssl dgst -sha256
openssl x509 -in app.crt -pubkey -noout | \
  openssl pkey -pubin -outform DER | openssl dgst -sha256
```

`-purpose sslserver` requires the serverAuth extended key usage. `-verify_hostname` checks the SAN; a wrong name gives `error 62 … hostname mismatch`. The two hashes prove that `app.crt` belongs to `app.key`.

For an intermediate-signed leaf, provide the necessary intermediate chain to verification and the serving endpoint. The self-signed IPA-root example needs only its direct-issued leaf as the server chain. Confirm the issued certificate, not just the CSR, contains the required SAN.

### 10.4 Store the leaf certificate and workload key as a TLS Secret

```bash
kubectl -n pki-demo create secret tls app-tls \
  --cert=app.crt --key=app.key
# Renewal later: same arguments, rendered and applied so the existing Secret is updated
kubectl -n pki-demo create secret tls app-tls \
  --cert=app.crt --key=app.key --dry-run=client -o yaml | kubectl apply -f -
shred -u app.key   # once the Secret is confirmed, remove the workstation copy
```

Kubernetes stores these under `tls.crt` and `tls.key` in a `kubernetes.io/tls` Secret. For a chain with intermediates, use a PEM file containing leaf first, followed by necessary intermediates. Do not include the CA signing private key. Kubernetes Secrets are base64-encoded in API representations, not automatically encrypted merely because they are called Secrets; enable encryption at rest where required, protect etcd backups, and restrict Secret access.

### 10.5 Use the certificate at an Ingress endpoint

Example `app-ingress.yaml` (requires an existing Service and controller; replace `nginx` with the actual installed ingress class from `kubectl get ingressclass`).

Note: the community **Ingress NGINX** controller was retired in March 2026 and no longer receives security fixes. For new deployments, use a maintained Ingress controller or the Gateway API (example after the Ingress). The `Ingress` resource itself remains a stable Kubernetes API.

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: my-app
  namespace: pki-demo
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - app.hpc.example.org
      secretName: app-tls
  rules:
    - host: app.hpc.example.org
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: my-app
                port:
                  number: 80
```

```bash
kubectl apply -f app-ingress.yaml
kubectl -n pki-demo get ingress my-app          # ADDRESS shows the ingress IP
curl --cacert ./freeipa-ca.crt https://app.hpc.example.org/
# Before DNS is published, pin the name to the ingress IP for a test (TLS name checks still apply):
curl --cacert ./freeipa-ca.crt \
  --resolve app.hpc.example.org:443:198.51.100.20 https://app.hpc.example.org/
```

Gateway API equivalent (requires an installed Gateway API implementation; replace the class name):

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: app-gw
  namespace: pki-demo
spec:
  gatewayClassName: example-gateway-class
  listeners:
    - name: https
      protocol: HTTPS
      port: 443
      hostname: app.hpc.example.org
      tls:
        mode: Terminate
        certificateRefs:
          - kind: Secret
            name: app-tls
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: my-app
  namespace: pki-demo
spec:
  parentRefs:
    - name: app-gw
      sectionName: https
  hostnames: ["app.hpc.example.org"]
  rules:
    - backendRefs:
        - name: my-app
          port: 80
```

The client verifies the ingress controller's certificate. This example terminates TLS at the ingress and forwards HTTP to the backend; it does not encrypt that internal leg. Configure backend TLS separately if end-to-end encryption is required.

Alternatively, a TLS-enabled application Pod can mount `app-tls` as a Secret volume (always read-only) and configure its own HTTPS listener to use the mounted `tls.crt`/`tls.key`. Mount only into the workload that needs the private key. If you restrict the file mode (for example `defaultMode: 0440`), set the Pod's `fsGroup` so the non-root process can still read the key. The TLS Secret itself does not start a TLS server.

### 10.6 Automating workload issuance

Manual issuance is appropriate for learning or a small number of certificates. For production, evaluate cert-manager with an approved compatible issuer/integration, or an explicitly configured FreeIPA ACME service where its policy and challenge support fit your environment. Installing FreeIPA alone does not make a generic cert-manager `Issuer` work automatically. Establish renewal, identity verification, Secret update and application reload procedures first. Never import the FreeIPA root signing key into a Kubernetes CA Issuer for convenience.

FreeIPA ACME sketch. FreeIPA 4.9+ includes an ACME service. Its support status has varied between RHEL releases (it was a Technology Preview in some), so check your release notes. ACME validates control of a name through HTTP-01 or DNS-01 challenges, not through IPA host/service entries. Review who can reach the endpoint and which names it will issue for.

```bash
# On a FreeIPA CA server
sudo ipa-acme-manage enable
sudo ipa-acme-manage status
curl --cacert /etc/ipa/ca.crt https://ipa-ca.hpc.example.org/acme/directory
```

```yaml
apiVersion: cert-manager.io/v1
kind: ClusterIssuer
metadata:
  name: freeipa-acme
spec:
  acme:
    server: https://ipa-ca.hpc.example.org/acme/directory
    caBundle: <base64 of the verified freeipa-ca.crt>   # trust for the ACME endpoint itself
    privateKeySecretRef:
      name: freeipa-acme-account-key                    # ACME account key, created by cert-manager
    solvers:
      - http01:
          ingress:
            ingressClassName: nginx                     # your controller's class
```

Generate the `caBundle` value with `base64 -w0 freeipa-ca.crt`. A `Certificate` resource (or an annotated Ingress) that references this issuer then makes cert-manager create and renew the `app-tls` Secret automatically. FreeIPA's ACME server must be able to reach the HTTP-01 challenge URL on the ingress.

## 11. Independent Kubernetes CA and other trust systems

Your cluster already has Kubernetes PKI for the API server and infrastructure. This is not the same as the FreeIPA CA. Kubernetes specifically advises against repurposing the `kube-root-ca.crt` trust bundle for arbitrary workload endpoints [6].

```mermaid
flowchart TD
    subgraph IPA[Identity PKI]
        IC[FreeIPA CA] --> IS[FreeIPA HTTPS / LDAP leaf certificates]
        IC --> WS[Optional internal application certificates]
    end
    subgraph KP[Kubernetes infrastructure PKI]
        KC[Kubernetes cluster CA] --> API[Kubernetes API server certificate]
        KC --> CC[Relevant Kubernetes client certificates]
    end
    subgraph O[Other identity systems]
        OIDC[OIDC issuer signing keys] --> JWT[Signed identity tokens]
        KRB[Kerberos KDC keys] --> KT[Kerberos tickets]
        CEPH[CephX credentials] --> STORAGE[Ceph authorization]
    end
    POD[Application Pod] -->|FreeIPA CA trust for HTTPS / LDAPS| IS
    POD -->|Kubernetes CA trust and API credentials if needed| API
```

| Object/system | Purpose | Typical location |
|---|---|---|
| FreeIPA CA trust | Verify IPA and other approved IPA-issued TLS endpoints | `/etc/ipa/ca.crt` or managed Pod CA mount |
| Kubernetes cluster CA trust | Verify Kubernetes API and applicable infrastructure endpoints | kubeconfig CA data; Pod `kube-root-ca.crt` bundle for API trust |
| Kubernetes service-account signing keys | Issue/verify service-account JWTs | Kubernetes control plane; distinct from TLS CA keys |
| Kubernetes service-account token | Authenticate workload to Kubernetes API | Projected volume when enabled |
| OIDC signing public keys (JWKS) | Verify OIDC/JWT token signatures | Identity provider JWKS endpoint; separate from TLS trust |
| Kerberos keytab | Authenticate a Kerberos principal | Protected host or service file |
| CephX key | Authenticate/authorize Ceph clients | Protected keyring or CSI Secret |

A typical Pod using a service account may have `/var/run/secrets/kubernetes.io/serviceaccount/ca.crt`, `token` and `namespace` (unless automount is disabled). The CA file there verifies Kubernetes API TLS; the token authenticates the caller. The test Pod above disables automount because it has no need to access the API.

Keep the Kubernetes PKI created by Kubespray separate. Do not replace its CA with the FreeIPA CA just to enable LDAP or HTTPS connections. Etcd and other infrastructure components may have additional separate CAs depending on the deployment. Browser-facing ingress can use the organization's existing trusted certificate chain while internal IPA connections use the IPA CA.

## 12. Certificate lifecycle and production operations

### 12.1 Renewal, replacement and revocation

| Event | Action | Does Pod CA trust need to change? |
|---|---|---|
| FreeIPA leaf renewal under same trusted CA | Obtain new leaf, deploy/reload service | Normally no |
| Workload leaf renewal | Renew certificate, update TLS Secret, reload consumer | Normally no |
| CA certificate renewal using same key | Follow supported CA renewal and trust distribution procedure | May be required, depending on old certificate validity and chain |
| CA key rotation / new root | Distribute overlapping old/new trust anchors, migrate leaves, remove old trust after validation | Yes |
| Compromised leaf private key | Revoke as appropriate, replace key and leaf, investigate exposure | Normally no |
| Compromised CA private key | Incident response, replace authority and affected chains, remove compromised trust | Yes, urgently under incident plan |

FreeIPA uses certmonger to track and renew many managed certificates. Manually issued application certificates stored in Kubernetes are not automatically tracked by FreeIPA's local certmonger simply because FreeIPA signed them [3, 5]. Renewal and reload must be arranged separately.

```bash
# On FreeIPA server:
sudo getcert list
sudo ipactl status
ipa config-show | grep -i 'CA renewal'        # which server renews the CA certificates
# CA certificate: a root needs a long lead time for trust redistribution (here 365 days):
openssl x509 -in /etc/ipa/ca.crt -noout -checkend 31536000 \
  && echo "CA valid for >1 year" || echo "CA expires within 1 year: plan renewal"
# Workload leaf: 30 days (2592000 s) is a reasonable alarm threshold:
openssl x509 -in app.crt -noout -checkend 2592000; openssl x509 -in app.crt -noout -dates -serial
```

`-checkend N` exits 0 if the certificate is still valid N seconds from now, and 1 otherwise, so it can drive monitoring.

Key lifecycle commands:

```bash
sudo ipa-cacert-manage renew              # renew the self-signed IPA CA certificate (same key)
sudo ipa-certupdate                       # on every enrolled server and client afterwards
ipa cert-find --subject=app.hpc.example.org      # note the serial number of the certificate
SERIAL=12345                                     # replace with that serial number
ipa cert-revoke "$SERIAL" --revocation-reason=1  # 1 = keyCompromise, 4 = superseded
```

After any CA renewal, also update every non-enrolled trust copy: the Kubernetes ConfigMaps (section 12.2), Java truststores, and container images that embed the CA.

Revocation may be published through CRLs or OCSP. FreeIPA advertises both under `http://ipa-ca.hpc.example.org/`, so clients that check revocation need DNS for `ipa-ca` and port 80 egress. Client enforcement depends on library and configuration. Do not assume that every HTTPS client rejects a revoked certificate automatically. Revocation does not replace expiry monitoring or private-key incident response.

### 12.2 Update the CA ConfigMap

When the approved CA bundle changes, distribute the verified new bundle to all required namespaces before switching dependent servers to a new root (use an overlap period for planned rotations where appropriate):

```bash
kubectl -n pki-demo create configmap freeipa-ca \
  --from-file=ca.crt=./freeipa-ca.crt \
  --dry-run=client -o yaml | kubectl apply -f -
```

Normal ConfigMap volume updates are eventually projected into Pods, but `subPath` mounts do not receive those updates. Applications may cache their trust stores and need a reload or rolling restart. Verify both file content and actual TLS connections after rotation [7]. The same principle applies to TLS Secrets and serving processes: updating the object alone does not guarantee that the server has reloaded it.

```bash
# The projected file inside a running Pod must show the new fingerprint(s)
kubectl -n pki-demo exec ca-test -- cat /etc/freeipa-ca/ca.crt | \
  openssl x509 -noout -fingerprint -sha256
# Restart consumers that cache trust or built a combined bundle at start-up
kubectl -n pki-demo rollout restart deployment/my-app     # replace my-app with each consumer
kubectl -n pki-demo rollout status deployment/my-app
```

For a planned CA rotation, put **both** old and new CA certificates in `ca.crt` during the overlap. Remove the old one only after every server presents a leaf from the new CA.

### 12.3 Backups, availability and access

- Use supported FreeIPA backup/restore procedures and test recovery. `sudo ipa-backup` takes a full backup, which briefly stops IPA services. `sudo ipa-backup --data --online` backs up directory data only and keeps services running. Archives go to `/var/lib/ipa/backup/`, and `--gpg` encrypts them. Protect backups because full backups contain the CA signing key and other identity secrets. The public `ca.crt` file cannot restore a lost signing key.
- For production, consider multiple CA-enabled FreeIPA replicas (`ipa-replica-install --setup-ca`, or `ipa-ca-install` on an existing replica). Monitor certificate renewal and replication (`ipa-healthcheck`), and document the CA renewal server role (`ipa config-show`), the CRL generation server (`ipa-crlgen-manage status`) and the recovery process.
- Keep CA keys under Dogtag's protection; never place them in Git, ordinary ConfigMaps or user Pods.
- Use least-privilege certificate issuance roles, monitor expiry and audit changes to trust anchors.
- With Ansible, manage the verified public CA bundle, explicit application trust configuration, DNS checks, ConfigMap creation and rollout verification. Store credentials using approved secret management, not plaintext inventory. Apply the same trust policy consistently to Slurm and JupyterHub components that actually contact IPA.

## 13. Troubleshooting and deployment checklist

| Symptom | Likely layer | First action |
|---|---|---|
| Could not resolve host | DNS | Check Pod DNS, upstream DNS and server record |
| Connection refused or timeout | Network/service | Check routing, firewall, NetworkPolicy and listener |
| `unable to get local issuer certificate` (20) / curl exit 60 | CA chain/trust | Check trusted root and missing intermediates |
| `self-signed certificate in certificate chain` (19) | CA trust | Server sent the root, but the client does not trust it: supply the IPA CA |
| Go: `x509: certificate signed by unknown authority`; Java: `PKIX path building failed` | Application trust store | Configure that runtime's trust (section 8.4) |
| Hostname mismatch (OpenSSL error 62) | Certificate identity | Use correct FQDN; inspect issued SAN |
| Pod `CreateContainerConfigError`: `image has non-numeric user` | Pod security context | Set a numeric `runAsUser` (section 8.2) |
| `ipa cert-request` denied / SAN rejected | IPA issuance policy | Check principal, host entry, CA ACL and profile; SAN must match the principal's host |
| `ipa host-add`: no A/AAAA record | DNS before identity | Publish DNS first |
| Certificate expired or not yet valid | Certificate lifecycle/time | Check clocks, leaf/intermediate/root validity |
| TLS succeeds but HTTP 401/403 or LDAP bind fails | Authentication/authorization | Check application credentials and permissions |
| Host verifies TLS but Pod does not | Container-specific trust | Check application trust configuration and mounted CA |
| Updated ConfigMap but old behavior | Projection/cache | Check for subPath mount, wait for update, reload app |
| Kubernetes API succeeds but FreeIPA fails | Independent trust domains | Supply the FreeIPA CA, not Kubernetes API CA |

Practical order of work:

- [ ] Confirm institutional CA policy and choose the FreeIPA CA architecture.
- [ ] Prepare Rocky VM, FQDN, forward/reverse DNS, time and network access.
- [ ] Install FreeIPA, publish required DNS records, verify CA and service health.
- [ ] Securely export and authenticate `/etc/ipa/ca.crt`.
- [ ] Test HTTPS/LDAPS from an administrator workstation with explicit CA trust.
- [ ] Distribute verified CA to the required Kubernetes namespace(s).
- [ ] Test a Pod with and without explicit CA configuration; keep verification enabled.
- [ ] Configure the actual application (Keycloak/LDAP/SSSD or other client) and test application authentication separately.
- [ ] If required, issue a separate workload TLS certificate and deploy its key/leaf securely.
- [ ] Document CA lifecycle, renewals, backup, replication and trust rotation procedures.

Remove only the demonstration resources when done:

```bash
kubectl -n pki-demo delete pod ca-test --ignore-not-found
# Keep the ConfigMap if other workloads use it.
# If this namespace is exclusively a disposable demo and no longer needed:
# kubectl delete namespace pki-demo
```

## 14. Summary and references

The entire workflow can be reduced to three separate operations:

```text
ISSUE:   requester key pair -> CSR -> CA signs -> leaf certificate
TRUST:   verified CA public certificate -> client trust store
CONNECT: server leaf + proof of key possession -> client verifies -> TLS
```

For the proposed FreeIPA + Kubernetes deployment:

1. Rocky Linux's default CA package is a trust store, not an issuing CA.
2. The FreeIPA installer creates its own integrated CA by default.
3. Its CA signs the certificates that authenticate the FreeIPA server.
4. The Pod receives only the verified public CA certificate for trust and explicitly configures its application to use it.
5. TLS validates the server and protects traffic. LDAP, Kerberos, OIDC, POSIX groups and application policies separately establish user identity and permissions.
6. If a Kubernetes workload itself needs an IPA-issued HTTPS certificate, generate a workload key/CSR and store the issued leaf and workload private key in a protected TLS Secret. This is independent of client-side CA trust.
7. Kubernetes' existing infrastructure CA remains independent of FreeIPA.

### Reference documentation

The FreeIPA procedures use RHEL 9 IdM documentation as the upstream-compatible reference for Rocky Linux 9; verify package/command availability on your particular Rocky release. Application version choices and the example topology have not been tested against your live cluster.

1. Red Hat, [Installing Identity Management (RHEL 9)](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html-single/installing_identity_management/index) — CA architecture, server prerequisites and installation, external DNS.
2. Red Hat, [Planning Identity Management (RHEL 9)](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html-single/planning_identity_management/index) — CA deployment choices and topology.
3. Red Hat, [Managing certificates in IdM (RHEL 9)](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html-single/managing_certificates_in_idm/index) — internal certificates, issuance, profiles, CA renewal and ACME.
4. OpenSSL, [s_client reference](https://docs.openssl.org/master/man1/openssl-s_client/) and [verify reference](https://docs.openssl.org/master/man1/openssl-verify/) — verification, hostname checks and certificate chains. Use local man pages for installed versions.
5. FreeIPA, [Certmonger](https://www.freeipa.org/page/Certmonger) — certificate request and tracking workflow; Red Hat, [Certificate format commands](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/managing_certificates_in_idm/convert-cert-formats-idm_managing-certificates-in-idm).
6. Kubernetes, [Manage TLS Certificates in a Cluster](https://kubernetes.io/docs/tasks/tls/managing-tls-in-a-cluster/) and [Managing Service Accounts](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/) — custom CA trust, Kubernetes root CA and service-account credentials.
7. Kubernetes, [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/), [Configure a Pod to Use a ConfigMap](https://kubernetes.io/docs/tasks/configure-pod-container/configure-pod-configmap/) and [Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — mounting trust bundles and TLS keys, update behavior and security.
8. Keycloak, [Configuring trusted certificates](https://www.keycloak.org/server/keycloak-truststore) — application truststore paths and hostname checking.
9. Python Requests, [Advanced Usage: SSL certificate verification](https://requests.readthedocs.io/en/latest/user/advanced/) — application-specific CA bundle.
10. Kubernetes, [kubectl create secret tls](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_secret_tls/) — TLS Secret creation.
11. IETF, [RFC 8446: TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446), [RFC 5280: PKIX certificate and CRL profile](https://www.rfc-editor.org/rfc/rfc5280) and [RFC 9525: Service identity in TLS](https://www.rfc-editor.org/rfc/rfc9525) — protocol, certificate and hostname-verification foundations.
12. Red Hat, [Preparing for disaster recovery with IdM (RHEL 9)](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/preparing_for_disaster_recovery_with_identity_management/index) — `ipa-backup` modes and restore.
13. Kubernetes, [Ingress NGINX Retirement: What You Need to Know](https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/) and [Gateway API](https://gateway-api.sigs.k8s.io/) — ingress controller choice.
14. FreeIPA, [ACME design](https://www.freeipa.org/page/V4/ACME); cert-manager, [ACME issuer](https://cert-manager.io/docs/configuration/acme/) and [trust-manager](https://cert-manager.io/docs/trust/trust-manager/) — automated issuance and multi-namespace trust bundles.
15. JupyterHub, [ldapauthenticator](https://github.com/jupyterhub/ldapauthenticator) — `tls_strategy` and `tls_kwargs`.

