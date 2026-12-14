---
title: "Infrastructure access"
permalink: infra/ssh_freeipa_and_kubernetes/index
---

Set up SSH access, build a FreeIPA domain on Rocky Linux 10 and provide the certificates that Kubernetes clients and servers need.

Our machines use the keys and certificates described in [[security/cryptography/index|Cryptography and Certificates]]. SSH trusts keys directly in this setup. FreeIPA stores SSH keys, provides Kerberos login and acts as our identity and certificate authority. Kubernetes uses that CA.

Start with [[identity-and-pki-overview_en|Identity and PKI]] ([[identity-and-pki-overview_zh|身份与 PKI：总览与阅读指南]]).

## Topics

1. **[[security/access/ssh/index|SSH]]** — Start with host and user keys. SSH usually trusts keys individually and can also use certificates.
2. **[[security/access/freeipa/index|FreeIPA]]** — Build and run a domain on Rocky Linux 10. The certificate authority notes build on [[pki-and-x509-certificates_en|PKI and X.509]].
3. **[[security/access/kubernetes-certificates/index|Kubernetes certificates]]** — Follow the two directions of trust with the FreeIPA CA. A client Pod verifies a service and a server Pod presents its own certificate.

## Next

Follow FreeIPA users into [[security/identity/index|web applications, Linux and shared storage]].
