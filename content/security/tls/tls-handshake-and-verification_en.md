---
title: "VI-B-01 TLS Handshake"
aliases:
  - TLS
permalink: infra/cryptography_and_certificates/tls_handshake_and_verification_en
---

[[tls-handshake-and-verification_zh|VI-B-01 中文版]] · [[security/tls/index|VI-B TLS]] · [[identity-and-pki-overview_en|VI-A-01 Identity and PKI Overview]]

**TLS** is the padlock in your browser: it's where certificates get used on a real connection.

This page follows one HTTPS connection (a browser reaching the FreeIPA web page at `ipa01.idm.example.com`) through the TLS 1.3 **handshake**, the short greeting where both sides agree on keys. It lists exactly what the connecting side checks, compares one-way TLS with two-way (mutual) TLS, and shows how to test and debug with `openssl s_client` and `curl`. It builds on [[cryptography-fundamentals_en|VI-A-02 key agreement and signatures]] and [[pki-and-x509-certificates_en|VI-A-04 certificates and path validation]].

![VI-A-05 Part B of the poster: the TLS 1.3 handshake, steps T1 to T9](pki_keys_signatures_certificates.svg)

## 1. What TLS gives you, and what it does not

TLS stands for Transport Layer Security. It replaced **SSL**, which is obsolete, though people still say "SSL certificate" when they mean a TLS certificate.

TLS gives a connection three things:

- **Privacy (confidentiality):** nobody else can read the traffic.
- **No tampering (integrity):** nobody else can quietly change it.
- **The right server (server authentication):** the other end really is the server named in the address, not a fake.

**TLS doesn't decide what you're allowed to do.** A checked HTTPS or LDAPS connection only tells you *which server* you reached and that nobody can read or change the traffic. The server may still turn you away: who the *user* is and what they may do is decided separately, by passwords, Kerberos tickets or OIDC tokens ([[oauth2-oidc-and-jwt_en|VI-H-01 OAuth 2.0 and OIDC]], [[freeipa-ldap-and-kerberos_en|VI-E-07 LDAP and Kerberos]]). A working TLS connection doesn't prove that the person connecting is a FreeIPA user, a member of a project or allowed to read storage.

SSH protects a connection with the same building blocks, but it trusts server keys and logs users in differently. [[ssh-host-and-user-keys_en#10. SSH and TLS side by side|VI-D-01 SSH and TLS side by side]] compares the two.

## 2. The TLS 1.3 handshake

Part B of the poster above draws these messages as steps T1 to T9 and shows which key signs and which key checks.

```text
Client                                                            Server (certificate + private key)
ClientHello: versions, cipher suites, SNI, key_share (e.g. X25519MLKEM768) ──►
                                        ◄── ServerHello: chosen suite, server key_share
         both derive handshake keys from the (hybrid) shared secret; everything below is encrypted
                                        ◄── {EncryptedExtensions}
                                        ◄── {Certificate}: leaf + intermediates
                                        ◄── {CertificateVerify}: signature over the transcript hash
                                        ◄── {Finished}: MAC over the transcript
Client: validate the chain to a trust anchor, check the host name in the SAN,
        verify CertificateVerify with the leaf public key, check Finished
{Finished} ──►
<═══════════════ application data under AEAD session keys ═══════════════>
```

- **The certificate's private key only signs.** `CertificateVerify` is a signature over the record of the handshake so far (M₃ on the poster, steps T5 and T7). It proves that the server holds the private key that matches the certificate, and it ties the one-time key exchange to that identity, which stops anyone sitting in the middle. The record is different for every handshake, so the signature can't be copied and reused.
- **The keys for the conversation come from a one-time (ephemeral) exchange**, not from the certificate key, which gives forward secrecy: stealing the server's key later doesn't unlock old traffic ([[cryptography-fundamentals_en#6.3 Interactive protocols use ephemeral key agreement instead|VI-A-02 Cryptography §6.3]]).
- With OpenSSL 3.5 the two sides agree on `TLSv1.3`, `TLS_AES_256_GCM_SHA384` and the hybrid group **`X25519MLKEM768`**, which is designed to resist future quantum computers, by default.
- **Nobody contacts the CA.** The CA's private key never leaves the CA, and one CA certificate in the connecting side's trusted list is enough to check every server certificate that CA has issued.

The server has proved who it is only when **both** checks pass: the certificate ties the name to the public key (step T6), and `CertificateVerify` proves the server holds the matching private key (step T7).

The two checks use different public keys. The signature on the certificate is checked with the public key of the CA that issued it, not with the server's own. `CertificateVerify` is checked with the server's public key, taken from that certificate. The server sends `CertificateVerify` as part of the handshake; the client doesn't have to ask for it.

## 3. What the client checks on every connection

1. **Look up the name.** DNS gives an address, not trust.
2. **Connect and send ClientHello** with **SNI** (the server name, so the server can pick the right certificate) and its half of the key exchange.
3. **Build the chain** from the server's own certificate up to a trusted root that's **installed on this machine**, checking each signature, `CA:TRUE` and the path limits. A root the server sends isn't trusted just because it arrived (OpenSSL error 19).
4. **Check the dates** against the local clock. That's why keeping clocks in sync matters.
5. **Check the name:** the host name you asked for must be in a **DNS SAN** (an IP SAN when connecting by IP address). The CN isn't used (RFC 9525).
6. **Check what it's for, and whether it's been cancelled:** the EKU must include `serverAuth`; check the cancellation lists (CRL/OCSP) if the program insists on it (for FreeIPA certificates the CRL and OCSP live at `ipa-ca.idm.example.com`).
7. **Check `CertificateVerify` and `Finished`**, work out the keys for the conversation, and start sending encrypted data.

## 4. One-way TLS and mutual TLS (mTLS)

| | Server-authenticated TLS | Mutual TLS |
|---|---|---|
| Server shows a certificate and proves it holds the key | Yes | Yes |
| Client shows a certificate and proves it holds the key | No | Yes (server sends `CertificateRequest`) |
| Client trusts the server's CA | Yes | Yes |
| Server trusts the client's CA | Not needed | Yes |
| Application permissions still needed | Yes | Yes |

Don't hand out client certificates just so programs can connect to an HTTPS or LDAPS service; ordinary TLS plus the application's own login is enough. Only use mTLS when both sides support it and the way you log people in actually needs it.

## 5. Testing a TLS endpoint

### 5.1 `openssl s_client`

```bash
openssl s_client \
  -connect ipa01.idm.example.com:443 \
  -servername ipa01.idm.example.com \
  -verify_hostname ipa01.idm.example.com \
  -CAfile ./ipa-ca.crt \
  -verify_return_error -showcerts </dev/null
# expected at the end:  Verify return code: 0 (ok)
```

| Argument | Purpose |
|---|---|
| `-connect host:port` | The address and port to test |
| `-servername` | Sends SNI so the server picks the right certificate. It does **not** check the name |
| `-verify_hostname` | Checks the certificate's DNS SAN against this name (error 62 `hostname mismatch` if wrong) |
| `-CAfile` | The trusted root(s) to check against, instead of relying on the default list |
| `-verify_return_error` | Stops the handshake on any checking error; without it s_client only reports the error and carries on |
| `-showcerts` | Prints every certificate the server sends, so you can check the chain it shows |
| `</dev/null` | Closes the input so the command ends after the handshake |

Without `-verify_hostname` and `-verify_return_error` a "successful" `s_client` run proves very little. For LDAP with StartTLS add `-starttls ldap` and connect to port 389. LDAPS, StartTLS and AD's SASL signing are compared in [[ldap-security_en#4. Encryption in transit|VI-G-10 LDAP Security, section 4]].

### 5.2 `curl`

```bash
curl -sS --cacert ./ipa-ca.crt https://ipa01.idm.example.com/ipa/ui/ \
  -o /dev/null -w '%{http_code}\n'
echo "curl exit code: $?"

# test a name before DNS has it; name checks still apply
curl -sS --cacert ./ipa-ca.crt --resolve app.idm.example.com:443:192.168.1.80 \
  https://app.idm.example.com/ -o /dev/null -w '%{http_code}\n'
```

curl exit code **0** means TLS worked, whatever the HTTP status: a 302 redirect or a 401 still counts as TLS working. A certificate failure prints `000` and exits with **60**. Never "fix" a failure with `-k` / `--insecure`, which switches checking off.

### 5.3 Error messages and what they mean

| Message | Meaning |
|---|---|
| curl exit 60, OpenSSL error **20** `unable to get local issuer certificate` | The trusted root (or a middle certificate) is missing: the server only sent its own certificate, or the program isn't using the CA file you think it is |
| OpenSSL error **19** `self-signed certificate in certificate chain` | The server sent the root, but this side doesn't trust it |
| OpenSSL error **62** `hostname mismatch` | The name you connected to isn't in the SAN |
| `certificate has expired` / `certificate is not yet valid` | Outside its dates, or the clocks disagree |
| error **26** `unsuitable certificate purpose` | Wrong EKU, for example a client or S/MIME certificate on a server |
| Go: `x509: certificate signed by unknown authority` | Same as error 20 |
| Java: `PKIX path building failed` | The trusted list (truststore) doesn't have the CA |

## 6. Reading failures by layer

Work from the bottom up and fix the lowest broken layer first:

1. **DNS:** `Could not resolve host`. The machine can't look up the name (check the DNS server it actually uses).
2. **Network:** timeout or `Connection refused`. A firewall, the routing, or the service is down. No certificate has been looked at yet.
3. **Trust:** curl exit 60, OpenSSL error 20 or 19. Check that the CA file is there *and actually used*.
4. **Name:** error 62. Connect with the full name (FQDN) that's in the certificate, or reissue the certificate with the right SAN.
5. **Time:** expired / not yet valid. Check the clocks and the certificate dates.
6. **Login and permissions:** HTTP 401/403, LDAP bind failure. **TLS is already fine**; check passwords, tokens and group membership.

The extra Kubernetes layers (old trust kept in running Pods, Pods that never start) are in [[kubernetes-trust-freeipa-ca_en#9. Troubleshooting|VI-F-01 Kubernetes: Trusting the FreeIPA CA]].

## 7. Summary

```text
ISSUE    requester key pair → CSR → CA checks identity & policy → CA signs → leaf certificate
TRUST    CA certificate obtained over an authenticated channel → client trust store
CONNECT  server sends leaf + intermediates, signs the transcript → client checks chain, name,
         time, purpose → ephemeral keys → encrypted session
```

Almost every TLS mistake comes from mixing these three jobs up: giving a client a server certificate when it only needs to trust the CA, copying a CA key where only the CA certificate belongs, or expecting TLS to log the user in.
