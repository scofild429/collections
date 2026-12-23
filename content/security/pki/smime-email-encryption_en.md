---
title: "VI-A-06 S/MIME for E-mail"
aliases:
  - S/MIME
permalink: infra/cryptography_and_certificates/smime_email_encryption_en
---

[[smime-email-encryption_zh|VI-A-06 中文版]] · [[security/pki/index|VI-A Cryptography and PKI]] · [[identity-and-pki-overview_en|VI-A-01 Identity and PKI Overview]]

S/MIME applies the building blocks from [[cryptography-fundamentals_en|VI-A-02 Cryptography Fundamentals]] (signatures and hybrid encryption) and [[pki-and-x509-certificates_en|VI-A-04 X.509 certificates]] to email. **S/MIME** lets you sign an email (so the reader can check it really came from you and wasn't changed) and encrypt it (so only the intended reader can open it).

This page explains signing and encryption, what stays visible anyway, a hands-on test with `openssl cms`, and setting up a university email certificate in Thunderbird. Unlike TLS and SSH, S/MIME protects messages *while they're stored*, not just while they travel, which is why it has no forward secrecy.

![VI-A-03 Panel ③ of the poster: S/MIME signing, encryption and Thunderbird setup](cryptography_ssh_workflow_a3.svg)

## 1. What S/MIME is

S/MIME (RFC 8551) wraps email in **CMS** structures (RFC 5652): `SignedData` for signatures, and `EnvelopedData` or `AuthEnvelopedData` for encryption. It works **end to end between mail programs**; mail servers only store and pass on sealed packages they can't read.

Certificates used for S/MIME carry the email address in a SAN `rfc822Name` field and the usage label (EKU) `emailProtection`.

## 2. Signing a message

```text
Alice: message ──► sign with Alice's PRIVATE key ──► multipart/signed (text + smime.p7s with Alice's certificate chain) ──► Bob
Bob:   verify the signature with the public key in Alice's certificate
       → validate the chain to a trusted CA, purpose = emailProtection
       → check that the certificate's e-mail address equals the From: address
```

- Alice needs her certificate **and** its private key. Bob needs **no** key of his own to check it.
- The usual format is **detached** (`multipart/signed` with `smime.p7s`), so mail programs without S/MIME still show the text. The sealed form (`application/pkcs7-mime; smime-type=signed-data`) hides the text from them.
- A signed mail is **not encrypted**. Because the signature carries Alice's certificate, a signed mail is also how Bob usually **gets Alice's certificate**.

## 3. Encrypting a message

```text
Alice obtains Bob's encryption certificate (from his signed mail, a directory or LDAP) → validates it
Alice: random K → encrypt the message with K (AES-GCM or AES-CBC)
       → protect K with Bob's public key, AND with Alice's own public key (sent-folder copy)
Bob:   recover K with Bob's PRIVATE key → decrypt
```

This is exactly the hybrid encryption of [[cryptography-fundamentals_en#6.2 Hybrid encryption|VI-A-02 Cryptography Fundamentals]].

- Alice needs Bob's **valid, trusted certificate with a key that's allowed to encrypt**: `keyEncipherment` for RSA, `keyAgreement` for EC. Some CAs issue separate certificates for signing and for encryption.
- Thunderbird adds a "locked K" for **Alice's own certificate** so she can read her own Sent folder.
- **Keep every old decryption key.** Stored mail stays locked with the key that was in use when it arrived. Delete the old private key after renewing your certificate, and that mail is gone for good.
- **No forward secrecy.** Anyone who later gets hold of Bob's private key can open every stored message ever encrypted to it. The same goes for an attacker who records mail today, hoping to break it with a future quantum computer ("harvest now, decrypt later"): the RSA and ECDH methods used here can both be broken by quantum computers.

## 4. Sign and encrypt together, and what stays visible

- Mail programs normally **sign first, then encrypt** the signed message, so the signature (and who signed) is hidden inside the encryption. Watch out for someone quietly forwarding your signed mail to others ([[cryptography-fundamentals_en#8.1 What a valid signature does not prove|VI-A-02 what a signature does not prove]]).
- **Visible even in an encrypted S/MIME mail:** `From`, `To`, `Cc`, `Date`, **`Subject`** (in classic S/MIME), the size and the servers' routing lines. Some mail programs offer *header protection* (the real Subject inside, a stand-in outside), but don't count on it.
- **EFAIL (2018)** took advantage of the fact that CBC-mode `EnvelopedData` could be tampered with unnoticed, to leak the readable text through HTML content. Defenses: encryption that also detects tampering (AEAD: `AuthEnvelopedData` with AES-GCM, RFC 5083/5084, recommended by S/MIME 4.0) and not loading remote content in mail. Support for `AuthEnvelopedData` differs between mail programs.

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

The university gave me a certificate, a private key, the chain, a combined certificate-plus-chain file and a `.p12`. Because the provider handed over the private key, the provider made it (what that means is in [[pki-and-x509-certificates_en#4. The CSR and who generates the key|VI-A-04 PKI and X.509 §4]]).

### 6.1 Check the material before importing

```bash
openssl pkey -in private-key.pem -pubout | openssl sha256      # must match ↓
openssl x509 -in certificate.pem -noout -pubkey | openssl sha256
openssl x509 -in certificate.pem -noout -subject -ext subjectAltName,extendedKeyUsage -dates
#   expect: email:<your university address>, E-mail Protection, a future notAfter
```

### 6.2 Get a `.p12` file

Use the supplied `.p12`, or build one from the PEM files:

```bash
umask 077
openssl pkcs12 -export -name "University S/MIME" \
  -inkey private-key.pem -in certificate.pem -certfile chain.pem \
  -out university-email.p12            # prompts for a strong export password
```

OpenSSL 3 writes AES-256-CBC with PBKDF2 and a SHA-256 MAC, which current Thunderbird can import. Only add `-legacy` if an *old* program refuses the file.

### 6.3 Import it into Thunderbird

Menu names vary slightly between versions.

1. ≡ → **Settings → Privacy & Security → Certificates → Manage Certificates**. The same dialog opens from Account Settings → End-To-End Encryption → **Manage S/MIME Certificates**.
2. **Your Certificates → Import…** → choose the `.p12` → enter its password.
3. If the CA that issued it isn't trusted yet (Thunderbird doesn't offer your certificate, or shows it as invalid), import the root and intermediate on the **Authorities** tab and switch on trust **to identify email users**. You can only pick certificates Thunderbird considers valid.
4. **Account Settings → (your university account) → End-To-End Encryption → S/MIME:** select the personal certificate for **digital signing** and for **encryption** (the same certificate if its key usage allows both).
5. If you like, sign by default. When writing, use the Security / Encrypt toolbar options; choose S/MIME if OpenPGP is also set up.
6. **Test:** send a *signed* mail to a colleague whose mail program supports S/MIME, check the signature shows as valid, and ask them to reply *signed*. Now each of you has the other's certificate (Certificate Manager → **People**) and you can send *encrypted* mail.

### 6.4 What about Gmail?

S/MIME is done by your mail program, not the mail provider:

- Thunderbird can sign and encrypt over **any** IMAP/SMTP account, Gmail included.
- The university certificate is tied to your **university address**. Signing mail sent *from* a Gmail address with it gives the recipient an "address doesn't match" warning; use it from your university address.
- Only Gmail's **web page** (hosted S/MIME) depends on the account type: it exists in certain Google Workspace editions, and only when an administrator switches it on. Personal Gmail on the web can't check or open S/MIME mail.
- So a real end-to-end test needs **two mail programs that support S/MIME**, each with a certificate that matches the address it sends from.

## 7. S/MIME compared with transport and domain mechanisms

| Mechanism | What it protects | What it does not |
|---|---|---|
| SMTP/IMAP over TLS (STARTTLS, implicit TLS) | Each step between servers, one at a time | Content sitting on servers; steps you don't control. "Use it if available" STARTTLS can be stripped away by an attacker unless MTA-STS or DANE is enforced |
| DKIM / SPF / DMARC | That the **sending domain's** servers signed or sent the mail | Not end to end; says nothing about the individual sender; keeps nothing secret |
| S/MIME signature | That the content wasn't changed, and that it came from the **person holding the key** (through certificate trust) | Secrecy; classic S/MIME doesn't protect the Subject or other headers |
| S/MIME encryption | Body and attachments, readable only by the intended key holders | Sender, recipients, Date, **Subject** (classic), size, routing; forward secrecy |

If the computer at either end is hacked, none of these help once the readable text is there.
