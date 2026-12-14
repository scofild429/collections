---
title: "VI Security"
cssclasses: [reading-index]
---

Trace how a key, certificate or directory entry becomes a login. Follow trust from cryptographic primitives to a host, a web application or a Kubernetes workload.

- **[[security/pki/index|VI-A Cryptography and PKI]]** — Use the diagrams, reading paths and security principles in [[identity-and-pki-overview_en|VI-A-01 Identity and PKI]] ([[identity-and-pki-overview_zh|VI-A-01 身份与 PKI 总览]]) to connect encryption, signatures and certificates to TLS, email and stored files.
- **[[security/tls/index|VI-B TLS]]** — Trace a TLS handshake to see how a client verifies a live server. Then manage the trust store on Linux.
- **[[security/file-encryption/index|VI-C File encryption]]** — Protect a message or file with GPG or mount an encrypted directory with gocryptfs.
- **[[security/ssh/index|VI-D SSH]]** — Set up SSH access. Our machines trust individual host and user keys directly. SSH can also use certificates.
- **[[security/freeipa/index|VI-E FreeIPA]]** — Build a domain on Rocky Linux 10. Our FreeIPA service stores SSH keys, provides Kerberos login and acts as the identity and certificate authority.
- **[[security/kubernetes-certificates/index|VI-F Kubernetes certificates]]** — Put the FreeIPA CA to work in Kubernetes. A client Pod verifies a service and a server Pod presents its own certificate.
- **[[security/ldap/index|VI-G LDAP]]** — Explore a directory with sample entries and use it to integrate an application.
- **[[security/web-sso/index|VI-H Web single sign-on]]** — Follow a person’s directory entry into a web session through OAuth, OIDC, JWT and Keycloak.
- **[[security/unix-identity/index|VI-I Unix identity]]** — Follow SSSD, NSS and PAM into a Linux login. Then trace the user and group IDs that workloads present to shared storage.
