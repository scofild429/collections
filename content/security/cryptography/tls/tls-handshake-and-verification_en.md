---
title: "VI.B.01 TLS Handshake and Certificate Verification"
aliases:
  - TLS
permalink: infra/cryptography_and_certificates/tls_handshake_and_verification_en
---

[[tls-handshake-and-verification_zh|VI.B.01 中文版]] · [[security/cryptography/tls/index|VI.B.00 TLS]] · [[identity-and-pki-overview_en|VI.A.01 Identity and PKI Overview]]

TLS is where certificates meet a live connection. This note follows one HTTPS connection (a client reaching the FreeIPA Web UI at `ipa01.idm.example.com`) through the TLS 1.3 handshake, lists exactly what the client checks, compares one-way TLS with mutual TLS, and shows how to test and debug with `openssl s_client` and `curl`. It assumes [[cryptography-fundamentals_en|VI.A.02 key agreement and signatures]] and [[pki-and-x509-certificates_en|VI.A.04 certificates and path validation]].

![VI.A.03 Panel ④ of the poster: the TLS 1.3 handshake](cryptography_ssh_workflow_a3.svg)

## 1. What TLS gives you, and what it does not

TLS gives a connection three properties:

- **Confidentiality:** other parties cannot read the traffic.
- **Integrity:** other parties cannot silently modify it.
- **Server authentication:** the endpoint really is the server named in the URL, not an impostor.

**TLS is not application authorization.** A verified HTTPS or LDAPS connection only says *which server* you reached and that nobody can read or change the traffic. The server may still reject you: who the *user* is and what they may do is decided separately by passwords, Kerberos tickets or OIDC tokens ([[oauth2-oidc-and-jwt_en|VI.H.01 OAuth 2.0 and OIDC]], [[freeipa-ldap-and-kerberos_en|VI.E.07 LDAP and Kerberos]]). A successful TLS connection does not prove that the caller is a FreeIPA user, a member of a project or allowed to read storage.

## 2. The TLS 1.3 handshake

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

- **The certificate private key only signs.** `CertificateVerify` is a signature over the handshake transcript (M₃ in the PKI diagram, steps ⑪ and ⑫). It proves that the server holds the private key matching the certificate, and it binds the ephemeral key exchange to that identity, which defeats a man in the middle. The transcript is new for every handshake, so the signature cannot be replayed.
- **Session keys come from the ephemeral exchange**, not from the certificate key, which gives forward secrecy ([[cryptography-fundamentals_en#6.3 Interactive protocols use ephemeral key agreement instead|VI.A.02 why]]).
- With OpenSSL 3.5 a client and server negotiate `TLSv1.3`, `TLS_AES_256_GCM_SHA384` and the hybrid post-quantum group **`X25519MLKEM768`** by default.
- **The CA is not contacted.** The CA private key never leaves the CA, and one CA certificate in the client's trust store validates every leaf that CA has issued.

The server is authenticated only when **both** checks pass: the certificate binds the name to the public key (step ⑩), and `CertificateVerify` proves possession of the matching private key (step ⑫).

## 3. What the client checks on every connection

1. **Resolve the name.** DNS gives an address, not trust.
2. **Connect and send ClientHello** with **SNI** (the server name, so the server can choose the right certificate) and a key share.
3. **Build the chain** from the server's leaf up to a **locally installed** trust anchor, checking each signature, `CA:TRUE` and path constraints. A root sent by the server is not trusted just because it arrived (OpenSSL error 19).
4. **Check the validity period** against the local clock. This is why time synchronisation matters.
5. **Check the name:** the host name the client asked for must be in a **DNS SAN** (an IP SAN when connecting by IP address). The CN is not used (RFC 9525).
6. **Check purpose and revocation:** the EKU must include `serverAuth`; check CRL/OCSP if the client enforces it (for FreeIPA certificates the CRL and OCSP live at `ipa-ca.idm.example.com`).
7. **Verify `CertificateVerify` and `Finished`**, derive session keys, and exchange encrypted application data.

## 4. One-way TLS and mutual TLS (mTLS)

| | Server-authenticated TLS | Mutual TLS |
|---|---|---|
| Server presents a certificate and proves key possession | Yes | Yes |
| Client presents a certificate and proves key possession | No | Yes (server sends `CertificateRequest`) |
| Client trusts the server's CA | Yes | Yes |
| Server trusts the client's CA | Not needed | Yes |
| Application permissions still needed | Yes | Yes |

Do not hand out client certificates merely so that clients can connect to an HTTPS or LDAPS service; ordinary TLS plus application authentication is enough. Use mTLS only when both sides support it and the authentication model requires it.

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
| `-connect host:port` | TCP endpoint to test |
| `-servername` | Sends SNI so the server picks the right certificate. It does **not** check the name |
| `-verify_hostname` | Checks the certificate's DNS SAN against this name (error 62 `hostname mismatch` if wrong) |
| `-CAfile` | Trust anchor(s) to verify against, instead of relying on the default store |
| `-verify_return_error` | Aborts the handshake on any verification error; without it s_client only reports the error and carries on |
| `-showcerts` | Prints every certificate the server sends, to check the presented chain |
| `</dev/null` | Closes stdin so the command exits after the handshake |

Without `-verify_hostname` and `-verify_return_error` a "successful" `s_client` run proves very little. For LDAP with StartTLS add `-starttls ldap` and connect to port 389. LDAPS, StartTLS and AD's SASL signing are compared in [[ldap-security_en#4. Encryption in transit|VI.G.10 LDAP Security, section 4]].

### 5.2 `curl`

```bash
curl -sS --cacert ./ipa-ca.crt https://ipa01.idm.example.com/ipa/ui/ \
  -o /dev/null -w '%{http_code}\n'
echo "curl exit code: $?"

# test a name before DNS has it; name checks still apply
curl -sS --cacert ./ipa-ca.crt --resolve app.idm.example.com:443:192.168.1.80 \
  https://app.idm.example.com/ -o /dev/null -w '%{http_code}\n'
```

curl exit code **0** means TLS succeeded, whatever the HTTP status: a 302 redirect or a 401 is still a TLS success. A certificate failure prints `000` and exits with **60**. Never "fix" a failure with `-k` / `--insecure`, which turns verification off.

### 5.3 Error messages and what they mean

| Message | Meaning |
|---|---|
| curl exit 60, OpenSSL error **20** `unable to get local issuer certificate` | The anchor (or an intermediate) is missing: the server sent only its leaf, or the client does not use the CA file you think it uses |
| OpenSSL error **19** `self-signed certificate in certificate chain` | The server sent the root, but the client does not trust it |
| OpenSSL error **62** `hostname mismatch` | The name you connected to is not in the SAN |
| `certificate has expired` / `certificate is not yet valid` | Validity window or clock skew |
| error **26** `unsuitable certificate purpose` | Wrong EKU, e.g. a client or S/MIME certificate on a server |
| Go: `x509: certificate signed by unknown authority` | Same as error 20 |
| Java: `PKIX path building failed` | The truststore lacks the CA |

## 6. Reading failures by layer

Work up the stack and fix the lowest broken layer first:

1. **DNS:** `Could not resolve host`. The client cannot resolve the name (check the resolver it actually uses).
2. **Network:** timeout or `Connection refused`. Firewall, routing or the service is down. No certificate has been looked at yet.
3. **Trust:** curl exit 60, OpenSSL error 20 or 19. Check that the CA file is present *and used*.
4. **Identity:** error 62. Connect with the FQDN that is in the certificate, or reissue the certificate with the right SAN.
5. **Time:** expired / not yet valid. Check clocks and the certificate dates.
6. **Authentication / authorization:** HTTP 401/403, LDAP bind failure. **TLS is already fine**; check credentials, tokens and group membership.

The Kubernetes-specific layers (cached trust in running Pods, Pods that never start) are in [[kubernetes-trust-freeipa-ca_en#9. Troubleshooting|VI.F.01 Kubernetes: Trusting the FreeIPA CA]].

## 7. Summary

```text
ISSUE    requester key pair → CSR → CA checks identity & policy → CA signs → leaf certificate
TRUST    CA certificate obtained over an authenticated channel → client trust store
CONNECT  server sends leaf + intermediates, signs the transcript → client checks chain, name,
         time, purpose → ephemeral keys → encrypted session
```

Almost every TLS misconfiguration comes from mixing these three operations up: giving a client a server certificate when it only needs trust, copying a CA key where only the CA certificate belongs, or expecting TLS to log the user in.
