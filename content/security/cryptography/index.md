---
title: "Cryptography and certificates"
permalink: infra/cryptography_and_certificates/index
---

Follow a public key from a signature to a certificate, then see how software checks it in a real connection. The file encryption notes cover protecting stored data.

The [[identity-and-pki-overview_en|Identity and PKI reading guide]] ([[identity-and-pki-overview_zh|身份与 PKI 总览]]) maps the principles shared by [[security/access/index|infrastructure access]] and [[security/identity/index|web and cross-system identity]].

## Topics

1. **[[security/cryptography/pki/index|Public key infrastructure]]** — Start with encryption and signatures, then follow a CA signature into a certificate and see how S/MIME uses it in email.
2. **[[security/cryptography/tls/index|TLS]]** — Verify a server during a connection and manage Linux trust stores.
3. **[[security/cryptography/file-encryption/index|File encryption]]** — Protect a message or file with GPG or mount an encrypted directory with gocryptfs.

## Reading order

Start with [[cryptography-fundamentals_en|cryptography fundamentals]] and [[pki-and-x509-certificates_en|X.509 certificates]]. Continue to [[tls-handshake-and-verification_en|a TLS handshake]] for a live connection or [[smime-email-encryption_en|S/MIME]] for stored email.
