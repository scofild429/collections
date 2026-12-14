---
title: "VI.A.04 PKI and X.509 Certificates: From a Public Key to a Trusted Identity"
aliases:
  - PKI
  - X.509
permalink: infra/cryptography_and_certificates/pki_and_x509_certificates_en
---

[[pki-and-x509-certificates_zh|VI.A.04 中文版]] · [[security/cryptography/pki/index|VI.A.00 Public key infrastructure]] · [[identity-and-pki-overview_en|VI.A.01 Identity and PKI Overview]]

A signature proves that *some* key signed something ([[cryptography-fundamentals_en|VI.A.02 Cryptography Fundamentals]]). This note answers the next question: **why should anyone believe that a public key belongs to a particular server, person or service?** It covers certificate authorities, what is inside an X.509 certificate, how a certificate is issued from a CSR, chains and path validation, trust stores, revocation, file formats and the OpenSSL commands to inspect all of it. How a certificate is then used in a live connection is in [[tls-handshake-and-verification_en|VI.B.01 TLS Handshake and Verification]]; the FreeIPA CA that issues certificates in our environment is in [[freeipa-certificate-authority_en|VI.E.08 FreeIPA Certificate Authority]].

## 1. Why a public key alone is not enough

Public keys may be shared freely, but an attacker can **substitute** their own key for Bob's. If Alice accepts it unchecked, she encrypts to the attacker, or accepts the attacker's signatures as Bob's. Encryption without this check still "works": it just produces an encrypted channel to the wrong party. Something must bind a key to an identity:

| Trust model | Used by | Where the binding comes from |
|---|---|---|
| PKI with certificate authorities | TLS, S/MIME, code signing, FreeIPA | A CA you already trust signs (identity, key) |
| Trust on first use (TOFU) plus pinning | Default SSH host keys | The first key seen is remembered; any change raises an alarm |
| Out-of-band verified key | SSH `authorized_keys`, fingerprints read from a console | An administrator checked it through a separate channel |
| SSH CA | Large SSH fleets | An SSH CA signs (principals, key, validity) |
| Web of trust | OpenPGP | Other users' signatures |

A **certificate authority (CA)** is an entity trusted to make that binding. It signs a certificate that ties an identity (a DNS name, an e-mail address) to a public key, under its issuance policy. **PKI** (public key infrastructure) is the whole system around it: authorities, certificates, trust anchors, policies, key management, renewal and revocation.

A CA does **not** relay traffic or encrypt messages. It establishes trust in identities *before* communication. Once a certificate is issued, clients verify it locally without contacting the CA on each connection (revocation checking may need extra information, section 8).

## 2. What an X.509 certificate contains

A certificate is a data structure (the `TBSCertificate`, "to be signed") **signed by the issuer**. It associates a **public key** with an **identity** and constraints. It never contains a private key.

| Field / extension | Meaning |
|---|---|
| Subject / Issuer | Distinguished names of the holder and of the CA that signed |
| Subject Public Key Info | The holder's **public** key and algorithm |
| Serial number | Unique per issuer; used in revocation lists |
| Validity (notBefore / notAfter) | Time window in which the certificate may be accepted |
| Subject Alternative Name (SAN) | The identities that are actually checked: `dNSName` / IP for TLS, `rfc822Name` (e-mail) for S/MIME. The CN is no longer used for host-name matching (RFC 9525) |
| Basic Constraints | `CA:TRUE` (may issue certificates, optional `pathlen`) or `CA:FALSE` (end entity) |
| Key Usage | e.g. `digitalSignature`, `keyEncipherment`, `keyAgreement`, `keyCertSign`, `cRLSign` |
| Extended Key Usage (EKU) | e.g. `serverAuth`, `clientAuth`, `emailProtection` |
| Subject / Authority Key Identifier (SKI / AKI) | Help chain building: a leaf's AKI equals its issuer's SKI |
| CRL Distribution Points, Authority Information Access | Where to get revocation information and the issuer certificate |
| Certificate Policies | The CA policy (validation level) the certificate was issued under |
| Signature algorithm + signature | The issuer's signature over all of the above |

A **CA certificate** is also an X.509 certificate, with `CA:TRUE` and `keyCertSign`. Its public key verifies the certificates that CA issues. A **leaf** (end-entity) certificate identifies a server, user or service and may not sign other certificates.

Remember: **a certificate is not a signature.** It is a document that *contains* one. A CSR is the requester's signed statement about itself; a certificate is the issuer's signed statement about the subject.

## 3. Issuance, step by step

The diagram below draws every key, message (M) and signature (σ) exactly once. The numbers ① to ⑫ give the order; this section walks through ① to ⑩, and ⑪–⑫ (the TLS handshake) continue in [[tls-handshake-and-verification_en#2. The TLS 1.3 handshake|VI.B.01 the TLS note]].

![VI.A.05 PKI in one picture: keys, signatures, CSR, certificates and TLS, steps ① to ⑫](pki_keys_signatures_certificates.svg)

| Step | Who | What happens | Lab command |
|---|---|---|---|
| ① | CA | CA key pair; the public key is derived from the private key (one-way) | `openssl genpkey … -out ca.key` |
| ② | CA | The CA signs its own `TBSCertificate` M₀ (issuer = subject, `CA:TRUE`): `ca.crt` is **self-signed** | `openssl req -x509 -new -key ca.key …` |
| ③ | Client admin | `ca.crt` is installed **out of band** as a trust anchor. The self-signature only proves integrity; trust comes from the installation | copy to a trust store, or `-CAfile` |
| ④ | Server | Server key pair; `server.key` never leaves the server | `openssl genpkey … -out server.key` |
| ⑤ | Server | The server signs its `CertificationRequestInfo` M₁ (subject, public key, requested SAN): the **CSR** | `openssl req -new -key server.key …` |
| ⑥ | CA | Verifies the CSR signature: **proof of possession** of `server.key`, nothing more. The CSR signature is not copied into the certificate | `openssl req -in server.csr -verify -noout` |
| ⑦ | CA | **Identity and policy check**: is the requester entitled to this subject and SAN? A production CA validates the domain or organisation; FreeIPA checks the Kerberos principal; the lab skips it | (policy) |
| ⑧ | CA | Builds a **new** `TBSCertificate` M₂: serial, validity, issuer = CA subject, AKI = CA SKI, subject and public key copied from the CSR, extensions chosen by the CA | `-CAcreateserial -days -extfile` |
| ⑨ | CA | Signs M₂ with the CA private key: `server.crt` | `-CA ca.crt -CAkey ca.key` |
| ⑩ | Client | Verifies σ₂ with the CA public key from the trust store, then the rest of path validation (section 5) | `openssl verify -CAfile ca.crt server.crt` |

Two points the diagram makes visible:

- **⑥ proves possession, ⑦ decides identity.** Anybody can create a valid CSR for any name. Only the CA's policy check stops them.
- **The CA decides the certificate's content.** `openssl x509 -req` ignores the extensions requested in the CSR unless you pass `-copy_extensions`; FreeIPA similarly rewrites the subject (section 4).

### 3.1 Lab: a private CA and one server certificate in OpenSSL

This reproduces the diagram with OpenSSL 3.5 in a scratch directory. It shows the mechanics only: a real CA keeps its key offline or in an HSM, and FreeIPA does all of this for you.

```bash
umask 077
# ① ② the CA: key pair and self-signed certificate
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -out ca.key
openssl req -x509 -new -key ca.key -sha256 -days 3650 \
  -subj "/CN=My Root CA/O=PKI Lab" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign" -out ca.crt

# ④ ⑤ the server: key pair and CSR
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -out server.key
openssl req -new -key server.key -subj "/CN=ipa.idm.example.com" \
  -addext "subjectAltName=DNS:ipa.idm.example.com" -out server.csr

# ⑥ proof of possession
openssl req -in server.csr -verify -noout          # "Certificate request self-signature verify OK"

# ⑦ ⑧ ⑨ the CA decides the content and signs
cat > server.ext <<'EOF'
basicConstraints = critical, CA:FALSE
keyUsage = critical, digitalSignature, keyEncipherment
extendedKeyUsage = serverAuth
subjectAltName = DNS:ipa.idm.example.com
authorityKeyIdentifier = keyid,issuer
subjectKeyIdentifier = hash
EOF
openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial \
  -days 365 -sha256 -extfile server.ext -out server.crt

# ⑩ verification against ONLY this root, with purpose and name
openssl verify -no-CApath -no-CAstore -CAfile ca.crt \
  -purpose sslserver -verify_hostname ipa.idm.example.com server.crt     # server.crt: OK
openssl verify -no-CApath -no-CAstore -CAfile ca.crt \
  -verify_hostname wrong.idm.example.com server.crt                      # error 62 hostname mismatch

# the same public key in the CSR and in the certificate (no diff output)
diff <(openssl req -in server.csr -pubkey -noout) <(openssl x509 -in server.crt -pubkey -noout)
# issuer of server.crt = subject of ca.crt; AKI of server.crt = SKI of ca.crt
openssl x509 -in server.crt -noout -issuer -ext authorityKeyIdentifier
openssl x509 -in ca.crt     -noout -subject -ext subjectKeyIdentifier
```

## 4. The CSR and who generates the key

Normal issuance:

1. The applicant generates the key pair **locally**.
2. The applicant creates a **CSR** (PKCS#10): public key plus requested identity, signed with the applicant's private key. That signature is only **proof of possession**; it proves nothing about identity.
3. The CA validates the identity according to **its** policy (control of a mailbox, of a domain, a Kerberos principal in FreeIPA). It may ignore or override requested fields.
4. The CA issues the certificate and supplies the intermediate(s).
5. The applicant pairs the issued certificate with the private key that never left their machine.

**The CA needs the CSR, never the private key.** A CSR is not yet a trusted certificate.

Some providers instead **generate the key for you** and hand over a key file or `.p12` (the university e-mail certificate in [[smime-email-encryption_en|VI.A.06 S/MIME]] is an example). That is a legitimate model, but it changes the properties:

- **Encryption keys:** provider-side generation often goes with **key escrow**, which lets an institution recover encrypted mail if you lose your key. That can be deliberate.
- **Signing keys:** someone other than you had the private key at some point, which **weakens non-repudiation**. Where you can, prefer a CSR-based, locally generated signing certificate.
- **Practical:** the download that contained the key is as sensitive as the key itself. Delete stray copies after import.

## 5. Chains and path validation

```text
Root CA certificate (self-signed; trusted ONLY because it is installed as a trust anchor)
   │  root private key signs ▼
Intermediate CA certificate (CA:TRUE, pathlen:0, keyCertSign)
   │  intermediate private key signs ▼
Leaf / end-entity certificate (CA:FALSE, EKU serverAuth or emailProtection)
   └─ identity (SAN) + holder's public key
```

A root usually signs intermediates, and intermediates sign leaves. A private CA such as the FreeIPA root often signs leaves directly.

A verifier **builds** a path from the leaf to a configured trust anchor (servers send the leaf and the intermediates; roots come from the local store) and **validates** it (RFC 5280):

1. Each signature verifies with the issuer's public key.
2. Every certificate is inside its validity period at the time of checking (so clocks matter).
3. Every issuer has `CA:TRUE` and `keyCertSign`, and its `pathlen` and name constraints are respected.
4. The leaf's Key Usage and EKU permit the purpose: an S/MIME signing certificate is not a TLS server certificate.
5. No certificate is revoked (CRL / OCSP), as far as the verifier's policy requires.
6. **Application level:** the identity matches. For TLS the host name you connected to must be in a SAN `dNSName`; for S/MIME the `From:` address must be in a SAN `rfc822Name`.

Consequences:

- **The root is trusted because it was installed as trusted** (OS store, browser, Java truststore, enterprise policy), not because it is self-signed. Anyone can self-sign. A server that sends its own root in the handshake does not make the client trust it.
- **Servers must send their intermediates.** A client that trusts the right root still fails if an intermediate is missing.
- **Each CA keeps its private key to itself.** Certificate holders never see it.

## 6. Public CA versus private CA

| | Public Web PKI | Private PKI (e.g. FreeIPA) |
|---|---|---|
| Who distributes trust | Root programs of OS and browser vendors | Your administrators |
| Main use | Public HTTPS endpoints | Internal hosts and services |
| Trusted by a fresh container image | Usually, through the image's CA bundle | No: must be added explicitly |
| Example | Let's Encrypt chain to a publicly trusted root | FreeIPA integrated root CA |

A private CA gives cryptographically just as strong TLS. The difference is **how trust is distributed**, not the encryption. Public CAs cannot issue certificates for arbitrary private internal names; publicly registered names can get public certificates if the endpoint can be validated. The commands for getting a Let's Encrypt certificate for a public site, or a self-signed one for local development, are in [[linux-tls-certificates-in-practice_en|VI.B.02 TLS Certificates in Practice]].

## 7. Trust store versus CA server

A **trust store** is a set of certificates trusted for verification. A **CA server** holds (or can use) signing keys and applies policy to issue certificates. They are different things:

- Rocky Linux's `ca-certificates` package provides trusted CA **certificates**, not their private keys. Installing it does not create an authority.
- Mounting a CA certificate into a Pod does not turn the Pod into a CA.

Rocky Linux 10 locations:

```text
/etc/pki/ca-trust/source/anchors/                   # locally added trust anchors (input)
/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem   # generated bundle (output)
/etc/pki/tls/certs/ca-bundle.crt                    # compatibility symlink to the bundle
```

Never edit the generated files under `extracted/`. Add anchors and regenerate:

```bash
# Rocky Linux / RHEL
sudo install -m 0644 ./my-root-ca.crt /etc/pki/ca-trust/source/anchors/my-root-ca.crt
sudo update-ca-trust extract
trust list --filter=ca-anchors | grep -A3 -i 'my root'

# Ubuntu / Debian (one PEM certificate per .crt file; split bundles first)
sudo install -m 0644 ./my-root-ca.crt /usr/local/share/ca-certificates/my-root-ca.crt
sudo update-ca-certificates
```

Rules for adding a private root:

- **The first copy must be authenticated.** Whoever controls the copy you install controls everything that will trust it. Fetch it over a channel that is already authenticated (SSH with a verified host key, the VM console) and compare its SHA-256 fingerprint with one read on the CA host. Never trust a file just downloaded over unverified HTTPS. The FreeIPA procedure is in [[freeipa-certificate-authority_en#5. Bootstrap trust in the IdM CA|VI.E.08 FreeIPA Certificate Authority]].
- **System-wide trust widens what the machine trusts.** Add it only on approved hosts; prefer application-specific trust where broad trust is not needed.
- **Applications may ignore the OS store:** Java uses its own truststore, Python `certifi` bundles its own roots, many tools take an explicit CA file. This matters inside containers ([[kubernetes-trust-freeipa-ca_en|VI.F.01 Kubernetes: Trusting the FreeIPA CA]]).
- Hosts enrolled in FreeIPA get the IdM CA automatically ([[freeipa-client-enrollment_en|VI.E.05 client enrolment]]); do not add a manual anchor there.

## 8. Revocation and lifetimes

- **Revocation** is the CA declaring a certificate invalid before it expires (key compromise, staff leaving). Clients learn about it from **CRLs** (signed lists of revoked serial numbers) or **OCSP** (an online query). Checking is often soft-fail, so revocation is weaker than it looks. The public Web PKI is moving to CRLs: the CA/Browser Forum made CRLs mandatory and OCSP optional for publicly trusted TLS certificates.
- **Short lifetimes** are the main way to limit damage. Under CA/Browser Forum ballot SC-081, publicly trusted TLS certificates are limited to **200 days since 15 March 2026**, falling to 100 days on 15 March 2027 and 47 days on 15 March 2029. Automate renewal (ACME). These limits do not apply to private PKI or to S/MIME, which have their own rules (the CA/B Forum S/MIME Baseline Requirements, in force since 1 September 2023).
- **SSH** has no CRL: revoked keys and certificates go into a **Key Revocation List (KRL)** ([[ssh-host-and-user-keys_en#9. SSH certificates|VI.D.01 SSH certificates]]).

## 9. Files and encodings

| Object / file | Typical name | Contents | Secret? |
|---|---|---|---|
| CA private key | `ca.key` (FreeIPA keeps it inside Dogtag's NSS database, not as a file) | The authority's signing key | **Yes, extremely sensitive** |
| CA certificate | `ca.crt` | CA identity, public key, signature | No, but distribute it with integrity |
| Server / user private key | `server.key`, `tls.key` | The holder's private key, ideally encrypted | **Yes**: mode `0600`, never in Git or e-mail |
| Server / user certificate | `server.crt`, `tls.crt`, `.cer`, `.pem`, `.der` | Identity, public key, validity, issuer signature | No |
| CSR | `server.csr` | Public key + requested identity, self-signed | No; protect its integrity |
| Chain / CA bundle | `chain.pem`, `ca-bundle.crt` | Intermediate CA certificates, sometimes the root | No; protect against unauthorised changes |
| Full chain | `fullchain.pem` | Leaf followed by intermediates | No |
| PKCS#12 | `.p12`, `.pfx` | Private key + leaf + chain, password-protected | **Yes** if it holds a key (it usually does) |
| PKCS#7 | `.p7b`, `.p7c` | Certificates only | No |
| OpenSSH public key | `.pub` | One line: `ssh-ed25519 AAAA… comment` | No |
| OpenSSH private key | `id_ed25519` | `BEGIN OPENSSH PRIVATE KEY` | **Yes**: `0600` |

PEM is Base64-encoded DER between `-----BEGIN <LABEL>-----` and `-----END <LABEL>-----` lines (RFC 7468); DER is the binary form. **The label tells you what is inside; the file extension does not.**

| PEM label | Contents |
|---|---|
| `CERTIFICATE` | X.509 certificate |
| `CERTIFICATE REQUEST` | CSR |
| `PRIVATE KEY` / `ENCRYPTED PRIVATE KEY` | PKCS#8 private key (unencrypted / encrypted) |
| `RSA PRIVATE KEY` / `EC PRIVATE KEY` | Legacy key formats (may carry `Proc-Type: 4,ENCRYPTED`) |
| `PUBLIC KEY` | Public key only |

```bash
grep -- '-----BEGIN' somefile.pem       # list what a PEM file really contains
```

## 10. Inspecting certificates with OpenSSL

```bash
# Human-readable dump
openssl x509 -in certificate.pem -noout -text

# Subject, issuer, SAN, validity, SHA-256 fingerprint
openssl x509 -in certificate.pem -noout -subject -issuer -ext subjectAltName \
  -dates -fingerprint -sha256

# openssl x509 shows only the FIRST certificate of a bundle. List all of them:
openssl crl2pkcs7 -nocrl -certfile bundle.pem | openssl pkcs7 -print_certs -noout

# Validate against ONLY the roots you name.
# Without -no-CApath -no-CAstore, OpenSSL also trusts the system store and may say OK wrongly.
openssl verify -no-CApath -no-CAstore -CAfile trusted-root.pem \
  -untrusted chain.pem certificate.pem

# Also check purpose and identity
openssl verify -no-CApath -no-CAstore -CAfile trusted-root.pem -untrusted chain.pem \
  -purpose sslserver -verify_hostname host.idm.example.com certificate.pem
openssl verify -no-CApath -no-CAstore -CAfile trusted-root.pem -untrusted chain.pem \
  -purpose smimesign -verify_email alice@uni.example certificate.pem
#   wrong name      -> error 62 hostname mismatch / error 63 email address mismatch
#   wrong purpose   -> error 26 unsuitable certificate purpose

# Does this private key belong to this certificate? (the two hashes must be identical)
openssl x509 -in certificate.pem -noout -pubkey | openssl sha256
openssl pkey -in private-key.pem -pubout       | openssl sha256

# Will it still be valid in N seconds? (exit 0 = yes, 1 = expires within N)
openssl x509 -in certificate.pem -noout -checkend 2592000     # 30 days

# PKCS#12: inspect without exporting the key; list the certificates inside
openssl pkcs12 -in bundle.p12 -info -noout          # add -legacy for old RC2-40 files
openssl pkcs12 -in bundle.p12 -nokeys | grep -E '^(subject|issuer)'
```

`openssl verify` performs RFC 5280 path validation. Purpose and identity are checked **only when you ask** (`-purpose`, `-verify_hostname`, `-verify_email`). Browsers, mail clients and TLS libraries do these checks themselves.

## 11. Summary

```text
Certificate        = issuer-signed binding of identity + public key + constraints + validity
CSR                = public key + requested identity, signed only to prove key possession
CA policy check    = the step that actually decides identity (⑦ in the diagram)
Certificate chain  = validation path from a leaf to a locally configured trust anchor
Trust anchor       = a root you installed on purpose, after authenticating the copy
Trust store        = certificates you trust; a CA server = keys + policy that issue them
Revocation         = CRL / OCSP (X.509), KRL (SSH); short lifetimes limit damage
```

Next: how a client uses all of this during a connection, in [[tls-handshake-and-verification_en|VI.B.01 TLS Handshake and Verification]].
