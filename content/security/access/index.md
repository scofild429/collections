---
title: "VI.D–F.– Infrastructure access"
permalink: infra/ssh_freeipa_and_kubernetes/index
cssclasses: [reading-index]
---

Set up SSH access, build a FreeIPA domain on Rocky Linux 10 and provide the certificates that Kubernetes clients and servers need.

- **[[security/access/ssh/index|VI.D.00 SSH]]** — Start with [[identity-and-pki-overview_en|VI.A.01 Identity and PKI]] ([[identity-and-pki-overview_zh|VI.A.01 身份与 PKI：总览与阅读指南]]) and the keys in [[security/cryptography/index|VI.A–C.– Cryptography and certificates]]. Our machines trust individual host and user keys directly. SSH can also use certificates.
- **[[security/access/freeipa/index|VI.E.00 FreeIPA]]** — Build a domain on Rocky Linux 10. Our FreeIPA service stores SSH keys, provides Kerberos login and acts as the identity and certificate authority. Review [[pki-and-x509-certificates_en|VI.A.04 PKI and X.509]] for how the CA works.
- **[[security/access/kubernetes-certificates/index|VI.F.00 Kubernetes certificates]]** — Follow the two directions of trust with the FreeIPA CA. A client Pod verifies a service and a server Pod presents its own certificate. Follow the same users into [[security/identity/index|VI.G–I.– web applications, Linux and shared storage]].
