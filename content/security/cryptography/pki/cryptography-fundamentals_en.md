---
title: "VI.A.02 Cryptography Fundamentals: Encryption, Hashes, MACs and Signatures"
aliases:
  - Cryptography
permalink: infra/cryptography_and_certificates/cryptography_fundamentals_en
---

[[cryptography-fundamentals_zh|VI.A.02 中文版]] · [[security/cryptography/pki/index|VI.A.00 Public key infrastructure]] · [[identity-and-pki-overview_en|VI.A.01 Identity and PKI Overview]]

Every later note (certificates, TLS, SSH, FreeIPA, OIDC tokens) combines the same few building blocks. This note explains those blocks and what each one does, and does not, guarantee. How a public key gets bound to a name is the next step: [[pki-and-x509-certificates_en|VI.A.04 PKI and X.509 Certificates]]. The map of all notes is in [[identity-and-pki-overview_en|VI.A.01 the overview]].

Panels ① and ② of the poster below draw this note. The other panels belong to the TLS, S/MIME and SSH notes.

![VI.A.03 Asymmetric cryptography, certificates, S/MIME and SSH: A3 poster. Panel ① fundamentals, panel ② encryption and signatures](cryptography_ssh_workflow_a3.svg)

## 1. Different problems, different mechanisms

Cryptography provides several **separate** security properties. Most mistakes come from assuming that one of them implies another.

| Property | Question it answers | Typical mechanism |
|---|---|---|
| Confidentiality | Who can read it? | Encryption: symmetric AEAD for the data; public key or KEM to deliver the key |
| Integrity | Was it changed? | MAC, AEAD tag, digital signature |
| Authentication | Who produced it, or who am I talking to? | MAC (shared key), digital signature, challenge-response, certificate |
| Non-repudiation | Can the producer later deny it to a third party? | Digital signature, plus a trusted binding of key to person, plus key custody. **Not** a MAC: both sides hold the MAC key |
| Authorization | What may this authenticated identity do? | Access policy, file permissions, `authorized_keys`, sudo rules |
| Trust | Why should I accept this public key as theirs? | CA trust anchor, verified fingerprint, preconfigured key, SSH CA |

Two more properties appear in protocols:

- **Freshness:** is this a replay of an old message? Nonces, timestamps and session binding provide it.
- **Forward secrecy:** does stealing a long-term key expose past sessions? Ephemeral key agreement (section 5) prevents that.

## 2. Symmetric encryption and AEAD

Both sides use the same secret key `K`. Anyone who has `K` can encrypt and decrypt.

```text
Alice                                           Bob
plaintext ──► AEAD-Encrypt(K, nonce, aad) ──► ciphertext + tag ──► AEAD-Decrypt(K, nonce, aad) ──► plaintext
                                                                     (rejects if the tag is wrong)
```

**AES-GCM** and **ChaCha20-Poly1305** are *authenticated encryption with associated data* (AEAD): one operation gives confidentiality and integrity together. Decryption fails if a single bit of the ciphertext, the tag or the associated data changed.

- Symmetric cryptography is fast and suits bulk data. Its hard problem is **getting `K` to both sides securely**. Asymmetric cryptography solves that (sections 5 and 6).
- **Never reuse a nonce with the same key.** A repeated nonce leaks the XOR of the two plaintexts and, for GCM, allows tag forgery. TLS and SSH derive nonces from counters for this reason.
- 128-bit keys are fine today. 256-bit keys keep a comfortable margin against quantum search (Grover's algorithm).

## 3. Message authentication codes (MAC)

A MAC is a **keyed** checksum: `tag = MAC(K, message)`. Examples are HMAC-SHA-256 and the Poly1305 or GHASH tag inside AEAD. Only holders of `K` can produce or check the tag, so a MAC gives integrity and authentication **between the key holders**.

A MAC gives **no non-repudiation**: the receiver could have computed the same tag, so a third party cannot tell which of the two made it. Signatures (section 8) solve that.

## 4. Asymmetric (public-key) cryptography

A key pair holds two mathematically related keys:

- **Private key:** secret, stays under the owner's control (ideally inside a token, TPM or HSM).
- **Public key:** freely distributable. Others use it to **verify** signatures or to **encrypt / encapsulate**, depending on the algorithm.

Deriving the public key from the private key is easy. The reverse must be computationally infeasible.

| Algorithm | What it does | Notes |
|---|---|---|
| RSA | Key transport (**RSA-OAEP**) and signatures (**RSA-PSS**, or legacy PKCS#1 v1.5) | ≥ 3072 bits for long-lived keys. Never "textbook" RSA. Avoid PKCS#1 v1.5 *encryption* (Bleichenbacher padding-oracle attacks) |
| Ed25519 | Signatures only (EdDSA) | Default choice for SSH keys. Deterministic, so no per-signature randomness can go wrong |
| ECDSA (P-256/P-384) | Signatures only | Needs high-quality randomness for every signature |
| X25519, ECDH (P-256) | Key agreement only | Ephemeral use gives forward secrecy |
| ML-KEM (FIPS 203) | Key encapsulation, post-quantum | Combined with X25519 in OpenSSH 10 and TLS |
| ML-DSA (FIPS 204), SLH-DSA (FIPS 205) | Post-quantum signatures | Available in OpenSSL 3.5; not yet common in SSH or S/MIME |
| AES | **Symmetric** encryption | Not a public/private-key algorithm |

**Not every asymmetric key can do everything.** Ed25519 and ECDSA cannot encrypt; X25519 and ML-KEM cannot sign. And "signing = encrypting with the private key" is not how modern signatures work (section 8).

## 5. Key agreement and key encapsulation

This is the mechanism behind every "ephemeral session key" in TLS and SSH.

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

- **Forward secrecy:** when the ephemeral values are thrown away after the session, a later theft of long-term keys does not reveal past session keys.
- **Key agreement alone authenticates nobody.** An active attacker can run one exchange with Alice and another with Bob (man in the middle). Protocols stop this by having the server **sign the exchange transcript** with a long-term key the client already trusts: the TLS certificate key ([[tls-handshake-and-verification_en|VI.B.01 TLS]]) or the SSH host key ([[ssh-host-and-user-keys_en|VI.D.01 SSH]]).
- **Hybrid post-quantum** exchanges run X25519 and ML-KEM together and combine both secrets. The session stays secure if *either* algorithm holds.

## 6. Encrypting with a public key

Alice wants to send Bob a confidential message.

```text
Bob's public key  ─── authentic copy (certificate, verified fingerprint) ───►  Alice

Alice                                                   Bob
message ──► Encrypt with Bob's PUBLIC key ──────────►  Decrypt with Bob's PRIVATE key ──► message
```

- Alice needs an **authentic** copy of Bob's public key; that is what certificates are for. Bob's private key goes nowhere.
- This gives **confidentiality only**. It does not prove that Alice sent it: anyone with Bob's public key can encrypt to Bob.

### 6.1 Why the message itself is never encrypted with the public key

RSA can only encrypt a payload smaller than its modulus minus padding. For RSA-3072 with OAEP-SHA-256 the limit is `384 − 2·32 − 2 = 318` bytes: 318 bytes encrypt, 319 bytes fail with *data too large for key size*. Public-key operations are also orders of magnitude slower than AES. So the public key only protects a random symmetric key. That is **hybrid encryption**.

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

S/MIME and OpenPGP messages have exactly this structure. Encrypting to several recipients, yourself included, adds one more "protected K" entry each ([[smime-email-encryption_en|VI.A.06 S/MIME]]). The everyday OpenPGP commands are in [[gpg-encryption-and-signing_en|VI.C.01 GPG Encryption and Signing]].

### 6.3 Interactive protocols use ephemeral key agreement instead

TLS 1.3 removed RSA key transport entirely: every full handshake uses (EC)DHE or a hybrid KEM (session resumption with a pre-shared key alone, `psk_ke`, is the one exception). All OpenSSH key-exchange methods are DH, ECDH or KEM based. In these protocols long-term keys **only sign**; they never encrypt the session key. That is why TLS and SSH have forward secrecy and stored-message encryption such as S/MIME does not.

## 7. Cryptographic hash functions

A hash maps input of any size to a fixed-size digest, for example `message → SHA-256 → 256-bit digest`. A secure hash provides:

- **Preimage resistance:** given a digest, you cannot find an input that produces it.
- **Second-preimage resistance:** given an input, you cannot find another input with the same digest.
- **Collision resistance:** you cannot find any two inputs with the same digest. Signatures depend on this.

MD5 and SHA-1 are **broken for collisions** (practical SHA-1 collisions since 2017) and must not be used for signatures or certificates. Use SHA-256/384/512 or SHA-3.

A hash is not encryption and cannot be decrypted. On its own it **authenticates nothing**: an attacker who changes the message simply recomputes the hash. A digest protects integrity only when the digest itself arrives over a trusted channel, for example a fingerprint read from a server console or a digest that is then signed. The hash of a guessable value (a password, a phone number) is not secret either, because it can be brute-forced. Passwords need a dedicated slow function such as Argon2id, scrypt or bcrypt.

## 8. Digital signatures

```text
Alice (signer)                                   Bob (verifier)
message M                                        receives M + signature S
   │                                                   │
Sign(Alice PRIVATE key, M) ──► S ──────────────►  Verify(Alice PUBLIC key, M, S) ──► valid / invalid
```

- The scheme hashes `M` internally (RSA-PSS and ECDSA hash first; Ed25519 hashes as part of its construction) and binds the result to the private key.
- A **valid** result shows that `M` is unchanged and was signed by the holder of the private key that matches *this* public key.
- Whether that public key really belongs to **Alice** is a separate question. Trust answers it: a certificate, a verified fingerprint or a preconfigured key.
- A signature does **not** make the message confidential. "Signing = encrypting with the private key" roughly fits raw RSA only; PSS, ECDSA and EdDSA have their own sign and verify algorithms.

### 8.1 What a valid signature does not prove

- **Freshness.** An old signed message can be replayed. Protocols add nonces, timestamps or session binding: TLS signs the handshake transcript, and SSH user authentication signs the session identifier.
- **The intended recipient.** A signed message can be forwarded and still verifies. With *sign-then-encrypt*, Bob can decrypt Alice's message and re-encrypt it, still validly signed by Alice, to Carol ("surreptitious forwarding"). If the recipient matters, put it inside the signed content.
- **That a person approved it.** It proves that the *key* signed. Key custody (passphrase, token, HSM) and certificate policy connect the key to a person.

## 9. Encryption vs signature vs MAC

| Operation | Sender uses | Receiver uses | Gives |
|---|---|---|---|
| Public-key encryption / KEM | Receiver's **public** key | Receiver's **private** key | Confidentiality |
| Digital signature | Sender's **private** key | Sender's **public** key | Integrity, origin authentication, non-repudiation (with trust) |
| MAC | Shared secret key | The same shared key | Integrity and authentication between the key holders only |
| Sign and encrypt | Sender private + receiver public | Receiver private + sender public | Both (mind section 8.1) |

**Rule of thumb: encrypt *for* the recipient (their public key); sign *as* yourself (your private key).**

## 10. Try it with OpenSSL

Use a disposable directory, never production key paths. `umask 077` makes new files private from the moment they are created.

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

Ed25519 hashes internally, so `openssl dgst -sha256 -sign` **fails** with an Ed25519 key ("Explicit digest not allowed with EdDSA operations"). Use `pkeyutl -rawin`:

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

- Prefer **Ed25519** (or ECDSA P-256) and **RSA ≥ 3072** with PSS/OAEP; **AES-GCM** or **ChaCha20-Poly1305**; **SHA-256** or better. MD5 and SHA-1 certificates are unacceptable.
- **Session key exchange is already hybrid post-quantum by default** in OpenSSH 10 (`mlkem768x25519-sha256`) and in OpenSSL 3.5 TLS (`X25519MLKEM768`). Keep both up to date.
- **Signatures** (host keys, user keys, certificates) are still classical. That is less urgent, because forging one needs a quantum computer *at connection time*.
- **Stored ciphertext is the exposed case** ("harvest now, decrypt later"): S/MIME mail encrypted today with RSA or ECDH key transport could be decrypted once a large quantum computer exists.
- NIST IR 8547 plans to deprecate quantum-vulnerable public-key algorithms (RSA, ECDSA, EdDSA, (EC)DH) after 2030 and disallow them after 2035; hybrid schemes stay allowed.
- **Endpoints are the limit.** A compromised client or server sees plaintext and can use loaded keys. Cryptography protects data in transit and at rest only within its threat model.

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

Next: how a public key is bound to a name, in [[pki-and-x509-certificates_en|VI.A.04 PKI and X.509 Certificates]].
