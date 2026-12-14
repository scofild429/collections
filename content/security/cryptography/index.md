---
title: "VI.A–C.– Cryptography and certificates"
permalink: infra/cryptography_and_certificates/index
cssclasses: [reading-index]
---

Follow a public key from a signature to a certificate, then see how software checks it in a real connection. The file encryption notes cover protecting stored data.

- **[[security/cryptography/pki/index|VI.A.00 Public key infrastructure]]** — Use the [[identity-and-pki-overview_en|VI.A.01 Identity and PKI guide]] ([[identity-and-pki-overview_zh|VI.A.01 身份与 PKI 总览]]) to connect [[security/access/index|VI.D–F.– infrastructure access]] with [[security/identity/index|VI.G–I.– web and cross-system identity]]. Follow [[cryptography-fundamentals_en|VI.A.02 encryption and signatures]] into [[pki-and-x509-certificates_en|VI.A.04 X.509 certificates]] and [[smime-email-encryption_en|VI.A.06 S/MIME for stored email]].
- **[[security/cryptography/tls/index|VI.B.00 TLS]]** — Trace [[tls-handshake-and-verification_en|VI.B.01 a TLS handshake]] to see how a client verifies a live server. Then manage the trust store on Linux.
- **[[security/cryptography/file-encryption/index|VI.C.00 File encryption]]** — Protect a message or file with GPG or mount an encrypted directory with gocryptfs.
