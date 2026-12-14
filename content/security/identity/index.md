---
title: "VI.G–I.– Identity management"
permalink: infra/web_and_cross_system_identity/index
cssclasses: [reading-index]
---

Follow a person’s directory entry into a web session or a Linux login. Then trace the user and group IDs that workloads present to shared storage.

- **[[security/identity/ldap/index|VI.G.00 LDAP]]** — The [[identity-and-pki-overview_en|VI.A.01 Identity and PKI guide]] ([[identity-and-pki-overview_zh|VI.A.01 身份与 PKI：总览与阅读指南]]) locates the directory in the login flow. Explore the sample entries and use them to integrate an application.
- **[[security/identity/web-sso/index|VI.H.00 Web single sign-on]]** — Follow OAuth, OIDC and JWT through a Keycloak login backed by [[security/access/freeipa/index|VI.E.00 FreeIPA]]. Review the signatures and TLS in [[security/cryptography/index|VI.A–C.– Cryptography and certificates]].
- **[[security/identity/unix-identity/index|VI.I.00 Unix identity across systems]]** — Follow SSSD, NSS and PAM into a Linux session, then join the web and Linux paths through UID and GID mapping.
