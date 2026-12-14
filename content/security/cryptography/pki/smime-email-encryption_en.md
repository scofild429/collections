---
title: "VI.A.06 S/MIME: Signing and Encrypting E-mail with Certificates"
aliases:
  - S/MIME
permalink: infra/cryptography_and_certificates/smime_email_encryption_en
---

[[smime-email-encryption_zh|VI.A.06 中文版]] · [[security/cryptography/pki/index|VI.A.00 Public key infrastructure]] · [[identity-and-pki-overview_en|VI.A.01 Identity and PKI Overview]]

S/MIME applies the building blocks from [[cryptography-fundamentals_en|VI.A.02 Cryptography Fundamentals]] (signatures and hybrid encryption) and [[pki-and-x509-certificates_en|VI.A.04 X.509 certificates]] to stored e-mail. This note explains signing and encryption, what stays visible, a hands-on test with `openssl cms`, and the setup of a university e-mail certificate in Thunderbird. Unlike TLS and SSH, S/MIME protects messages *at rest*, which is why it has no forward secrecy.

![VI.A.03 Panel ⑤ of the poster: S/MIME signing, encryption and Thunderbird setup](cryptography_ssh_workflow_a3.svg)

## 1. What S/MIME is

S/MIME (RFC 8551) wraps MIME e-mail in **CMS** structures (RFC 5652): `SignedData` for signatures, and `EnvelopedData` or `AuthEnvelopedData` for encryption. It is **end-to-end between mail clients**; mail servers only store and forward opaque blobs.

Certificates used for S/MIME carry the mailbox address in a SAN `rfc822Name` and the EKU `emailProtection`.

## 2. Signing a message

```text
Alice: message ──► sign with Alice's PRIVATE key ──► multipart/signed (text + smime.p7s with Alice's certificate chain) ──► Bob
Bob:   verify the signature with the public key in Alice's certificate
       → validate the chain to a trusted CA, purpose = emailProtection
       → check that the certificate's e-mail address equals the From: address
```

- Alice needs her certificate **and** its private key. Bob needs **no** key of his own to verify.
- The usual format is **detached** (`multipart/signed` with `smime.p7s`), so clients without S/MIME still show the text. The opaque form (`application/pkcs7-mime; smime-type=signed-data`) hides the text from them.
- A signed mail is **not encrypted**. Because the signature carries Alice's certificate, a signed mail is also how Bob usually **obtains Alice's certificate**.

## 3. Encrypting a message

```text
Alice obtains Bob's encryption certificate (from his signed mail, a directory or LDAP) → validates it
Alice: random K → encrypt the message with K (AES-GCM or AES-CBC)
       → protect K with Bob's public key, AND with Alice's own public key (sent-folder copy)
Bob:   recover K with Bob's PRIVATE key → decrypt
```

This is exactly the hybrid encryption of [[cryptography-fundamentals_en#6.2 Hybrid encryption|VI.A.02 Cryptography Fundamentals]].

- Alice needs Bob's **valid, trusted certificate with an encryption-capable key**: `keyEncipherment` for RSA, `keyAgreement` for EC. Some CAs issue separate signing and encryption certificates.
- Thunderbird adds a "protected K" for **Alice's own certificate** so she can read her Sent folder.
- **Keep every old decryption key.** Stored mail stays encrypted under the key that was current when it arrived. Delete the old private key after renewing your certificate, and that mail is gone for good.
- **No forward secrecy.** Anyone who later obtains Bob's private key can decrypt every stored message ever encrypted to it. The same holds for an attacker who records mail today for future quantum decryption ("harvest now, decrypt later"): RSA and ECDH key transport are both quantum-vulnerable.

## 4. Sign and encrypt together, and what stays visible

- Clients normally **sign first, then encrypt** the signed message, so the signature (and the signer's identity) is hidden inside the encryption. Mind surreptitious forwarding ([[cryptography-fundamentals_en#8.1 What a valid signature does not prove|VI.A.02 what a signature does not prove]]).
- **Visible even in an encrypted S/MIME mail:** `From`, `To`, `Cc`, `Date`, **`Subject`** (in classic S/MIME), the size and the server routing headers. Some clients implement *header protection* (a real Subject inside, a placeholder outside), but do not rely on it.
- **EFAIL (2018)** exploited the malleability of CBC-mode `EnvelopedData` to exfiltrate plaintext through HTML content. Mitigations: AEAD (`AuthEnvelopedData` with AES-GCM, RFC 5083/5084, recommended by S/MIME 4.0) and not loading remote content in mail. Client support for `AuthEnvelopedData` varies.

## 5. Hands-on with `openssl cms`

```bash
# Alice signs (detached multipart/signed, includes the intermediate)
openssl cms -sign -signer alice.pem -inkey alice.key -certfile chain.pem \
  -in mail.txt -out signed.eml
# Bob verifies against a trusted root, for the S/MIME signing purpose
openssl cms -verify -CAfile root.pem -purpose smimesign -in signed.eml -out /dev/null
#   -> CMS Verification successful

# Alice encrypts the signed mail to Bob AND to herself, with AES-256-GCM (AuthEnvelopedData)
openssl cms -encrypt -aes-256-gcm -in signed.eml -out enc.eml bob.pem alice.pem
#   Content-Type: application/pkcs7-mime; smime-type=authEnveloped-data
# Optional: OAEP instead of the default PKCS#1 v1.5 RSA key transport
#   add:  -recip bob.pem -keyopt rsa_padding_mode:oaep

# Bob decrypts with his private key, then verifies Alice's inner signature
openssl cms -decrypt -recip bob.pem -inkey bob.key -in enc.eml -out dec.eml
openssl cms -verify -CAfile root.pem -in dec.eml
# Alice can also decrypt her own sent copy with alice.key
```

`openssl cms -cmsout -print -in enc.eml` shows **two** `KeyTransRecipientInfo` entries (Bob and Alice) and one `aes-256-gcm` content encryption: the hybrid structure, made visible.

## 6. A university e-mail certificate in Thunderbird

The university supplied a certificate, a private key, the chain, a combined certificate-plus-chain file and a `.p12`. Because the provider handed you the private key, the provider generated it ([[pki-and-x509-certificates_en#4. The CSR and who generates the key|VI.A.04 consequences]]).

**1. Check the material before importing.**

```bash
openssl pkey -in private-key.pem -pubout | openssl sha256      # must match ↓
openssl x509 -in certificate.pem -noout -pubkey | openssl sha256
openssl x509 -in certificate.pem -noout -subject -ext subjectAltName,extendedKeyUsage -dates
#   expect: email:<your university address>, E-mail Protection, a future notAfter
```

**2. Use the supplied `.p12`, or build one from the PEM files.**

```bash
umask 077
openssl pkcs12 -export -name "University S/MIME" \
  -inkey private-key.pem -in certificate.pem -certfile chain.pem \
  -out university-email.p12            # prompts for a strong export password
```

OpenSSL 3 writes AES-256-CBC with PBKDF2 and a SHA-256 MAC, which current Thunderbird imports. Add `-legacy` only if an *old* importer refuses the file.

**3. Thunderbird** (menu names vary slightly between versions):

1. ≡ → **Settings → Privacy & Security → Certificates → Manage Certificates**. The same dialog opens from Account Settings → End-To-End Encryption → **Manage S/MIME Certificates**.
2. **Your Certificates → Import…** → choose the `.p12` → enter its password.
3. If the issuing CA is not already trusted (Thunderbird does not offer your certificate, or shows it as invalid), import the root and intermediate on the **Authorities** tab and enable trust **to identify email users**. Only certificates Thunderbird considers valid can be selected.
4. **Account Settings → (your university account) → End-To-End Encryption → S/MIME:** select the personal certificate for **digital signing** and for **encryption** (the same certificate if its key usage allows both).
5. Optionally sign by default. When composing, use the Security / Encrypt toolbar options; choose S/MIME if OpenPGP is also configured.
6. **Test:** send a *signed* mail to a colleague with an S/MIME-capable client, confirm the signature shows as valid, and let them reply *signed*. Now each of you holds the other's certificate (Certificate Manager → **People**) and can send *encrypted* mail.

**Gmail.** S/MIME is done by the client, not the mail provider:

- Thunderbird can sign and encrypt over **any** IMAP/SMTP account, Gmail included.
- The university certificate is bound to your **university address**. Signing mail sent *from* a Gmail address with it gives the recipient an address-mismatch warning; use it from the university identity.
- Only Gmail's **web interface** (hosted S/MIME) depends on the account type: it exists in certain Google Workspace editions, and only when an administrator enables it. Personal Gmail on the web cannot verify or decrypt S/MIME.
- A meaningful end-to-end test therefore needs **two S/MIME-capable clients**, each with a certificate that matches the address it sends from.

## 7. S/MIME compared with transport and domain mechanisms

| Mechanism | What it protects | What it does not |
|---|---|---|
| SMTP/IMAP over TLS (STARTTLS, implicit TLS) | Each network hop separately | Content on servers; hops you do not control. Opportunistic STARTTLS can be downgraded unless MTA-STS or DANE is enforced |
| DKIM / SPF / DMARC | That the **sending domain's** servers signed or sent the mail | Not end-to-end; nothing about the individual sender; no confidentiality |
| S/MIME signature | Content integrity plus origin authentication of the **individual key holder** (through certificate trust) | Confidentiality; classic S/MIME does not protect the Subject or other headers |
| S/MIME encryption | Body and attachments, for the intended key holders only | Sender, recipients, Date, **Subject** (classic), size, routing; forward secrecy |

A compromised endpoint defeats all of these once plaintext exists there.
