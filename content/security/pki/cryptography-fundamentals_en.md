---
title: "VI-A-02 Cryptography Basics"
aliases:
  - Cryptography
permalink: infra/cryptography_and_certificates/cryptography_fundamentals_en
---

[[cryptography-fundamentals_zh|VI-A-02 中文版]] · [[security/pki/index|VI-A Cryptography and PKI]] · [[identity-and-pki-overview_en|VI-A-01 Identity and PKI Overview]]

Every later note (certificates, TLS, SSH, FreeIPA, OIDC tokens) is built from the same few pieces: locks, seals and fingerprints for data. This page explains those pieces and what each one does, and doesn't, promise. How a public key gets tied to a name is the next step: [[pki-and-x509-certificates_en|VI-A-04 PKI and X.509 Certificates]]. The map of all notes is in [[identity-and-pki-overview_en|VI-A-01 the overview]].

Panels ① and ② of the poster below show this page. The other panels belong to the S/MIME and SSH notes. Certificates, the TLS handshake and the SSH login have a poster of their own, [VI-A-05 PKI, TLS and SSH in one picture](pki_keys_signatures_certificates.svg).

![VI-A-03 Cryptography, S/MIME and SSH keys: A3 poster. Panel ① fundamentals, panel ② encryption and signatures](cryptography_ssh_workflow_a3.svg)

## 1. Different problems, different mechanisms

Cryptography gives you several **separate** protections. Most mistakes come from assuming that having one means you have another.

| Protection | Question it answers | Usual tool |
|---|---|---|
| Confidentiality (secrecy) | Who can read it? | Encryption: shared-key AEAD for the data; a public key or KEM to deliver that key |
| Integrity (no tampering) | Was it changed? | MAC, AEAD tag, digital signature |
| Authentication (who) | Who made it, or who am I talking to? | MAC (shared key), digital signature, challenge and response, certificate |
| Non-repudiation (no denying it) | Can the author later deny it to someone else? | Digital signature, plus a trusted link between key and person, plus keeping the key safe. **Not** a MAC: both sides hold the MAC key |
| Authorization (permission) | What may this checked identity do? | Access rules, file permissions, `authorized_keys`, sudo rules |
| Trust | Why should I believe this public key is really theirs? | A trusted CA, a checked fingerprint, a key set up in advance, an SSH CA |

Two more show up in protocols:

- **Freshness:** is this an old message being played back? One-time numbers (nonces), timestamps and tying messages to one session prevent that.
- **Forward secrecy:** if someone steals a long-lived key, can they read past sessions? One-time key agreement (section 5) prevents that.

## 2. Symmetric encryption and AEAD

Both sides use the same secret key `K`, like two people sharing one house key. Anyone who has `K` can lock and unlock.

```text
Alice                                           Bob
plaintext ──► AEAD-Encrypt(K, nonce, aad) ──► ciphertext + tag ──► AEAD-Decrypt(K, nonce, aad) ──► plaintext
                                                                     (rejects if the tag is wrong)
```

**AES-GCM** and **ChaCha20-Poly1305** are *authenticated encryption with associated data* (AEAD): one step gives secrecy and tamper detection together. Unlocking fails if even one bit of the scrambled text, the tag or the extra data has changed.

- Shared-key encryption is fast and suits large amounts of data. Its hard part is **getting `K` to both sides safely**. Public-key cryptography solves that (sections 5 and 6).
- **Never reuse a nonce with the same key.** A repeated nonce leaks a mix (XOR) of the two original messages and, for GCM, lets an attacker forge tags. That's why TLS and SSH build nonces from counters.
- 128-bit keys are fine today. 256-bit keys leave plenty of room against quantum search (Grover's algorithm).

## 3. Message authentication codes (MAC)

A MAC is a checksum that needs a **key**: `tag = MAC(K, message)`. Examples are HMAC-SHA-256 and the Poly1305 or GHASH tag inside AEAD. Only people holding `K` can make or check the tag, so a MAC proves no tampering and who sent it, but only **between the key holders**.

A MAC gives **no non-repudiation**: the receiver could have made the same tag, so an outsider can't tell which of the two made it. Signatures (section 8) solve that.

## 4. Asymmetric (public-key) cryptography

A key pair holds two keys that are linked by math:

- **Private key:** secret, stays with its owner (ideally inside a security key, TPM or HSM).
- **Public key:** fine to hand out to anyone. Others use it to **check** signatures or to **encrypt / encapsulate**, depending on the algorithm.

A good picture is a mailbox with a slot: anyone can drop a letter in (public key), but only the owner has the key to open it (private key). Working out the public key from the private key is easy. Going the other way must be practically impossible.

| Algorithm | What it does | Notes |
|---|---|---|
| RSA | Delivering keys (**RSA-OAEP**) and signatures (**RSA-PSS**, or the older PKCS#1 v1.5) | ≥ 3072 bits for long-lived keys. Never "textbook" RSA. Avoid PKCS#1 v1.5 *encryption* (Bleichenbacher padding-oracle attacks) |
| Ed25519 | Signatures only (EdDSA) | The usual choice for SSH keys. It needs no fresh randomness per signature, so that can't go wrong |
| ECDSA (P-256/P-384) | Signatures only | Needs good randomness for every signature |
| X25519, ECDH (P-256) | Key agreement only | Used one-time, it gives forward secrecy |
| ML-KEM (FIPS 203) | Key encapsulation, built to resist quantum computers | Combined with X25519 in OpenSSH 10 and TLS |
| ML-DSA (FIPS 204), SLH-DSA (FIPS 205) | Signatures built to resist quantum computers | Available in OpenSSL 3.5; not yet common in SSH or S/MIME |
| AES | **Shared-key** encryption | Not a public/private-key algorithm |

**Not every public-key algorithm can do everything.** Ed25519 and ECDSA can't encrypt; X25519 and ML-KEM can't sign. And "signing = encrypting with the private key" isn't how modern signatures work (section 8).

## 5. Key agreement and key encapsulation

This is what's behind every "one-time session key" in TLS and SSH: two sides agree on a shared secret over an open line, without ever sending the secret itself.

```text
Diffie-Hellman style key agreement (e.g. X25519)

Alice: random a, sends A = a·G   ─────────────►
                                  ◄─────────────  Bob: random b, sends B = b·G
Alice computes a·B  ══════════  same shared secret  ══════════  Bob computes b·A
        └───────── KDF(shared secret, transcript) ─► symmetric session keys ─┘
```

```text
KEM style (e.g. ML-KEM-768)

Alice: generates (ek, dk), sends ek ─────────────►
                                     ◄─────────────  Bob: (ciphertext c, secret s) = Encaps(ek)
Alice: s = Decaps(dk, c)          both now hold s ─► KDF ─► session keys
```

- **Diffie-Hellman is neither signing nor encrypting.** Nobody locks a message with the other side's public key for them to open. Each side combines its own secret number with the other side's public one, and both arrive at the same result.
- **Forward secrecy:** when the one-time values are thrown away after the session, stealing the long-lived keys later doesn't reveal past session keys.
- **Key agreement alone proves nobody's identity.** An attacker can run one exchange with Alice and another with Bob, sitting in the middle. Protocols stop this by having the server **sign the record of the exchange** with a long-lived key the client already trusts: the TLS certificate key ([[tls-handshake-and-verification_en|VI-B-01 TLS]]) or the SSH host key ([[ssh-host-and-user-keys_en|VI-D-01 SSH]]).
- **Hybrid** exchanges built to resist quantum computers run X25519 and ML-KEM together and combine both secrets. The session stays safe as long as *either* algorithm holds up.

## 6. Encrypting with a public key

Alice wants to send Bob a private message.

```text
Bob's public key  ─── authentic copy (certificate, verified fingerprint) ───►  Alice

Alice                                                   Bob
message ──► Encrypt with Bob's PUBLIC key ──────────►  Decrypt with Bob's PRIVATE key ──► message
```

- Alice needs a **genuine** copy of Bob's public key; that's what certificates are for. Bob's private key goes nowhere.
- This **only keeps it secret**. It doesn't prove that Alice sent it: anyone with Bob's public key can encrypt to Bob.

### 6.1 Why the message itself is never encrypted with the public key

RSA can only encrypt something smaller than its key size minus padding. For RSA-3072 with OAEP-SHA-256 the limit is `384 − 2·32 − 2 = 318` bytes: 318 bytes encrypt, 319 bytes fail with *data too large for key size*. Public-key math is also hundreds or thousands of times slower than AES. So the public key only protects a random shared key, and that shared key locks the message. That's **hybrid encryption**: like putting the document in a locked box and mailing the box key in a sealed envelope only Bob can open.

### 6.2 Hybrid encryption

```text
Sender:
  1. Generate a random content-encryption key K (e.g. a 256-bit AES key).
  2. Encrypt the message with K using AEAD (AES-GCM) or, in legacy S/MIME, AES-CBC.
  3. Protect K for each recipient:
       - key transport:  RSA-OAEP(recipient public key, K)                       (S/MIME with RSA certificates)
       - key agreement:  ECDH(sender ephemeral, recipient key) → KEK → wrap K    (S/MIME with EC certificates)
       - KEM:            Encaps(recipient public key) → secret → wrap K          (post-quantum)
  4. Send: [protected K for each recipient] + [encrypted message].

Recipient:
  1. Recover K with their private key.
  2. Decrypt and authenticate the message with K.
```

S/MIME and OpenPGP messages are built exactly like this. Encrypting to several people, yourself included, adds one more "locked K" entry for each ([[smime-email-encryption_en|VI-A-06 S/MIME]]). The everyday OpenPGP commands are in [[gpg-encryption-and-signing_en|VI-C-01 GPG Encryption and Signing]].

### 6.3 Interactive protocols use ephemeral key agreement instead

TLS 1.3 dropped RSA key delivery completely: every full handshake uses (EC)DHE or a hybrid KEM (picking up an old session with only a pre-shared key, `psk_ke`, is the one exception). All OpenSSH key-exchange methods are based on DH, ECDH or KEM. In these protocols the long-lived keys **only sign**; they never encrypt the session key. That's why TLS and SSH have forward secrecy and encryption of stored messages, such as S/MIME, doesn't.

## 7. Cryptographic hash functions

A hash turns input of any size into a short fixed-size summary (a **digest**), for example `message → SHA-256 → 256-bit digest`. Think of it as a fingerprint for data. A secure hash promises:

- **Preimage resistance:** given a digest, you can't find an input that produces it.
- **Second-preimage resistance:** given an input, you can't find a different input with the same digest.
- **Collision resistance:** you can't find any two inputs with the same digest. Signatures depend on this.

MD5 and SHA-1 are **broken for collisions** (real SHA-1 collisions since 2017) and must not be used for signatures or certificates. Use SHA-256/384/512 or SHA-3.

A hash isn't encryption and can't be undone. On its own it **proves nothing about who sent something**: an attacker who changes the message just recalculates the hash. A digest only shows tampering when the digest itself comes from somewhere you trust, for example a fingerprint read off a server's console or a digest that's then signed. The hash of something guessable (a password, a phone number) isn't secret either, because an attacker can just try every guess. Passwords need a special slow function such as Argon2id, scrypt or bcrypt.

## 8. Digital signatures

```text
Alice (signer)                                   Bob (verifier)
message M                                        receives M + signature S
   │                                                   │
Sign(Alice PRIVATE key, M) ──► S ──────────────►  Verify(Alice PUBLIC key, M, S) ──► valid / invalid
```

- The method hashes `M` itself (RSA-PSS and ECDSA hash first; Ed25519 hashes as part of how it works) and ties the result to the private key.
- A **valid** result shows that `M` hasn't changed and was signed by whoever holds the private key that matches *this* public key.
- Whether that public key really belongs to **Alice** is a separate question. Trust answers it: a certificate, a checked fingerprint or a key set up in advance.
- A signature does **not** make the message secret. "Signing = encrypting with the private key" only roughly fits raw RSA; PSS, ECDSA and EdDSA have their own sign and check steps.

### 8.1 What a valid signature does not prove

- **That it's new.** An old signed message can be played back. Protocols add nonces, timestamps or tie messages to a session: TLS signs the record of the handshake, and SSH's user login signs the session ID.
- **Who it was meant for.** A signed message can be forwarded and still checks out. With *sign-then-encrypt*, Bob can unlock Alice's message and re-lock it, still validly signed by Alice, for Carol ("surreptitious forwarding"). If the recipient matters, put their name inside the signed content.
- **That a person approved it.** It proves that the *key* signed. How the key is kept (passphrase, security key, HSM) and the certificate's rules are what link the key to a person.

## 9. Encryption vs signature vs MAC

| Operation | Sender uses | Receiver uses | Gives |
|---|---|---|---|
| Public-key encryption / KEM | Receiver's **public** key | Receiver's **private** key | Secrecy |
| Digital signature | Sender's **private** key | Sender's **public** key | No tampering, proof of who sent it, no denying it (with trust) |
| MAC | Shared secret key | The same shared key | No tampering and who sent it, but only between the key holders |
| Sign and encrypt | Sender private + receiver public | Receiver private + sender public | Both (watch out for section 8.1) |

**Rule of thumb: encrypt *for* the recipient (their public key); sign *as* yourself (your private key).**

## 10. Try it with OpenSSL

Use a throwaway folder, never the paths of real keys. `umask 077` makes new files private from the moment they're created.

```bash
umask 077
openssl genpkey -algorithm RSA -aes-256-cbc \
  -pkeyopt rsa_keygen_bits:3072 -out private.pem       # prompts for a passphrase
openssl pkey -in private.pem -pubout -out public.pem

printf 'Hello from Alice\n' > message.txt

# RSA PKCS#1 v1.5 signature (OpenSSL's default for RSA)
openssl dgst -sha256 -sign private.pem -out signature.bin message.txt
openssl dgst -sha256 -verify public.pem -signature signature.bin message.txt
#   -> Verified OK      (after changing message.txt: "Verification failure", exit status 1)

# Modern RSA-PSS signature
openssl dgst -sha256 -sign private.pem -sigopt rsa_padding_mode:pss \
  -sigopt rsa_pss_saltlen:-1 -out sig-pss.bin message.txt
openssl dgst -sha256 -verify public.pem -sigopt rsa_padding_mode:pss \
  -signature sig-pss.bin message.txt                    # -> Verified OK
```

Ed25519 does its own hashing, so `openssl dgst -sha256 -sign` **fails** with an Ed25519 key ("Explicit digest not allowed with EdDSA operations"). Use `pkeyutl -rawin`:

```bash
openssl genpkey -algorithm ED25519 -out ed.pem
openssl pkey -in ed.pem -pubout -out ed.pub.pem
openssl pkeyutl -sign   -inkey ed.pem -rawin -in message.txt -out ed.sig
openssl pkeyutl -verify -pubin -inkey ed.pub.pem -rawin -in message.txt -sigfile ed.sig
#   -> Signature Verified Successfully
```

To see the RSA size limit of section 6.1, run `openssl pkeyutl -encrypt -pubin -inkey public.pem -pkeyopt rsa_padding_mode:oaep -pkeyopt rsa_oaep_md:sha256` on a 318-byte file (works) and on a 319-byte file (fails).

## 11. Algorithm choices and the post-quantum transition

Status as of late 2026:

- Prefer **Ed25519** (or ECDSA P-256) and **RSA ≥ 3072** with PSS/OAEP; **AES-GCM** or **ChaCha20-Poly1305**; **SHA-256** or better. MD5 and SHA-1 certificates are not acceptable.
- **Session key exchange already uses the quantum-resistant hybrid by default** in OpenSSH 10 (`mlkem768x25519-sha256`) and in OpenSSL 3.5 TLS (`X25519MLKEM768`). Keep both up to date.
- **Signatures** (host keys, user keys, certificates) still use the classic methods. That's less urgent, because forging one would need a quantum computer *at the moment you connect*.
- **Stored encrypted data is the weak spot** ("harvest now, decrypt later"): S/MIME mail encrypted today with RSA or ECDH key delivery could be opened once a large quantum computer exists.
- NIST IR 8547 plans to phase out public-key algorithms that quantum computers can break (RSA, ECDSA, EdDSA, (EC)DH) after 2030 and forbid them after 2035; hybrid methods stay allowed.
- **The computers at each end are the limit.** A hacked client or server sees the readable data and can use any keys it has loaded. Cryptography only protects data on the move and in storage against the threats it was designed for.

## 12. Summary

```text
Symmetric key (AEAD)    = fast confidentiality + integrity for bulk data; never reuse a nonce
MAC                     = integrity/authentication between holders of one shared key; no non-repudiation
Hash                    = fixed-size fingerprint; integrity only when the digest itself is trusted
Private key             = secret proof of control of a cryptographic identity; never leaves its owner
Public key              = counterpart used to verify signatures or to encrypt/encapsulate
Key agreement / KEM     = two parties derive a fresh shared secret; ephemeral → forward secrecy
Hybrid encryption       = random symmetric key for the data, public key only protects that key
Digital signature       = proof that a specific key signed specific data (not freshness, not recipient)
```

Next: how a public key gets tied to a name, in [[pki-and-x509-certificates_en|VI-A-04 PKI and X.509 Certificates]].
