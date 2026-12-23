---
title: "VI-A-04 PKI and X.509"
aliases:
  - PKI
  - X.509
permalink: infra/cryptography_and_certificates/pki_and_x509_certificates_en
---

[[pki-and-x509-certificates_zh|VI-A-04 中文版]] · [[security/pki/index|VI-A Cryptography and PKI]] · [[identity-and-pki-overview_en|VI-A-01 Identity and PKI Overview]]

A signature proves that *some* key signed something ([[cryptography-fundamentals_en|VI-A-02 Cryptography Fundamentals]]).

This page answers the next question: **why should anyone believe a public key belongs to a particular server, person or service?** The answer is a **certificate**: a signed card, like an ID card, that says "this key belongs to this name".

The page covers who issues them (certificate authorities), what's inside an X.509 certificate, how one is issued from a request (CSR), chains and how they're checked, lists of trusted issuers, cancelling certificates, file formats, and the OpenSSL commands to look at all of it. How a certificate then gets used on a real connection is in [[tls-handshake-and-verification_en|VI-B-01 TLS Handshake and Verification]]; the FreeIPA CA that issues certificates in our environment is in [[freeipa-certificate-authority_en|VI-E-08 FreeIPA Certificate Authority]].

## 1. Why a public key alone is not enough

Public keys can be handed out freely, but an attacker can **swap in** their own key for Bob's. If Alice accepts it without checking, she encrypts to the attacker, or accepts the attacker's signatures as Bob's. Encryption without this check still "works": it just gives you a private line to the wrong person. Something has to tie a key to an identity:

| How trust works | Used by | Where the tie comes from |
|---|---|---|
| PKI with certificate authorities | TLS, S/MIME, code signing, FreeIPA | A CA you already trust signs (identity, key) |
| Trust the first time, then remember (TOFU plus pinning) | SSH host keys by default | The first key seen is remembered; any change sounds an alarm |
| Key checked through a separate channel | SSH `authorized_keys`, fingerprints read from a console | An administrator checked it another way |
| SSH CA | Many SSH machines | An SSH CA signs (principals, key, valid dates) |
| Web of trust | OpenPGP | Other users' signatures |

A **certificate authority (CA)** is the trusted party that makes that tie, like a passport office. It signs a certificate that ties an identity (a DNS name, an email address) to a public key, following its own rules for checking people. **PKI** (public key infrastructure) is the whole system around it: issuers, certificates, trusted roots, rules, looking after keys, renewal and cancelling.

A CA does **not** pass traffic along or encrypt messages. It sets up trust in identities *before* anyone talks. Once a certificate is issued, programs check it themselves without contacting the CA on each connection (checking for cancelled certificates may need extra information, section 8).

## 2. What an X.509 certificate contains

A certificate is a block of data (the `TBSCertificate`, "to be signed") **signed by the issuer**. It links a **public key** to an **identity** and some limits. It never contains a private key.

| Field / extension | Meaning |
|---|---|
| Subject / Issuer | Full names (distinguished names) of the holder and of the CA that signed |
| Subject Public Key Info | The holder's **public** key and algorithm |
| Serial number | Unique per issuer; used in lists of cancelled certificates |
| Validity (notBefore / notAfter) | The dates between which the certificate may be accepted |
| Subject Alternative Name (SAN) | The identities that actually get checked: `dNSName` / IP for TLS, `rfc822Name` (email) for S/MIME. The CN is no longer used to match host names (RFC 9525) |
| Basic Constraints | `CA:TRUE` (may issue certificates, optional `pathlen`) or `CA:FALSE` (an end certificate) |
| Key Usage | for example `digitalSignature`, `keyEncipherment`, `keyAgreement`, `keyCertSign`, `cRLSign` |
| Extended Key Usage (EKU) | for example `serverAuth`, `clientAuth`, `emailProtection` |
| Subject / Authority Key Identifier (SKI / AKI) | Help build the chain: a certificate's AKI equals its issuer's SKI |
| CRL Distribution Points, Authority Information Access | Where to find cancellation information and the issuer's certificate |
| Certificate Policies | The CA's rules (how carefully it checked) that the certificate was issued under |
| Signature algorithm + signature | The issuer's signature over all of the above |

A **CA certificate** is also an X.509 certificate, with `CA:TRUE` and `keyCertSign`. Its public key checks the certificates that CA issues. A **leaf** (end) certificate identifies a server, user or service and may not sign other certificates.

Remember: **a certificate isn't a signature.** It's a document that *contains* one. A CSR is the requester's signed statement about itself; a certificate is the issuer's signed statement about the holder.

## 3. Issuance, step by step

The diagram below shows every key, message (M) and signature (σ) exactly once, in three parts. This section walks through part A, the certificate: steps ① to ⑨ and the client's check, T6. Part B carries on with the TLS handshake, steps T1 to T9 ([[tls-handshake-and-verification_en#2. The TLS 1.3 handshake|VI-B-01 TLS Handshake §2]]). Part C shows an SSH login, steps S1 to S9 ([[ssh-host-and-user-keys_en#2. Session establishment, step by step|VI-D-01 the SSH note]]).

![VI-A-05 PKI, TLS and SSH in one picture: part A the certificate ①–⑨, part B the TLS 1.3 handshake T1–T9, part C an SSH login S1–S9](pki_keys_signatures_certificates.svg)

| Step | Who | What happens | Lab command |
|---|---|---|---|
| ① | CA | CA key pair; the public key is worked out from the private key (one way only) | `openssl genpkey … -out ca.key` |
| ② | CA | The CA signs its own `TBSCertificate` M₀ (issuer = subject, `CA:TRUE`): `ca.crt` is **self-signed** | `openssl req -x509 -new -key ca.key …` |
| ③ | Client admin | `ca.crt` is installed **through a separate, trusted channel** as a trusted root. Signing itself only proves it wasn't changed; the trust comes from installing it | copy to a trust store, or `-CAfile` |
| ④ | Server | Server key pair; `server.key` never leaves the server | `openssl genpkey … -out server.key` |
| ⑤ | Server | The server signs its `CertificationRequestInfo` M₁ (subject, public key, requested SAN): the **CSR** | `openssl req -new -key server.key …` |
| ⑥ | CA | Checks the CSR signature: **proof that the requester holds** `server.key`, nothing more. The CSR signature isn't copied into the certificate | `openssl req -in server.csr -verify -noout` |
| ⑦ | CA | **Identity and rules check**: is the requester allowed this name and SAN? A real CA checks the domain or organisation; FreeIPA checks the Kerberos principal; the lab skips it | (policy) |
| ⑧ | CA | Builds a **new** `TBSCertificate` M₂: serial, dates, issuer = CA subject, AKI = CA SKI, subject and public key copied from the CSR, extensions chosen by the CA | `-CAcreateserial -days -extfile` |
| ⑨ | CA | Signs M₂ with the CA private key: `server.crt`, which goes back to the server | `-CA ca.crt -CAkey ca.key` |
| T6 | Client | Checks the CA's signature on M₂ with the CA public key from its trusted list, then the rest of the chain checks (section 5) | `openssl verify -CAfile ca.crt server.crt` |

Three points the diagram makes clear:

- **⑥ proves who holds the key, ⑦ decides the identity.** Anybody can make a valid CSR for any name. Only the CA's check stops them, just as anyone can fill in a passport form but the office checks your birth certificate.
- **The CA decides what goes in the certificate.** `openssl x509 -req` ignores the extensions requested in the CSR unless you pass `-copy_extensions`; FreeIPA likewise rewrites the subject (section 4).
- **Two signatures go on, and a TLS client checks two on the way back.** The server signs its request (⑤), then the CA signs the certificate (⑨). In the handshake the client first checks the CA's signature (T6), which gives it a server public key it can trust, and then checks the server's signature with that key (T7). The second one isn't the CSR signature, which the CA already used in ⑥: the server makes a new one in every handshake (T5), with the same private key. SSH has no certificate to check first, so one signature and one check in each direction are enough (S4 and S5 for the server, S7 and S8 for the user).

### 3.1 Lab: a private CA and one server certificate in OpenSSL

This recreates the diagram with OpenSSL 3.5 in a throwaway folder. It only shows how things work: a real CA keeps its key offline or in an HSM, and FreeIPA does all of this for you.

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

# T6 verification against ONLY this root, with purpose and name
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

The normal way:

1. The applicant makes the key pair **on their own machine**.
2. The applicant creates a **CSR** (PKCS#10): public key plus the identity they're asking for, signed with their private key. That signature only **proves they hold the key**; it proves nothing about who they are.
3. The CA checks the identity by **its own** rules (control of a mailbox or a domain, a Kerberos principal in FreeIPA). It may ignore or change the requested fields.
4. The CA issues the certificate and supplies the intermediate(s).
5. The applicant pairs the issued certificate with the private key that never left their machine.

**The CA needs the CSR, never the private key.** A CSR isn't a trusted certificate yet.

Some providers instead **make the key for you** and hand over a key file or `.p12` (the university email certificate in [[smime-email-encryption_en|VI-A-06 S/MIME]] is an example). That's a fair way to do it, but it changes what you get:

- **Encryption keys:** when the provider makes the key it often also keeps a copy (**key escrow**), so the institution can recover encrypted mail if you lose your key. That can be on purpose.
- **Signing keys:** someone other than you had the private key at some point, which **weakens "you can't deny you signed it"**. Where you can, use a signing certificate from a CSR with a key you made yourself.
- **In practice:** the download that held the key is as sensitive as the key itself. Delete leftover copies after importing.

## 5. Chains and path validation

```text
Root CA certificate (self-signed; trusted ONLY because it is installed as a trust anchor)
   │  root private key signs ▼
Intermediate CA certificate (CA:TRUE, pathlen:0, keyCertSign)
   │  intermediate private key signs ▼
Leaf / end-entity certificate (CA:FALSE, EKU serverAuth or emailProtection)
   └─ identity (SAN) + holder's public key
```

A root usually signs intermediates, and intermediates sign the end certificates (leaves). A private CA such as the FreeIPA root often signs leaves directly. It works like a chain of introductions: you trust the root, the root vouches for the middle, and the middle vouches for the server. The diagram in section 3 draws this longer chain under T4.

The checking side **builds** a path from the leaf to a trusted root it already has (servers send the leaf and the intermediates; roots come from the local list) and **checks** it (RFC 5280):

1. Each signature checks out with the issuer's public key.
2. Every certificate is within its dates at the time of checking (so clocks matter).
3. Every issuer has `CA:TRUE` and `keyCertSign`, and its `pathlen` and name limits are respected.
4. The leaf's Key Usage and EKU allow this use: an S/MIME signing certificate isn't a TLS server certificate.
5. No certificate has been cancelled (CRL / OCSP), as far as the checker's rules require.
6. **In the application:** the identity matches. For TLS the host name you connected to must be in a SAN `dNSName`; for S/MIME the `From:` address must be in a SAN `rfc822Name`.

What follows from this:

- **The root is trusted because it was installed as trusted** (OS list, browser, Java truststore, company policy), not because it signed itself. Anyone can sign their own certificate. A server that sends its own root during the handshake doesn't make the client trust it.
- **Servers must send their intermediates.** A client that trusts the right root still fails if an intermediate is missing.
- **Each CA keeps its private key to itself.** Certificate holders never see it.

## 6. Public CA versus private CA

| | Public Web PKI | Private PKI (e.g. FreeIPA) |
|---|---|---|
| Who hands out trust | The root programs run by OS and browser makers | Your administrators |
| Main use | Public HTTPS websites | Internal machines and services |
| Trusted by a fresh container image | Usually, through the image's CA list | No: you have to add it yourself |
| Example | Let's Encrypt chain to a publicly trusted root | FreeIPA's built-in root CA |

A private CA gives TLS that's just as strong. The difference is **how trust gets handed out**, not the encryption. Public CAs can't issue certificates for any private internal name you like; publicly registered names can get public certificates if the CA can check the server. The commands for getting a Let's Encrypt certificate for a public site, or a self-signed one for local development, are in [[linux-tls-certificates-in-practice_en|VI-B-02 TLS Certificates in Practice]].

## 7. Trust store versus CA server

A **trust store** is a list of certificates you trust when checking others. A **CA server** holds (or can use) signing keys and follows rules to issue certificates. They're different things, like a list of trusted passport offices versus the passport office itself:

- Rocky Linux's `ca-certificates` package provides trusted CA **certificates**, not their private keys. Installing it doesn't create an issuer.
- Putting a CA certificate into a Pod doesn't turn the Pod into a CA.

Rocky Linux 10 locations:

```text
/etc/pki/ca-trust/source/anchors/                   # locally added trust anchors (input)
/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem   # generated bundle (output)
/etc/pki/tls/certs/ca-bundle.crt                    # compatibility symlink to the bundle
```

Never edit the generated files under `extracted/`. Add roots and rebuild:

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

- **The first copy has to be checked.** Whoever controls the copy you install controls everything that will trust it. Fetch it over a channel you can already trust (SSH with a checked host key, the VM console) and compare its SHA-256 fingerprint with one read on the CA machine. Never trust a file you just downloaded over HTTPS that wasn't checked. The FreeIPA steps are in [[freeipa-certificate-authority_en#5. Bootstrap trust in the IdM CA|VI-E-08 FreeIPA Certificate Authority]].
- **Trust for the whole machine widens what the machine trusts.** Only add it on approved machines; where broad trust isn't needed, set trust for just the one application.
- **Applications may ignore the OS list:** Java uses its own truststore, Python `certifi` brings its own roots, many tools take a CA file you name. This matters inside containers ([[kubernetes-trust-freeipa-ca_en|VI-F-01 Kubernetes: Trusting the FreeIPA CA]]).
- Machines that joined FreeIPA get the IdM CA automatically ([[freeipa-client-enrollment_en|VI-E-05 client enrolment]]); don't add one by hand there.

## 8. Revocation and lifetimes

- **Revocation** means the CA declares a certificate invalid before it expires (a leaked key, someone leaving). Programs find out from **CRLs** (signed lists of cancelled serial numbers) or **OCSP** (asking online). If the check can't be done, programs often just carry on, so revocation is weaker than it looks. The public web is moving to CRLs: the CA/Browser Forum made CRLs required and OCSP optional for publicly trusted TLS certificates.
- **Short lifetimes** are the main way to limit damage. Under CA/Browser Forum ballot SC-081, publicly trusted TLS certificates are limited to **200 days since 15 March 2026**, falling to 100 days on 15 March 2027 and 47 days on 15 March 2029. Automate renewal (ACME). These limits don't apply to private PKI or to S/MIME, which have their own rules (the CA/B Forum S/MIME Baseline Requirements, in force since 1 September 2023).
- **SSH** has no CRL: cancelled keys and certificates go into a **Key Revocation List (KRL)** ([[ssh-host-and-user-keys_en#9. SSH certificates|VI-D-01 SSH certificates]]).

## 9. Files and encodings

| Object / file | Typical name | Contents | Secret? |
|---|---|---|---|
| CA private key | `ca.key` (FreeIPA keeps it inside Dogtag's NSS database, not as a file) | The issuer's signing key | **Yes, extremely sensitive** |
| CA certificate | `ca.crt` | CA identity, public key, signature | No, but make sure nobody can swap it on the way |
| Server / user private key | `server.key`, `tls.key` | The holder's private key, ideally encrypted | **Yes**: mode `0600`, never in Git or email |
| Server / user certificate | `server.crt`, `tls.crt`, `.cer`, `.pem`, `.der` | Identity, public key, dates, issuer's signature | No |
| CSR | `server.csr` | Public key + requested identity, signed by the requester | No; make sure it isn't changed |
| Chain / CA bundle | `chain.pem`, `ca-bundle.crt` | Intermediate CA certificates, sometimes the root | No; protect it against unapproved changes |
| Full chain | `fullchain.pem` | Leaf followed by intermediates | No |
| PKCS#12 | `.p12`, `.pfx` | Private key + leaf + chain, protected by a password | **Yes** if it holds a key (it usually does) |
| PKCS#7 | `.p7b`, `.p7c` | Certificates only | No |
| OpenSSH public key | `.pub` | One line: `ssh-ed25519 AAAA… comment` | No |
| OpenSSH private key | `id_ed25519` | `BEGIN OPENSSH PRIVATE KEY` | **Yes**: `0600` |

PEM is DER written as Base64 text between `-----BEGIN <LABEL>-----` and `-----END <LABEL>-----` lines (RFC 7468); DER is the binary form. **The label tells you what's inside; the file ending doesn't.**

| PEM label | Contents |
|---|---|
| `CERTIFICATE` | X.509 certificate |
| `CERTIFICATE REQUEST` | CSR |
| `PRIVATE KEY` / `ENCRYPTED PRIVATE KEY` | PKCS#8 private key (unencrypted / encrypted) |
| `RSA PRIVATE KEY` / `EC PRIVATE KEY` | Older key formats (may carry `Proc-Type: 4,ENCRYPTED`) |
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

`openssl verify` does the RFC 5280 chain checks. What the certificate is for, and whose it is, are checked **only when you ask** (`-purpose`, `-verify_hostname`, `-verify_email`). Browsers, mail programs and TLS libraries do these checks themselves.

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

Next: how a program uses all of this during a connection, in [[tls-handshake-and-verification_en|VI-B-01 TLS Handshake and Verification]].
