---
title: "VI-A Cryptography and PKI"
permalink: infra/cryptography_and_certificates/index
cssclasses: [reading-index]
---

Start with encryption, signatures and hashes, then see how a certificate binds a key to a name. S/MIME applies the same trust model to stored email.

- **[[identity-and-pki-overview_en|VI-A-01 Identity and PKI]]** — Use the four posters and reading paths to connect the security principles behind cryptography, infrastructure access and identity.
- **[[cryptography-fundamentals_en|VI-A-02 Cryptography Basics]]** — Compare what encryption, hashes, MACs and signatures each provide.
- **[VI-A-03 Cryptography and SSH workflow (SVG)](cryptography_ssh_workflow_a3.svg)** — Follow a key pair from its creation to host and user authentication.
- **[[pki-and-x509-certificates_en|VI-A-04 PKI and X.509]]** — Follow the CA’s signature to see how a certificate binds a public key to a name.
- **[VI-A-05 Keys, signatures and certificates (SVG)](pki_keys_signatures_certificates.svg)** — Trace the signatures in a certificate chain. Continue with [[security/tls/index|VI-B TLS verification]] or follow certificate issuance in [[freeipa-certificate-authority_en|VI-E-08 the FreeIPA CA]].
- **[[smime-email-encryption_en|VI-A-06 S/MIME for E-mail]]** — Apply the same certificates to signing and encrypting stored email.
