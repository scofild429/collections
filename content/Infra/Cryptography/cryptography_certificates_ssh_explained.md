# Asymmetric Cryptography, Digital Signatures, Certificates and SSH

**Corrected, completed and verified reference.** This supersedes `cryptography_certificates_ssh_reference.md`, which combined our discussions of **6 October 2026** (university email certificates and S/MIME) and **16 October 2026** (SSH host keys and Ansible SSH mesh authentication).

The central question is how parties can establish **identity, trust and secure communication without ever sharing their private keys**.

> **Companion diagram:** [`cryptography_ssh_workflow_A3.svg`](cryptography_ssh_workflow_A3.svg) is an A3 landscape (420 × 297 mm) poster of every workflow in this document. Panel numbers ① to ⑨ in the diagram match the section references given below.

![Complete workflow, A3 poster](cryptography_ssh_workflow_A3.svg)

---

## 0. Review of the original document

### 0.1 How the review was done

Every statement in the original was checked against the relevant standards (RFC 4251–4254 for SSH, RFC 5280 for X.509 path validation, RFC 5652/8551 for CMS/S/MIME, RFC 8446 for TLS 1.3). Every command was executed on 26 November 2026 in a disposable directory with:

| Tool | Version used |
|---|---|
| OpenSSL | 3.5.5 (27 Jan 2026) |
| OpenSSH client and server | 10.2p1 (a throwaway `sshd` on 127.0.0.1:22022) |
| ansible-core / ansible.posix | 2.21.5 (playbook run against three simulated nodes) |

Results that matter for the corrections are quoted in [Appendix A](#appendix-a-verification-log).

### 0.2 Verdict

The original is **sound at the conceptual level**: its core mental model (encrypt for the recipient, sign as yourself; `known_hosts` vs `authorized_keys`; private keys never travel) is correct. The review found:

- **5 statements that are wrong or misleading** (marked ✗ below). One of them is a command that does not do what the text claims.
- **12 statements that are correct but incomplete** in ways that cause real failures (marked ◐).
- **13 topics that are missing**, which the workflow needs (marked ＋). The largest are key agreement, post-quantum key exchange, TLS, revocation, the bootstrap of trust before Ansible can run, and an actual implementation of phases A–D.

## 1. Fundamental concepts  ·  diagram ①

Cryptography provides several **different** security properties. Most mistakes come from assuming one of them implies another.

| Property | Question it answers | Typical mechanism |
|---|---|---|
| Confidentiality | Who can read it? | Encryption (symmetric AEAD; public-key or KEM for key transport) |
| Integrity | Was it changed? | MAC, AEAD tag, digital signature |
| Authentication | Who produced it, or who am I talking to? | MAC (shared key), digital signature, challenge-response, certificate |
| Non-repudiation | Can the producer later deny it to a third party? | Digital signature plus trusted binding of key to person, plus key custody. **Not** a MAC: both sides hold the MAC key |
| Authorization | What may this authenticated identity do? | Access policy, file permissions, `authorized_keys`, sudoers |
| Trust | Why should I accept this public key as theirs? | CA trust anchor, verified fingerprint, preconfigured key, SSH CA |

Two further properties appear later: **freshness** (is this a replay?), which comes from nonces, timestamps and session binding, and **forward secrecy** (does stealing a long-term key expose past sessions?), which comes from ephemeral key agreement.

### 1.1 Symmetric encryption and AEAD

Both sides use the same secret key `K`. Anyone who has `K` can encrypt and decrypt.

```text
Alice                                           Bob
plaintext ──► AEAD-Encrypt(K, nonce, aad) ──► ciphertext + tag ──► AEAD-Decrypt(K, nonce, aad) ──► plaintext
                                                                     (rejects if tag is wrong)
```

Examples: **AES-GCM** and **ChaCha20-Poly1305**, both *authenticated encryption with associated data* (AEAD). AEAD provides confidentiality and integrity together. Decryption fails if one bit of ciphertext, tag or associated data changed.

- Symmetric cryptography is fast and suits bulk data. Its hard problem is **getting `K` to both sides securely**, which is what asymmetric cryptography solves.
- **Never reuse a nonce with the same key** in GCM or ChaCha20-Poly1305. A repeated nonce leaks the XOR of the plaintexts and, for GCM, allows tag forgery. Protocols such as TLS and SSH derive nonces from counters for this reason.
- 128-bit keys are fine today. 256-bit keys keep a comfortable margin against quantum search (Grover's algorithm).

### 1.2 Message authentication codes (MAC)

A MAC (for example HMAC-SHA-256, or the Poly1305/GHASH tag inside AEAD) is a **keyed** checksum: `tag = MAC(K, message)`. Only holders of `K` can produce or check it, so it gives integrity and authentication between the key holders. It gives **no non-repudiation**: the receiver could have produced the same tag, so a third party cannot tell who made it. Signatures solve that.

### 1.3 Asymmetric cryptography

A key pair contains two mathematically related keys:

- **Private key:** secret, stays under the owner's control (ideally inside a token, TPM or HSM).
- **Public key:** freely distributable. Others use it to **verify** or to **encrypt / encapsulate**, depending on the algorithm.

Recovering the private key from the public key must be computationally infeasible.

| Algorithm | What it does | Notes |
|---|---|---|
| RSA | Encryption / key transport (**RSA-OAEP**) and signatures (**RSA-PSS**, or legacy PKCS#1 v1.5) | Use ≥ 3072 bits for long-lived keys. Never use "textbook" RSA. Avoid PKCS#1 v1.5 *encryption* (Bleichenbacher padding-oracle attacks) |
| Ed25519 | Signatures only (EdDSA) | Default choice for SSH keys. Deterministic, so no per-signature randomness can go wrong |
| ECDSA (P-256/P-384) | Signatures only | Needs high-quality per-signature randomness |
| X25519, ECDH (P-256) | Key agreement only | Ephemeral use gives forward secrecy |
| ML-KEM (FIPS 203) | Key encapsulation (post-quantum) | Used in hybrid form with X25519 by OpenSSH 10 and TLS (§7.2, §5) |
| ML-DSA (FIPS 204), SLH-DSA (FIPS 205) | Post-quantum signatures | Available in OpenSSL 3.5; not yet common in SSH or S/MIME |
| AES | **Symmetric** encryption | Not a public/private-key algorithm |

**Not every asymmetric key can do everything.** Ed25519 and ECDSA cannot encrypt, and X25519 and ML-KEM cannot sign. "Encrypt with the private key" is not how signatures work (§3.2).

### 1.4 Key agreement and key encapsulation (new)

This is the mechanism behind every "ephemeral session key" in SSH and TLS.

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

- When the ephemeral values are discarded after the session, a later theft of long-term keys does not reveal past session keys. That is **forward secrecy**.
- **Key agreement by itself does not authenticate anyone.** An active attacker can run one exchange with Alice and another with Bob, a man-in-the-middle attack. Protocols prevent this by having the server **sign the exchange transcript** with a long-term key the client already trusts: the SSH host key (§7.2) or the TLS certificate key (§5).
- **Hybrid** post-quantum exchanges run X25519 and ML-KEM together and combine both secrets. The session stays secure if *either* algorithm holds.

---

## 2. Encryption with public and private keys  ·  diagram ②

Alice wants to send a confidential message to Bob.

```text
Bob's public key  ─── authentic copy (certificate, verified fingerprint) ───►  Alice

Alice                                                   Bob
message ──► Encrypt with Bob's PUBLIC key ──────────►  Decrypt with Bob's PRIVATE key ──► message
```

- Alice needs an **authentic** copy of Bob's public key (§4). Bob's private key goes nowhere.
- Under the scheme's assumptions this gives **confidentiality only**. It does **not** prove Alice sent it, because anyone with Bob's public key can encrypt to Bob.

### 2.1 Why public-key encryption is never used on the message directly

RSA can only encrypt a payload smaller than its modulus minus padding overhead. For RSA-3072 with OAEP-SHA-256 the maximum is `384 − 2·32 − 2 = 318` bytes. In testing, 318 bytes encrypted and 319 bytes failed with *data too large for key size*. Public-key operations are also orders of magnitude slower than AES. So in practice the public key protects only a random symmetric key. That is hybrid encryption.

### 2.2 Hybrid encryption

```text
Sender:
  1. Generate a random content-encryption key K (e.g. 256-bit AES key).
  2. Encrypt the message with K using AEAD (AES-GCM) or, in legacy S/MIME, AES-CBC.
  3. Protect K for each recipient:
       - key transport:  RSA-OAEP(recipient public key, K)        (S/MIME with RSA certs)
       - key agreement:  ECDH(sender ephemeral, recipient key) → KEK → wrap K   (S/MIME with EC certs)
       - KEM:            Encaps(recipient public key) → secret → wrap K       (post-quantum)
  4. Send: [protected K for each recipient] + [encrypted message].

Recipient:
  1. Recover K using their private key.
  2. Decrypt and authenticate the message with K.
```

This is exactly the structure of S/MIME and OpenPGP messages. Encrypting to several recipients, including yourself, just adds one more "protected K" entry (verified in §6.4).

**Interactive protocols use ephemeral key agreement instead.** TLS 1.3 removed RSA key transport entirely: every full handshake uses (EC)DHE or a hybrid KEM. Session resumption with a pre-shared key alone (`psk_ke`) is the one mode without fresh key agreement. OpenSSH's key-exchange methods are all DH-, ECDH- or KEM-based. Long-term keys in these protocols only **sign**; they never encrypt the session key. That is why SSH and TLS have forward secrecy and S/MIME does not.

---

## 3. Hashing and digital signatures  ·  diagram ②

### 3.1 Cryptographic hash

A hash function maps input of any size to a fixed-size digest, for example `message → SHA-256 → 256-bit digest`. A secure hash must provide:

- **Preimage resistance:** given a digest, you cannot find an input that produces it.
- **Second-preimage resistance:** given an input, you cannot find another input with the same digest.
- **Collision resistance:** you cannot find any two inputs with the same digest. Signatures depend on this.

MD5 and SHA-1 are **broken for collisions** (practical SHA-1 collisions since 2017) and must not be used for signatures or certificates. Use SHA-256/384/512 or SHA-3.

Hashing is not encryption and cannot be decrypted. A hash alone does **not** authenticate anything, because an attacker who changes the message can recompute the hash. A hash protects integrity only when the digest itself comes from a trusted channel, for example a fingerprint read over the phone or a digest that is then signed. The hash of a guessable value (a password, a phone number) is not secret either: it can be brute-forced. Passwords need a dedicated slow function such as Argon2id, scrypt or bcrypt.

### 3.2 Creating and verifying a digital signature

```text
Alice (signer)                                   Bob (verifier)
message M                                        receives M + signature S
   │                                                   │
Sign(Alice PRIVATE key, M) ──► S ──────────────►  Verify(Alice PUBLIC key, M, S) ──► valid / invalid
```

- The signature scheme hashes `M` internally (RSA-PSS and ECDSA hash first; Ed25519 hashes as part of its own construction) and binds the result to the private key.
- A **valid** result shows that `M` is unchanged and was signed by the holder of the private key matching *this* public key.
- Whether that public key really belongs to **Alice** is a separate question, answered by trust: a certificate (§4), a verified fingerprint, or a preconfigured key.

A signature does **not** make the message confidential. "Signing = encrypting with the private key" is a misleading textbook simplification. It roughly fits raw RSA only, and modern schemes (PSS, ECDSA, EdDSA) have their own sign and verify algorithms.

### 3.3 What a valid signature does not prove

- **Freshness.** An old signed message can be replayed. Protocols add nonces, timestamps or session binding: SSH user authentication signs the session identifier (§7.2), and TLS signs the handshake transcript (§5).
- **Intended recipient.** A signed message can be forwarded and will still verify. In *sign-then-encrypt*, Bob can decrypt Alice's message and re-encrypt it, still validly signed by Alice, to Carol ("surreptitious forwarding"). If the recipient matters, put it inside the signed content.
- **That a person approved it.** It proves the *key* signed. Key custody (passphrase, token, HSM) and certificate policy connect the key to a person.

### 3.4 Encryption vs signatures vs MAC

| Operation | Sender uses | Receiver uses | Gives |
|---|---|---|---|
| Public-key encryption / KEM | Receiver's **public** key | Receiver's **private** key | Confidentiality |
| Digital signature | Sender's **private** key | Sender's **public** key | Integrity, origin authentication, non-repudiation (with trust) |
| MAC | Shared secret key | Same shared secret key | Integrity and authentication between key holders only |
| Sign and encrypt | Sender private + receiver public | Receiver private + sender public | Both (see §3.3 caveats) |

**Remember: encrypt *for* the recipient; sign *as* yourself.**

### 3.5 Local OpenSSL demonstration (verified)

Run these in a disposable directory, never with production key paths. `umask 077` makes new files private from the moment they are created.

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

Ed25519 hashes internally, so `openssl dgst -sha256 -sign` **fails** with an Ed25519 key ("Explicit digest not allowed with EdDSA operations"). Use `pkeyutl -rawin` instead:

```bash
openssl genpkey -algorithm ED25519 -out ed.pem
openssl pkey -in ed.pem -pubout -out ed.pub.pem
openssl pkeyutl -sign   -inkey ed.pem -rawin -in message.txt -out ed.sig
openssl pkeyutl -verify -pubin -inkey ed.pub.pem -rawin -in message.txt -sigfile ed.sig
#   -> Signature Verified Successfully
```

To see the RSA size limit from §2.1, run `openssl pkeyutl -encrypt -pubin -inkey public.pem -pkeyopt rsa_padding_mode:oaep -pkeyopt rsa_oaep_md:sha256` on a 318-byte file (works) and on a 319-byte file (fails).

---

## 4. Public keys, certificates and trust  ·  diagram ③

### 4.1 Why a public key alone is insufficient

Public keys can be shared freely, but an attacker can **substitute** their own key for Bob's. If Alice accepts it unchecked, she encrypts to the attacker, or accepts the attacker's signatures as Bob's. Something must bind a key to an identity:

| Trust model | Used by | Binding comes from |
|---|---|---|
| PKI with certificate authorities | TLS, S/MIME, code signing | A CA you already trust signs (identity, key) |
| Trust on first use (TOFU) plus pinning | Default SSH host keys | First key seen is remembered; any change raises an alarm |
| Out-of-band verified key | SSH `authorized_keys`, fingerprints read from a console | An administrator checked it through a separate channel |
| SSH CA | Large SSH fleets | SSH CA signs (principals, key, validity) |
| Web of trust | OpenPGP | Other users' signatures |

### 4.2 What an X.509 certificate is

A certificate is a data structure (the `TBSCertificate`) that is **signed by the issuer** and associates a **public key** with an **identity** and constraints. It never contains a private key.

| Field / extension | Meaning |
|---|---|
| Subject / Issuer | Distinguished names of the holder and of the CA that signed |
| Subject Public Key Info | The holder's **public** key and algorithm |
| Serial number | Unique per issuer; used in revocation lists |
| Validity (notBefore / notAfter) | Time window in which the certificate may be accepted |
| Subject Alternative Name (SAN) | The identities that are actually checked: `rfc822Name` (e-mail) for S/MIME, `dNSName` / IP for TLS. The CN is no longer used for host-name matching |
| Basic Constraints | `CA:TRUE` (may issue, optional `pathlen`) or `CA:FALSE` (end entity) |
| Key Usage | e.g. `digitalSignature`, `keyEncipherment`, `keyAgreement`, `keyCertSign` |
| Extended Key Usage | e.g. `emailProtection` (S/MIME), `serverAuth`, `clientAuth` |
| Subject / Authority Key Identifier | Help chain building |
| CRL Distribution Points, Authority Information Access | Where to get revocation information and the issuer certificate |
| Certificate Policies | Which CA policy (validation level) the certificate was issued under |
| Signature algorithm + signature | The issuer's signature over all of the above |

A CA signs certificate data with **its own private key**, and verifiers use the **issuer's public key** (from the next certificate up the chain) to check it.

### 4.3 Certificate chain and path validation

```text
Root CA certificate (self-signed; trusted ONLY because it is installed as a trust anchor)
   │  Root private key signs ▼
Intermediate CA certificate (CA:TRUE, pathlen:0, keyCertSign)
   │  Intermediate private key signs ▼
Leaf / end-entity certificate (CA:FALSE, EKU emailProtection or serverAuth)
   └─ identity (SAN) + holder's public key
```

A verifier **builds** a path from the leaf to a configured trust anchor (servers send the leaf and intermediates; roots come from the local store) and **validates** it according to RFC 5280:

1. Each signature verifies with the issuer's public key.
2. Every certificate is inside its validity period at the time of checking.
3. Every issuer has `CA:TRUE`, `keyCertSign`, and its `pathlen` / name constraints are respected.
4. The leaf's Key Usage and EKU permit the purpose (S/MIME signing ≠ TLS server).
5. No certificate is revoked (CRL / OCSP), as far as the verifier's policy requires.
6. **Application level:** the identity matches. For TLS, the host name you typed must be in a SAN `dNSName`. For S/MIME, the `From:` address must be in a SAN `rfc822Name`.

The root is trusted because it was **installed or configured as trusted** (OS, browser, Mozilla NSS store, enterprise policy), not because it is self-signed. Anyone can self-sign. Each CA keeps its own private key and never discloses it to the certificate holders.

### 4.4 Certificate request (CSR) and who generates the key

Normal issuance:

1. The applicant generates the key pair **locally**.
2. The applicant creates a **CSR** (PKCS#10) containing the public key and requested identity, signed with the applicant's private key. That signature is only **proof of possession** of the private key. It proves nothing about identity.
3. The CA validates the identity according to **its** policy (for e-mail: control of the mailbox; for organisation certificates: more). The CA may ignore or override requested fields.
4. The CA issues the certificate and supplies the intermediate(s).
5. The applicant pairs the issued certificate with the private key that never left their machine.

```bash
umask 077
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -out alice.key
openssl req -new -key alice.key -subj "/CN=Alice Example" \
  -addext "subjectAltName=email:alice@uni.example" -out alice.csr
openssl req -in alice.csr -noout -text -verify     # "Certificate request self-signature verify OK"
```

**Correction relative to the university case (§6.5):** the university *supplied* a private key, which means the key was **generated by the provider** (server-side key generation), not by you. That is a legitimate model but changes the properties:

- **Encryption keys:** provider-side generation often goes with **key escrow**, which lets an institution recover encrypted mail if you lose your key. That can be a deliberate feature.
- **Signing keys:** someone other than you had the private key at some point, which **weakens non-repudiation**. Where you can, prefer a CSR-based (locally generated) signing certificate.
- **Practical:** the download that contained the key (and any copy of it) is as sensitive as the key itself. Delete stray copies after import.

### 4.5 Revocation and lifetimes (new)

- **Revocation** is the CA declaring a certificate invalid before it expires (key compromise, staff leaving). Clients learn about it from **CRLs** (signed lists of revoked serial numbers) or **OCSP** (an online query). Checking is often soft-fail, so revocation is weaker than it looks. The public Web PKI is moving toward CRLs: the CA/Browser Forum made CRLs mandatory and OCSP optional for publicly trusted TLS certificates.
- **Short lifetimes** are the main way to limit damage. Under CA/Browser Forum ballot SC-081, **publicly trusted TLS certificates have been limited to 200 days since 15 March 2026**, falling to 100 days on 15 March 2027 and 47 days on 15 March 2029. Automate renewal (ACME). These limits do not apply to private PKI or to S/MIME, which have their own rules (the CA/B Forum S/MIME Baseline Requirements, in force since 1 September 2023).
- **SSH** has no CRL. Revoked keys and certificates are listed in a **Key Revocation List (KRL)** referenced by `RevokedKeys` in `sshd_config`, or removed from `authorized_keys` / `known_hosts` (§9).

### 4.6 Certificate and key files

| File | Typical contents | Handling |
|---|---|---|
| Certificate (`.crt`, `.cer`, `.pem`, `.der`) | Identity, public key, issuer signature | Distributable |
| Private key (`.key`, `.pem`) | Private key, ideally encrypted (`BEGIN ENCRYPTED PRIVATE KEY`) | **Secret**: `0600`, never in Git or e-mail |
| Chain / CA bundle (`chain.pem`, `ca-bundle.crt`) | Intermediate CA certificates, sometimes the root | Distributable |
| Full chain (`fullchain.pem`) | Leaf followed by intermediates | Distributable |
| PKCS#12 (`.p12`, `.pfx`) | Private key + leaf + chain, password-protected | **Secret** if it contains a key (it usually does) |
| PKCS#7 (`.p7b`, `.p7c`) | Certificates only (no keys) | Distributable |
| CSR (`.csr`) | Public key + requested identity, self-signed | Distributable |
| OpenSSH public key (`.pub`) | One line: `ssh-ed25519 AAAA… comment` | Distributable |
| OpenSSH private key | `BEGIN OPENSSH PRIVATE KEY` | **Secret**: `0600` |

PEM is Base64-encoded DER between `-----BEGIN <LABEL>-----` and `-----END <LABEL>-----` lines (RFC 7468). DER is the binary form. The **label tells you what is inside, and the file extension does not**:

| PEM label | Contents |
|---|---|
| `CERTIFICATE` | X.509 certificate |
| `CERTIFICATE REQUEST` | CSR |
| `PRIVATE KEY` / `ENCRYPTED PRIVATE KEY` | PKCS#8 private key (unencrypted / encrypted) |
| `RSA PRIVATE KEY` / `EC PRIVATE KEY` | Legacy key formats (may carry `Proc-Type: 4,ENCRYPTED`) |
| `PUBLIC KEY` | Public key only |

```bash
grep -- '-----BEGIN' somefile.pem       # list what a PEM file really contains
```

### 4.7 OpenSSL certificate inspection (corrected)

```bash
# Human-readable dump
openssl x509 -in certificate.pem -noout -text

# Subject, issuer, SAN, validity, SHA-256 fingerprint
openssl x509 -in certificate.pem -noout -subject -issuer -ext subjectAltName \
  -dates -fingerprint -sha256

# CORRECTED: validate against ONLY the roots you name.
# Without -no-CApath -no-CAstore, OpenSSL also trusts the system store (finding F1).
openssl verify -no-CApath -no-CAstore -CAfile trusted-root.pem \
  -untrusted chain.pem certificate.pem

# Also check purpose and identity (S/MIME example)
openssl verify -no-CApath -no-CAstore -CAfile trusted-root.pem -untrusted chain.pem \
  -purpose smimesign -verify_email alice@uni.example certificate.pem
#   wrong address  -> "error 63 ... email address mismatch"
#   TLS purpose    -> "error 26 ... unsuitable certificate purpose"

# Does this private key belong to this certificate? (hashes must be identical)
openssl x509 -in certificate.pem -noout -pubkey | openssl sha256
openssl pkey -in private-key.pem -pubout       | openssl sha256

# Inspect a PKCS#12 container without exporting its private key
openssl pkcs12 -in university-email.p12 -info -noout
#   If it fails with "unsupported ... RC2-40-CBC", the file uses legacy encryption:
openssl pkcs12 -in university-email.p12 -info -noout -legacy

# List the certificates inside a .p12 (no keys)
openssl pkcs12 -in university-email.p12 -nokeys | grep -E '^(subject|issuer)'
```

`openssl verify` performs RFC 5280 path validation. Purpose and identity are checked only when you ask for them (`-purpose`, `-verify_email`, `-verify_hostname`). Real applications (browsers, mail clients) do this themselves.

---

## 5. TLS 1.3 handshake: X.509 in an interactive protocol (new)  ·  diagram ④

TLS is the other main user of X.509 and maps closely onto SSH (§7.2). Compare the two side by side in the diagram.

```text
Client                                                            Server (cert + private key)
ClientHello: versions, cipher suites, key_share (e.g. X25519MLKEM768) ──►
                                        ◄── ServerHello: chosen suite, server key_share
         both derive handshake keys from the (hybrid) shared secret; everything below is encrypted
                                        ◄── {EncryptedExtensions}
                                        ◄── {Certificate}: leaf + intermediates
                                        ◄── {CertificateVerify}: signature over the transcript hash
                                        ◄── {Finished}: MAC over the transcript
Client: validate chain to a trust anchor (§4.3), check host name in SAN,
        verify CertificateVerify with the leaf public key, check Finished
{Finished} ──►
<═══════════════ application data under AEAD session keys ═══════════════>
```

- The certificate private key **only signs** (CertificateVerify), which authenticates the ephemeral exchange and prevents a man in the middle. Session keys come from the ephemeral exchange, which gives forward secrecy.
- A client certificate (mutual TLS) is requested by the server with `CertificateRequest` and proven the same way.
- Verified locally: an OpenSSL 3.5 client and server negotiated `TLSv1.3`, `TLS_AES_256_GCM_SHA384` and the hybrid post-quantum group **`X25519MLKEM768`** by default.

---

## 6. S/MIME: digital signatures and email encryption  ·  diagram ⑤

S/MIME (RFC 8551) wraps MIME e-mail in **CMS** structures (RFC 5652): `SignedData` for signatures, and `EnvelopedData` or `AuthEnvelopedData` for encryption. It is **end-to-end between mail clients**. Servers only store and forward opaque blobs.

### 6.1 Signing an email

```text
Alice: message ──► Sign with Alice PRIVATE key ──► multipart/signed (text + smime.p7s with Alice's cert chain) ──► Bob
Bob:   verify signature with the public key in Alice's cert
       → validate the chain to a trusted CA (§4.3), purpose = emailProtection
       → check the certificate's e-mail address == From: address
```

- Alice needs her certificate **and** its private key. Bob needs **no** key of his own to verify.
- The usual format is **detached** (`multipart/signed`, `smime.p7s`), so clients without S/MIME still show the text. The opaque form (`application/pkcs7-mime; smime-type=signed-data`) hides the text from them.
- A signed mail is **not encrypted**. Because the signature carries Alice's certificate, it is also the usual way Bob **obtains Alice's certificate**.

### 6.2 Encrypting an email

```text
Alice obtains Bob's encryption certificate (from his signed mail, a directory or LDAP)
   → validate it (§4.3)
Alice: random K → encrypt message with K (AES-GCM or AES-CBC)
       → protect K with Bob's public key, AND with Alice's own public key (sent-folder copy)
Bob:   recover K with Bob PRIVATE key → decrypt
```

- Alice needs Bob's **valid, trusted certificate with an encryption-capable key**: `keyEncipherment` for RSA, `keyAgreement` for EC. Some CAs issue separate signing and encryption certificates.
- Thunderbird adds a "protected K" for **Alice's own certificate** so she can read her Sent folder.
- **Keep every old decryption key.** Stored mail stays encrypted under the key that was current when it arrived. If you delete the old private key after renewing your certificate, that mail is gone for good.
- **No forward secrecy.** Anyone who later obtains Bob's private key can decrypt every stored message ever encrypted to it. The same applies to an attacker recording mail today for future quantum decryption ("harvest now, decrypt later"), because RSA and ECDH key transport are both quantum-vulnerable.

### 6.3 Sign and encrypt together, and what stays visible

- Clients normally **sign first, then encrypt** the signed message, so the signature (and the signer's identity) is hidden inside the encryption. Mind the forwarding caveat in §3.3.
- **Visible even in an encrypted S/MIME mail:** `From`, `To`, `Cc`, `Date`, **`Subject`** (in classic S/MIME), the size, and the server-side routing headers. Some clients implement *header protection*, which moves a real Subject inside and shows a placeholder outside, but do not rely on it.
- **EFAIL (2018)** exploited the malleability of CBC-mode `EnvelopedData` to exfiltrate plaintext through HTML content. Mitigations: AEAD (`AuthEnvelopedData` with AES-GCM, RFC 5083/5084, which S/MIME 4.0 recommends), and not loading remote content in mail. Client support for `AuthEnvelopedData` varies.

### 6.4 Hands-on: S/MIME with `openssl cms` (verified)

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

`openssl cms -cmsout -print` on `enc.eml` shows **two** `KeyTransRecipientInfo` entries (Bob and Alice) and one `aes-256-gcm` content encryption. That is §2.2's hybrid structure exactly.

### 6.5 University email certificate and Thunderbird (corrected)

The university supplied a certificate, a private key, the chain and a combined certificate-plus-chain, plus a `.p12`. As §4.4 explains, that means the provider generated your key.

**1. Check the material before importing.**

```bash
openssl pkey -in private-key.pem -pubout | openssl sha256      # must match ↓
openssl x509 -in certificate.pem -noout -pubkey | openssl sha256
openssl x509 -in certificate.pem -noout -subject -ext subjectAltName,extendedKeyUsage -dates
#   expect: email:<your university address>, E-mail Protection, a future notAfter
```

**2. Use the supplied `.p12`, or build one if you only have PEM files.**

```bash
umask 077
openssl pkcs12 -export -name "University S/MIME" \
  -inkey private-key.pem -in certificate.pem -certfile chain.pem \
  -out university-email.p12            # prompts for a strong export password
```

OpenSSL 3 writes AES-256-CBC with PBKDF2 and a SHA-256 MAC (verified). Current Thunderbird imports that format. Add `-legacy` only if an *old* importer refuses it.

**3. Thunderbird** (menu names vary slightly between versions):

1. ≡ → **Settings → Privacy & Security → Certificates → Manage Certificates**. The same dialog opens from Account Settings → End-To-End Encryption → **Manage S/MIME Certificates**.
2. **Your Certificates → Import…** → choose the `.p12` → enter its password.
3. **Missing step added:** if the issuing CA is not already trusted (Thunderbird does not offer your certificate, or shows it as invalid), import the root and intermediate on the **Authorities** tab and enable trust **to identify email users**. Only certificates Thunderbird considers valid can be selected.
4. **Account Settings → (your university account) → End-To-End Encryption → S/MIME:** select the personal certificate for **digital signing** and for **encryption** (the same certificate if its key usage allows both).
5. Optionally turn on signing by default. When composing, use the Security / Encrypt toolbar options. Choose S/MIME if OpenPGP is also configured.
6. **Test:** send a *signed* mail to a colleague who uses an S/MIME-capable client, confirm the signature shows as valid, and let them reply *signed*. Now each of you has the other's certificate (Certificate Manager → **People**) and can send *encrypted* mail.

**Corrected: the Gmail point.** S/MIME is done by the client, not the mail provider:

- Thunderbird can sign and encrypt over **any** IMAP/SMTP account, Gmail included.
- The university certificate is bound to your **university address**. Signing mail sent *from* a Gmail address with it produces an address-mismatch warning at the recipient. Use it from the university identity.
- Only Gmail's **web interface** (hosted S/MIME) depends on the account type: it exists in certain Google Workspace editions and only when an administrator enables it. Ordinary personal Gmail on the web cannot verify or decrypt S/MIME.
- A meaningful end-to-end test therefore needs **two S/MIME-capable clients**, each holding a certificate that matches the address it sends from.

### 6.6 S/MIME vs transport and domain mechanisms

| Mechanism | What it protects | What it does not |
|---|---|---|
| SMTP/IMAP over TLS (STARTTLS, implicit TLS) | Each network hop separately | Content on servers; hops you don't control. Opportunistic STARTTLS can be downgraded unless MTA-STS or DANE is enforced |
| DKIM / SPF / DMARC | The **sending domain's** servers signed or sent the mail | Not end-to-end; says nothing about the individual sender; no confidentiality |
| S/MIME signature | Content integrity plus origin authentication of the **individual key holder** (via certificate trust) | Confidentiality; classic S/MIME does not protect Subject or other headers |
| S/MIME encryption | Body and attachments, for the intended key holders only | Sender, recipients, Date, **Subject** (classic), size, routing; forward secrecy |

A compromised endpoint defeats all of these once plaintext exists there.

---

## 7. SSH: two separate identities  ·  diagram ⑥

### 7.1 Overview (corrected diagram, finding F2)

SSH normally authenticates **both** the server (host key) and the user (user key, password, Kerberos…). These are **different key pairs with different jobs**.

```text
SSH client                                                     SSH server
  user private key  (~/.ssh/id_ed25519)                          host private key (/etc/ssh/ssh_host_*_key)
  known_hosts       (trusted HOST public keys)                   authorized_keys  (allowed USER public keys, per account)

  ① TCP connect, version strings, KEXINIT (algorithm negotiation)
  ② ephemeral key exchange (mlkem768x25519 / curve25519) ─────► │
    │◄──── server's ephemeral share + HOST PUBLIC KEY + SIGNATURE over exchange hash H
  ③ client: verify signature, look up host key in known_hosts ✔ (else abort/prompt)
  ④ NEWKEYS ═════════════ transport ENCRYPTED from here on (AEAD session keys) ═════════════
  ⑤ user auth (inside encryption): sign(session-id ‖ request) with USER PRIVATE KEY ─►
    │                                     server: is the key in authorized_keys for this user? signature valid?
  ⑥ channels: shell / exec / sftp / port forwards, all under session keys
```

### 7.2 SSH session establishment, step by step

1. **TCP** connection (port 22 by default).
2. **Version exchange** (`SSH-2.0-OpenSSH_10.2…`) and `SSH_MSG_KEXINIT`. Each side lists its key-exchange, host-key, cipher and MAC algorithms, and the first mutually supported entry wins. OpenSSH also advertises `kex-strict-*` here, the "strict KEX" countermeasure against the Terrapin attack (CVE-2023-48795; OpenSSH ≥ 9.6).
3. **Ephemeral key exchange.** On OpenSSH 10.2 the default first choice is **`mlkem768x25519-sha256`** (hybrid post-quantum; verified with `ssh -G`), then `sntrup761x25519-sha512`, then `curve25519-sha256`. The client sends its ephemeral share(s). The server replies with its share, **its host public key `K_S`** and a **signature over the exchange hash `H`**. `H` covers the version strings, both KEXINITs, `K_S`, both ephemeral shares and the shared secret. The first `H` becomes the **session identifier**.
4. **Host authentication.** The client verifies the signature with `K_S` and checks that `K_S` is trusted *for the name it dialled* (`known_hosts`, `ssh_known_hosts`, an `@cert-authority` line or SSHFP). A mismatch makes it abort (§7.3).
5. **`SSH_MSG_NEWKEYS`**: both sides derive symmetric keys from the shared secret and `H`. Default ciphers are ChaCha20-Poly1305 and AES-GCM. **Everything from here on is encrypted.**
6. **User authentication** (`ssh-userauth` service). For public keys, the client may first ask whether a key would be acceptable, then signs `session identifier ‖ user ‖ service ‖ key` with the user private key. Because the session identifier is unique, the signature cannot be replayed into another session. Other methods: `password`, `keyboard-interactive` (OTP), `gssapi-with-mic` (Kerberos), `hostbased` (§7.6).
7. **Authorization and channels** (`ssh-connection`): the server checks the account (`authorized_keys` and its options, `AllowUsers`/`AllowGroups`, PAM account rules), then opens shell, exec or SFTP channels. Keys are periodically renewed (rekeying).

Long-term host and user keys **only sign**. The ephemeral exchange produces the session keys, so a later theft of host or user keys does not decrypt recorded sessions (forward secrecy).

### 7.3 SSH host keys: authenticate the server

Each server has one host key pair per algorithm, created at install or first boot (`ssh-keygen -A` creates RSA, ECDSA and Ed25519; DSA is no longer supported in OpenSSH 10).

```text
/etc/ssh/ssh_host_ed25519_key       # private, root-only (some distributions use group ssh_keys)
/etc/ssh/ssh_host_ed25519_key.pub   # public
/etc/ssh/ssh_host_ecdsa_key{,.pub}
/etc/ssh/ssh_host_rsa_key{,.pub}
```

Trust sources on the client: `~/.ssh/known_hosts`, the system-wide `/etc/ssh/ssh_known_hosts`, `@cert-authority` lines (SSH host CA, §9) and DNSSEC-signed **SSHFP** records (`VerifyHostKeyDNS yes`).

```bash
# On the server (or its console): the authoritative fingerprint
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub

# From the client: discover a key (NOT authentication) and print ITS fingerprint for comparison
ssh-keyscan -t ed25519 node01 | ssh-keygen -lf -

# Find / remove known_hosts entries (works with hashed entries; non-22 ports as '[node01]:2222')
ssh-keygen -F node01
ssh-keygen -R node01        # only after you have confirmed a legitimate host-key change
```

- `ssh-keyscan` says what *something* answering at that address presents, which could be an attacker. **Compare its fingerprint with an authoritative source** (the server console, provisioning output, a configuration-management record) before trusting it.
- `StrictHostKeyChecking`: `yes` refuses unknown keys, `ask` (the default) prompts, and `accept-new` accepts unknown keys silently (trust on first use) but still **refuses changed keys**. `no` turns off protection and should never be used.
- **Cloned images (added):** if nodes were cloned from one disk image without regenerating host keys, they all share one host key. Any of them, or anyone who copies the image, can impersonate the others. Regenerate on first boot (`rm /etc/ssh/ssh_host_*; ssh-keygen -A; systemctl restart ssh` or `sshd`). The playbook in §8.6 detects duplicates.
- `REMOTE HOST IDENTIFICATION HAS CHANGED` (verified in testing) means a reinstall, a rotated key, or an attack. Find out which through an independent channel, then `ssh-keygen -R` and add the verified new key.
- `UpdateHostKeys` (on by default) lets an already-trusted server announce its *additional or rotated* host keys over the authenticated connection, which makes planned rotation smooth.

### 7.4 SSH user keys: authenticate the client user

```bash
# Create a user key pair with a passphrase (stored encrypted, bcrypt-KDF)
ssh-keygen -t ed25519 -C "alice@laptop" -f ~/.ssh/id_ed25519
#   hardware-backed alternative (FIDO2 token): ssh-keygen -t ed25519-sk

# Install the public key using an existing login (e.g. password).
# This first connection is where you accept the HOST key, so verify the fingerprint now.
ssh-copy-id -i ~/.ssh/id_ed25519.pub user@node01

# Connect with exactly this key (stops the agent offering every key it holds)
ssh -i ~/.ssh/id_ed25519 -o IdentitiesOnly=yes user@node01
```

`~/.ssh/authorized_keys` on the server lists the public keys allowed to log in **as that account**. The location can be changed, or replaced by `AuthorizedKeysCommand` or certificates (§9). The private key is never transmitted (§7.2 step 6).

**`authorized_keys` options (added)** restrict what a key may do. They are essential for automation keys:

```text
from="10.0.0.0/24",no-agent-forwarding,no-X11-forwarding ssh-ed25519 AAAA… cluster@node02
restrict,command="/usr/local/bin/backup-only" ssh-ed25519 AAAA… backup@nas
expiry-time="20270331" ssh-ed25519 AAAA… contractor@laptop
```

- `restrict` turns off all forwarding and PTY allocation. `from=` limits the source address (verified: a key restricted to `10.0.0.0/24` was refused from 127.0.0.1). `command=` forces one command. `expiry-time=` makes a plain key expire.

**Passphrases vs automation (added):**

- Interactive and administrator keys, including the Ansible controller key C, should have a passphrase and be used through `ssh-agent`, or live on a FIDO token.
- Node-to-node cluster keys (MPI, job launchers) usually must work non-interactively, so they are often unencrypted. Compensate with strict file permissions, `from=` restrictions, a dedicated unprivileged account, and rotation.
- **Agent forwarding (`-A`)** lets anyone with root on the remote host use your agent while you are connected. Prefer `ProxyJump` (`ssh -J bastion node01`), which needs no forwarding.

### 7.5 `known_hosts` vs `authorized_keys`

| Aspect | `known_hosts` | `authorized_keys` |
|---|---|---|
| Read by | SSH **client** (for host-based auth, also the server; see §7.6) | SSH **server** |
| Contains | Trusted **host** public keys, keyed by host name/IP | **User** public keys allowed for one account, plus options |
| Question answered | "Am I talking to the right server?" | "May this key log in as this user, and with which restrictions?" |
| Private counterpart | That server's host private key | That user's private key |
| Locations | `~/.ssh/known_hosts`, `/etc/ssh/ssh_known_hosts` | `~<user>/.ssh/authorized_keys` (configurable) |
| If wrong | `Host key verification failed` or the "CHANGED" warning | `Permission denied (publickey)` |

In ordinary public-key authentication, a host key is not a login key and a user key is not a host identity. Putting a host key in `authorized_keys` does not create host trust, and putting a user key in `known_hosts` does not authorize a login. **The exception is host-based authentication, below.**

### 7.6 Alternatives common in HPC (added; corrects finding F3)

| Method | How it works | When to use |
|---|---|---|
| **Host-based authentication** | The client *machine* signs with **its host key** (through the setuid helper `ssh-keysign`). The server accepts users from hosts listed in `/etc/ssh/shosts.equiv` whose host keys are in the server's `/etc/ssh/ssh_known_hosts`. Needs `HostbasedAuthentication yes` on both sides and `EnableSSHKeysign yes` on the client | Passwordless intra-cluster SSH for **all** users without per-user keys. Trust is per machine, so one compromised node can act as any user it hosts |
| **Kerberos / GSSAPI** | Users authenticate with Kerberos tickets (`gssapi-with-mic`), and host trust can also come from Kerberos | Sites with an existing Kerberos/AD realm |
| **SSH certificates** | §9 | Large fleets and short-lived credentials |
| **Per-user keys** (this document's mesh) | §8 | Few nodes, or explicit per-node identities required |

---

## 8. SSH key architecture for Ansible and an HPC cluster  ·  diagrams ⑦ ⑧

### 8.1 Three independent key roles

| Role | Private key held by | Public key installed in | Purpose |
|---|---|---|---|
| **C**: controller admin user key | Administrator account on the controller (passphrase + agent) | Admin account's `authorized_keys` on every node | Ansible and administration, controller → node |
| **U1–U3**: cluster-user key of each node | The cluster account on that node only | The cluster account's `authorized_keys` on the **other** nodes | Node ↔ node SSH (MPI, job launch) |
| **H1–H3**: host key of each node | `sshd` on that node (root-only) | `known_hosts` of every client that connects to the node: the controller, the other nodes, and administrators' laptops | Prove each node's server identity |

The controller needs its own host key only if it runs `sshd` (most Linux machines do). It needs more user keys only for additional independent identities.

### 8.2 How many key pairs? (clarified, finding F5)

```text
Controller:  admin user key pair C           (+ its own host keys if it runs sshd)
Node01:      cluster-user key pair U1  +  host key pair(s) H1
Node02:      cluster-user key pair U2  +  host key pair(s) H2
Node03:      cluster-user key pair U3  +  host key pair(s) H3
```

| Assumption | Count |
|---|---|
| Minimal model from the original (1 host key per node, controller without sshd) | 1 + 3 + 3 = **7** ✔ arithmetic correct |
| Realistic default install (`ssh-keygen -A` → RSA + ECDSA + Ed25519 per node) | 1 + 3 + 3×3 = **13** |
| … and the controller also runs sshd | 13 + 3 = **16** |

For trust you only need to distribute **one** host-key type per node (Ed25519 in §8.6), as long as clients prefer that type. OpenSSH's default host-key algorithm order puts Ed25519 first (verified with `ssh -G`).

```text
             Controller (C)
           ┌──────┼──────┐   admin logins: C → Node01, Node02, Node03
           ▼      ▼      ▼
        Node01 ◄──────► Node02
           ▲  ╲        ╱  ▲
           │   ╲      ╱   │   peer mesh: each node ↔ each other node (6 directed links)
           │    ▼    ▼    │
           └──► Node03 ◄──┘
```

### 8.3 Trust distribution (with the missing details added)

| Machine | Cluster user's `authorized_keys` | Admin user's `authorized_keys` | Trusted host keys (`/etc/ssh/ssh_known_hosts`) |
|---|---|---|---|
| Controller | not needed for outgoing SSH | — | H1, H2, H3 (installed during bootstrap, §8.4) |
| Node01 | U2, U3 (with `from=`) | C | H2, H3 |
| Node02 | U1, U3 | C | H1, H3 |
| Node03 | U1, U2 | C | H1, H2 |

U and H denote **public** keys only. Additions:

- **Every alias needs an entry.** `known_hosts` is matched against the name you actually typed. If jobs connect to `node01`, `node01.cluster.local`, `10.0.0.11` or an interconnect name such as `node01-ib`, all of them must appear: `node01,node01.cluster.local,10.0.0.11 ssh-ed25519 AAAA…`.
- **Host trust is machine-wide, so put it in `/etc/ssh/ssh_known_hosts`.** Then every account on the node (cluster user, admins, services) trusts the peers, and nobody's personal file needs editing.
- **Self-connections:** some launchers SSH to their own host name. If yours does, add the node's own U to its own `authorized_keys` and its own H to its own known hosts.
- If the administrator and cluster accounts are deliberately the same, their entries coexist, but separating the roles limits damage if one key is compromised.

### 8.4 Phase 0: bootstrap of trust (new, finding F17)

Ansible's `host_key_checking` is **on by default** and must stay on. Before phase A can run at all:

1. **H1–H3 are trusted on the controller.** Get each fingerprint from an **authoritative channel** (provisioning or cloud-init log, out-of-band console, or a host key you pre-generated and injected) and compare it with `ssh-keyscan … | ssh-keygen -lf -` before adding it to the controller's `known_hosts`.
2. **C is authorized on each node's admin account**, injected at provisioning (kickstart, cloud-init `ssh_authorized_keys`) or with a one-time `ssh-copy-id` over a password login whose host key you verified in step 1.

After that, **every Ansible connection is mutually authenticated**: the node proved H*i* and the controller proved C. So reading `/etc/ssh/ssh_host_ed25519_key.pub` *through Ansible* is an **authenticated** way to collect host keys. It is safer than running `ssh-keyscan` from the nodes, which is unauthenticated. This is why phase B collects identities over Ansible instead of having nodes scan each other.

### 8.5 Ansible workflow: identity collection versus trust installation

According to the earlier discussion, tasks **B26–B36** of the original role carried out phase B, and B36 published the result as **`ssh_mesh_identity`**. That role is not available, so those numbers are historical labels (finding F31). The reference playbook below uses its own IDs.

```text
Phase 0  Bootstrap (§8.4): controller trusts H1–H3; C authorized on nodes.

Phase A  Prepare accounts and keys
  A1/A2  cluster group and user with FIXED GID/UID on every node; generate Ui (never overwrite)
  A3     host keys Hi exist (ssh-keygen -A only if missing)

Phase B  Collect and validate identities              (original B26–B36)
  B1/B2  read Hi.pub and Ui.pub over the authenticated Ansible connection
  B3     validate: correct key type, public-key material only
  B4     publish   ssh_mesh_identity = {host, aliases, host_key, user_key}  (original B36)
  B5     cluster-wide checks: every node reported; no duplicated host or user keys (cloned images, shared home)

Phase C  Apply trust (consumes ssh_mesh_identity of the PEERS)
  C1     /etc/ssh/ssh_known_hosts: managed block with every peer's aliases + Hj
  C2     cluster user's authorized_keys: every peer's Uj with from="cluster network"
         (other entries are preserved: not exclusive)

Phase D  Verify
  D1     as the cluster user: ssh -o BatchMode=yes -o StrictHostKeyChecking=yes peer true
  D2     host_key_checking is still enabled on the controller
         (controller → node admin login is proven by Ansible having connected at all)
```

Publishing (B4) **does not install trust**. Keeping discovery, validation and configuration separate means a bad identity stops the run at B3/B5, before any node trusts it.

### 8.6 Reference playbook (tested, idempotent)

Layout:

```text
inventory.ini
group_vars/cluster.yml
ssh_mesh.yml
```

`inventory.ini`:

```ini
[cluster]
node01 ansible_host=10.0.0.11
node02 ansible_host=10.0.0.12
node03 ansible_host=10.0.0.13

[cluster:vars]
ansible_user=admin
```

`group_vars/cluster.yml`:

```yaml
---
# Defaults for the SSH mesh; override per host in host_vars/ if needed.
mesh_user: cluster
mesh_uid: 2001
mesh_gid: 2001
mesh_key_file: .ssh/id_ed25519                   # relative to the user's home
mesh_host_key_file: /etc/ssh/ssh_host_ed25519_key.pub
mesh_known_hosts_file: /etc/ssh/ssh_known_hosts  # system-wide host trust
mesh_authorized_keys_file: ""                    # "" = the user's ~/.ssh/authorized_keys
mesh_source_network: 10.0.0.0/24                 # where peer logins may come from
mesh_aliases: "{{ [inventory_hostname, ansible_host | default(inventory_hostname)] | unique }}"
mesh_peers: "{{ groups['cluster'] | reject('equalto', inventory_hostname) | list }}"   # keeps inventory order (idempotent)
```

`ssh_mesh.yml`:

```yaml
---
# Reference implementation of the four phases (A–D) of the SSH mesh.
# Prerequisite (bootstrap, outside this playbook): the controller can already
# log in to every node as the admin user with key C, and the controller's
# known_hosts already contains H1–H3 verified out of band. Ansible keeps
# host_key_checking enabled (its default), so it never connects to an
# unverified node.
- name: SSH mesh between cluster nodes
  hosts: cluster
  become: true
  # Variables: group_vars/cluster.yml
  tasks:
    # ---------------- Phase A: prepare accounts and keys ----------------
    - name: "A1 | Cluster group with a fixed GID"
      ansible.builtin.group:
        name: "{{ mesh_user }}"
        gid: "{{ mesh_gid }}"
      tags: [phase_a]

    - name: "A2 | Cluster user with a fixed UID and its own Ed25519 key pair (Ui)"
      ansible.builtin.user:
        name: "{{ mesh_user }}"
        uid: "{{ mesh_uid }}"
        group: "{{ mesh_user }}"
        generate_ssh_key: true          # never overwrites an existing key
        ssh_key_type: ed25519
        ssh_key_file: "{{ mesh_key_file }}"
        ssh_key_comment: "{{ mesh_user }}@{{ inventory_hostname }}"
      register: mesh_account
      tags: [phase_a, always]           # later phases need mesh_account

    - name: "A3 | Server host keys (Hi) exist"
      ansible.builtin.command: ssh-keygen -A
      args:
        creates: "{{ mesh_host_key_file | regex_replace('\\.pub$', '') }}"
      tags: [phase_a]

    # ---------------- Phase B: collect and validate identities ----------------
    - name: "B1 | Read the host public key over the authenticated admin connection"
      ansible.builtin.slurp:
        src: "{{ mesh_host_key_file }}"
      register: mesh_host_pub_raw
      tags: [phase_b, phase_c]

    - name: "B2 | Read the cluster-user public key"
      ansible.builtin.slurp:
        src: "{{ mesh_account.ssh_key_file }}.pub"
      register: mesh_user_pub_raw
      tags: [phase_b, phase_c]

    - name: "B3 | Validate both keys: Ed25519, public-key format only"
      ansible.builtin.assert:
        that:
          - (mesh_host_pub_raw.content | b64decode).split() | length >= 2
          - (mesh_host_pub_raw.content | b64decode).split()[0] == 'ssh-ed25519'
          - (mesh_user_pub_raw.content | b64decode).split()[0] == 'ssh-ed25519'
          - "'PRIVATE KEY' not in (mesh_host_pub_raw.content | b64decode)"
          - "'PRIVATE KEY' not in (mesh_user_pub_raw.content | b64decode)"
        fail_msg: "Unexpected key material on {{ inventory_hostname }}"
        quiet: true
      tags: [phase_b, phase_c]

    - name: "B4 | Publish this node's identity as ssh_mesh_identity"
      ansible.builtin.set_fact:
        ssh_mesh_identity:
          host: "{{ inventory_hostname }}"
          aliases: "{{ mesh_aliases }}"
          host_key: "{{ ((mesh_host_pub_raw.content | b64decode).split())[0:2] | join(' ') }}"
          user_key: "{{ (mesh_user_pub_raw.content | b64decode) | trim }}"
      tags: [phase_b, phase_c]

    - name: "B5 | Every node published an identity and no two nodes share a host key"
      ansible.builtin.assert:
        that:
          - groups['cluster'] | map('extract', hostvars, 'ssh_mesh_identity') | select('defined') | list | length == groups['cluster'] | length
          - groups['cluster'] | map('extract', hostvars, ['ssh_mesh_identity', 'host_key']) | unique | length == groups['cluster'] | length
          - groups['cluster'] | map('extract', hostvars, ['ssh_mesh_identity', 'user_key']) | unique | length == groups['cluster'] | length
        fail_msg: "Missing identity or duplicated key (cloned image?). Regenerate before continuing."
        quiet: true
      run_once: true
      tags: [phase_b, phase_c]

    # ---------------- Phase C: apply trust ----------------
    - name: "C1 | Trust peer host keys system-wide (managed block; other lines preserved)"
      ansible.builtin.blockinfile:
        path: "{{ mesh_known_hosts_file }}"
        create: true
        mode: "0644"
        marker: "# {mark} ANSIBLE MANAGED BLOCK: ssh mesh host keys"
        block: |
          {% for peer in mesh_peers %}
          {{ hostvars[peer].ssh_mesh_identity.aliases | join(',') }} {{ hostvars[peer].ssh_mesh_identity.host_key }}
          {% endfor %}
      tags: [phase_c]

    - name: "C2 | Authorize peer cluster-user keys, restricted to the cluster network"
      ansible.posix.authorized_key:
        user: "{{ mesh_user }}"
        path: "{{ mesh_authorized_keys_file or omit }}"
        key: "{{ hostvars[item].ssh_mesh_identity.user_key }}"
        key_options: 'from="{{ mesh_source_network }}",no-agent-forwarding,no-X11-forwarding'
        state: present                 # not exclusive: other authorized entries survive
      loop: "{{ mesh_peers }}"
      tags: [phase_c]

    # ---------------- Phase D: verify ----------------
    - name: "D1 | Node-to-node login works non-interactively with strict host-key checking"
      ansible.builtin.command: >-
        ssh -o BatchMode=yes -o StrictHostKeyChecking=yes -o IdentitiesOnly=yes
        -i {{ mesh_account.ssh_key_file }} {{ item }} true
      become_user: "{{ mesh_user }}"
      loop: "{{ mesh_peers }}"
      changed_when: false
      tags: [phase_d]

    - name: "D2 | Host-key checking is still enabled on the controller"
      ansible.builtin.assert:
        that:
          - lookup('ansible.builtin.config', 'HOST_KEY_CHECKING') | bool
        fail_msg: "host_key_checking was disabled; re-enable it instead of bypassing trust"
        quiet: true
      run_once: true
      delegate_to: localhost
      become: false
      tags: [phase_d]
```

```bash
ansible-playbook -i inventory.ini ssh_mesh.yml --check --diff   # preview
ansible-playbook -i inventory.ini ssh_mesh.yml                  # apply A–D
ansible-playbook -i inventory.ini ssh_mesh.yml --tags phase_c   # re-apply trust only (B runs too: it is tagged phase_c)
```

**What was tested.** Three simulated nodes (local connection, separate key and trust files per node). Phases A–C ran successfully. Four further runs reported `changed=0` (idempotent). A deliberately **duplicated host key** was stopped at B5. D2 passed normally and failed when `ANSIBLE_HOST_KEY_CHECKING=False` was set. The D1 `ssh` command was verified separately against a real `sshd` (§7.3). Resulting `known_hosts` block on node01:

```text
# BEGIN ANSIBLE MANAGED BLOCK: ssh mesh host keys
node02,10.0.0.12 ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIGko9Lb5…
node03,10.0.0.13 ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIPJcX01r…
# END ANSIBLE MANAGED BLOCK: ssh mesh host keys
```

**Three Ansible pitfalls found while testing** (each broke an earlier draft):

1. **Play-level `vars:` override inventory and `host_vars`.** Defaults placed in the play silently ignored per-host overrides. Defaults belong in `group_vars/` (or role `defaults/`).
2. **`--skip-tags` skips a task if it has *any* skipped tag.** A2 registers `mesh_account`, which later phases need, so it is tagged `always`.
3. **The `difference` filter returns its result in random order** (it goes through a Python `set`). Building `mesh_peers` with it rewrote the `known_hosts` block in random order and reported `changed` on unchanged runs. `reject('equalto', …)` keeps inventory order.

### 8.7 UID/GID and shared home directories

- **Consistent UID/GID** on every node matters for shared file systems (NFS, Lustre, GPFS) and for job and workload identity. It does **not** authorize SSH logins.
- **If home directories are shared** (NFS `/home`), then `~cluster/.ssh/` is **one** directory for all nodes:
  - Per-node key generation would race on the same `id_ed25519`, so "independent per-node keys" is impossible there. B5 fails on duplicated user keys, which is the intended warning.
  - The usual design is then **one** cluster-user key pair, generated once, whose public key is in the shared `authorized_keys`. Alternatively use host-based authentication (§7.6). Host keys stay per node either way, because `/etc/ssh` is local.
  - Choose `/etc/ssh/ssh_known_hosts` (local) for host trust in both designs.

### 8.8 Testing and troubleshooting (expanded)

Client side:

```bash
ssh -vvv user@node01                                         # negotiation, offered keys, why auth failed
ssh -o BatchMode=yes -o StrictHostKeyChecking=yes user@node01 true   # non-interactive check
ssh -G user@node01 | grep -Ei 'identityfile|kexalgorithms|stricthostkeychecking|user '
ssh-keygen -lf ~/.ssh/id_ed25519.pub                          # fingerprint of your key
ssh-add -l                                                    # keys currently in the agent
```

Server side (needs admin rights):

```bash
sudo sshd -t                        # syntax check of sshd_config
sudo sshd -T | grep -Ei 'pubkey|authorizedkeys|strictmodes|passwordauth|hostbased'
sudo journalctl -u ssh -e           # Debian/Ubuntu   (RHEL/Fedora: -u sshd)
namei -l ~user/.ssh/authorized_keys # ownership/mode of EVERY directory on the path
sudo restorecon -Rv ~user/.ssh      # RHEL/Fedora with SELinux: fix file labels
```

| Symptom | Most likely cause | Fix |
|---|---|---|
| `Host key verification failed` | Host key unknown (with `BatchMode`/strict) or name not in `known_hosts` | Add the *verified* key for **that exact name/alias** |
| `REMOTE HOST IDENTIFICATION HAS CHANGED` | Reinstall, rotated key, cloned image, or attack | Verify out of band, then `ssh-keygen -R`, then add the new key |
| `Permission denied (publickey)` | Wrong key offered; key not in that **account's** `authorized_keys`; a `from=` mismatch; **StrictModes** (home, `.ssh` or file group/world-writable); SELinux label | `ssh -vvv` on the client, **`journalctl` on the server** (the client never says why). In testing the server logged *"bad ownership or modes for directory /tmp"* |
| `Too many authentication failures` | Agent offered many keys before the right one (`MaxAuthTries`) | `-i key -o IdentitiesOnly=yes` |
| `WARNING: UNPROTECTED PRIVATE KEY FILE!` | Private key readable by others | `chmod 600 ~/.ssh/id_*` (keep `.pub` 644) |
| `no matching host key type found` / `no matching key exchange method` | Old peer only supports removed algorithms (`ssh-rsa` with SHA-1, DSA, old DH groups) | Upgrade the peer. Enabling a legacy algorithm should be a temporary, single-host exception |
| `Connection refused` / timeout | sshd not running, wrong port, firewall, routing; happens before any key is checked | `systemctl status ssh`, `ss -tlnp`, firewall rules |

---

## 9. X.509 certificates vs SSH certificates  ·  diagram ⑨

Plain OpenSSH key authentication needs no CA: keys are trusted directly. OpenSSH also has **its own certificate format**, which is not X.509 (simpler: no chains, no extensions zoo).

| Feature | X.509 PKI | Plain SSH key trust | OpenSSH certificates |
|---|---|---|---|
| Typical use | TLS, S/MIME, code signing | SSH, small scale | SSH at scale |
| Identity | Subject/SAN in a CA-signed certificate | The key itself | **Principals** (user names / host names) in an SSH-CA-signed certificate |
| Trust anchor | Installed root CAs | Each host key / user key individually | One SSH CA public key: `@cert-authority` in `known_hosts`; `TrustedUserCAKeys` in `sshd_config` |
| Chain | Root → intermediate(s) → leaf | None | None: one CA level |
| Expiry | `notAfter` | None by default; `expiry-time=` option possible | Validity interval (`-V`), typically hours or days for users |
| Revocation | CRL / OCSP | Remove the line | **KRL** (`RevokedKeys`) |

Tested commands:

```bash
# Create two separate CAs (keep them offline / in an HSM in production)
ssh-keygen -t ed25519 -f host_ca -C host-ca
ssh-keygen -t ed25519 -f user_ca -C user-ca

# Host certificate for node01 (-h), valid 52 weeks, for every name clients use
ssh-keygen -s host_ca -I node01-host -h -n node01,node01.cluster.local,10.0.0.11 \
  -V +52w /etc/ssh/ssh_host_ed25519_key.pub         # -> ssh_host_ed25519_key-cert.pub
#   sshd_config:   HostCertificate /etc/ssh/ssh_host_ed25519_key-cert.pub
#   client known_hosts (replaces per-host lines):
#   @cert-authority *.cluster.local,node0* ssh-ed25519 AAAA…host-ca

# User certificate for principal "cluster", valid 1 day
ssh-keygen -s user_ca -I cluster-user-cert -n cluster -V +1d ~/.ssh/id_ed25519.pub
#   sshd_config:   TrustedUserCAKeys /etc/ssh/user_ca.pub

ssh-keygen -L -f ~/.ssh/id_ed25519-cert.pub     # inspect principals and validity
```

Verified: a client with only an `@cert-authority` line logged in to a server presenting a host certificate, using a user certificate. The server logged `Accepted certificate ID "cluster-user-cert" … signed by ED25519 CA`.

SSH certificates remove the need to distribute every host and user key. They do **not** remove account-level authorization (principals must map to accounts), the need to protect the CA keys (a stolen user CA can mint logins for every principal), or revocation planning.

---

## 10. Security principles and limitations

- **Private keys never travel.** Not through the mesh, Git, ordinary e-mail or chat. A `.p12` containing a key is equally secret. Keys generated by someone else (§4.4) were exposed to them.
- **Authenticate public keys before trusting them.** "Public" does not mean trustworthy. `ssh-keyscan` and "accept new" are discovery, not verification.
- **One key per identity and role.** Use separate admin, cluster-user and host keys. Rotate on schedule. Revoke or remove immediately on compromise.
- **Permissions:** `~/.ssh` `0700`; private keys `0600`; `authorized_keys` `0600` (or `0644`), owned by the user. **The home directory and every parent directory must not be group- or world-writable** (sshd `StrictModes`). Do not blindly change existing system permissions; inspect with `namei -l` first.
- **Never disable host-key verification** to make automation work (`StrictHostKeyChecking=no`, `ANSIBLE_HOST_KEY_CHECKING=False`). Bootstrap trust properly (§8.4).
- **Restrict automation keys** with `from=`, `restrict` and `command=`. Avoid agent forwarding and use `ProxyJump`.
- **Signatures authenticate keys, not people.** Certificates, policies and key custody connect the two.
- **Forward secrecy:** SSH and TLS 1.3 have it through ephemeral exchange. S/MIME and other stored-message encryption do **not**. Losing a decryption key exposes every message ever encrypted to it, and deleting it destroys your access to them.
- **Algorithm hygiene (as of November 2026):**
  - Prefer Ed25519 (or ECDSA P-256) and RSA ≥ 3072 with PSS/OAEP. Use AES-GCM or ChaCha20-Poly1305, and SHA-256 or better.
  - DSA has been removed from OpenSSH 10. `ssh-rsa` (SHA-1) signatures are disabled by default, but RSA *keys* still work with `rsa-sha2-256/512` (verified: OpenSSH 10.2's default accepted list contains no SHA-1 RSA and no DSA).
  - MD5 and SHA-1 certificates are unacceptable.
- **Post-quantum transition:**
  - Session key exchange is already hybrid post-quantum by default in OpenSSH 10 (`mlkem768x25519-sha256`) and in OpenSSL 3.5 TLS (`X25519MLKEM768`). Keep both up to date.
  - Signatures (host keys, user keys, certificates) remain classical for now. That is less urgent, because forging one needs a quantum computer *at connection time*.
  - Stored S/MIME ciphertext is the exposed case ("harvest now, decrypt later").
  - NIST IR 8547 plans to deprecate quantum-vulnerable public-key algorithms (RSA, ECDSA, EdDSA, (EC)DH) after 2030 and disallow them after 2035, with hybrid schemes still allowed.
- **Endpoints are the limit.** A compromised client or server sees plaintext and can use loaded keys. Cryptography protects data in transit and at rest only within its threat model.

---

## 11. Final mental model

```text
Symmetric key (AEAD)    = fast confidentiality + integrity for bulk data; never reuse a nonce
MAC                     = integrity/authentication between holders of one shared key; no non-repudiation
Hash                    = fixed-size fingerprint; integrity only when the digest itself is trusted
Private key             = secret proof of control of a cryptographic identity; never leaves its owner
Public key              = counterpart used to verify signatures or to encrypt/encapsulate
Key agreement / KEM     = two parties derive a fresh shared secret; ephemeral → forward secrecy
Digital signature       = proof that a specific key signed specific data (not freshness, not recipient)
Certificate             = issuer-signed binding of identity + public key + constraints + validity
Certificate chain       = validation path from a leaf to a locally configured trust anchor
CSR                     = public key + requested identity, signed only to prove key possession
Revocation              = CRL / OCSP (X.509), KRL (SSH); short lifetimes limit damage
TLS / SSH handshake     = ephemeral exchange + long-term key SIGNS the transcript → session keys
S/MIME                  = hybrid encryption + CMS signatures between mail clients; no forward secrecy
SSH host key            = server identity            → client's known_hosts / @cert-authority
SSH user key            = user login identity         → server's authorized_keys (with options)
Host-based auth         = client MACHINE's host key authenticates users (HPC exception)
SSH certificate         = SSH-CA-signed key with principals + validity; replaces per-key distribution
Ansible mesh            = bootstrap trust → collect identities over authenticated channel → validate → install → verify
```

The unifying principle: **authentication, authorization, confidentiality, integrity and trust are different problems.** S/MIME, TLS, SSH and PKI combine the same few primitives in different ways to solve them. Private keys stay secret, public keys and certificates are distributed **after being authenticated**, signatures prove possession of a private key, ephemeral key agreement creates the session keys, and fast symmetric AEAD protects the bulk data.

---

## Appendix A. Verification log

Selected results from the 26 November 2026 test run (OpenSSL 3.5.5, OpenSSH 10.2p1, ansible-core 2.21.5):

| Test | Result |
|---|---|
| §3.5 RSA sign/verify as in the original | `Verified OK`; altered message → `Verification failure`, exit 1 |
| §3.5 `openssl dgst -sha256 -sign` with Ed25519 key | Error: *Explicit digest not allowed with EdDSA operations* |
| §2.1 RSA-3072 OAEP-SHA-256 with 318 / 319 bytes | 318 OK / 319 *data too large for key size* |
| §4.4 CSR self-signature check | `Certificate request self-signature verify OK` |
| §4.7 `verify -CAfile unrelated-root.pem` with real root in the default directory | **`OK`** (wrong). With `-no-CApath -no-CAstore`: `verification failed` (correct) |
| §4.7 `-verify_email` wrong address / `-purpose sslserver` on S/MIME cert | error 63 *email address mismatch* / error 26 *unsuitable certificate purpose* |
| §4.7 key ↔ certificate public-key hash | identical for the matching key, different for another key |
| §4.7 legacy RC2-40 `.p12` without / with `-legacy` | *unsupported … RC2-40-CBC* / OK |
| §6.5 `pkcs12 -export` (OpenSSL 3 default) | PBES2/PBKDF2/AES-256-CBC, MAC SHA-256 |
| §6.4 `cms -sign` / `-verify` | `multipart/signed` with `smime.p7s`; `CMS Verification successful` |
| §6.4 `cms -encrypt -aes-256-gcm` to Bob + Alice | `authEnveloped-data`, two RSA recipients; both decrypt |
| §5 TLS 1.3 default negotiation | `TLSv1.3`, `TLS_AES_256_GCM_SHA384`, group `X25519MLKEM768` |
| §7.2 `ssh -G` default KEX order | `mlkem768x25519-sha256, sntrup761x25519-sha512, …, curve25519-sha256, …` |
| §7.3 `ssh-keyscan … \| ssh-keygen -lf -` vs server-side fingerprint | identical `SHA256:…` |
| §7.3 empty `known_hosts` + `BatchMode=yes StrictHostKeyChecking=yes` | `Host key verification failed.` |
| §7.3 wrong key in `known_hosts` | `WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!` |
| §8.8 `authorized_keys` below world-writable `/tmp` (StrictModes) | client: `Permission denied (publickey)`; server log: *bad ownership or modes for directory /tmp* |
| §7.4 `from="10.0.0.0/24"` key used from 127.0.0.1 | refused |
| §9 host certificate + `@cert-authority` + user certificate | login OK; `Accepted certificate ID "cluster-user-cert"` |
| §8.6 playbook, 3 simulated nodes | A–C OK; four re-runs `changed=0`; duplicated host key stopped at B5; D2 fails when host-key checking is off |

## Appendix B. Sources for time-sensitive facts

- TLS certificate lifetime schedule (CA/B Forum ballot SC-081v3): [DigiCert](https://www.digicert.com/blog/tls-certificate-lifetimes-will-officially-reduce-to-47-days), [Sectigo](https://www.sectigo.com/blog/200-day-ssl-certificate-expiration-risk)
- NIST IR 8547 post-quantum transition timeline: [PostQuantum.com summary](https://postquantum.com/security-pqc/nist-ir-8547-final/), [Encryption Consulting](https://www.encryptionconsulting.com/education-center/nist-ir-8547-sp-800-131a-algorithm-transitions/)
- Thunderbird S/MIME setup: [Mozilla Support: End-To-End Encryption setup](https://support.mozilla.org/en-US/kb/thunderbird-help-setup-account-e2ee), [Mozilla Bugzilla 531073 (missing intermediate CA)](https://bugzilla.mozilla.org/show_bug.cgi?id=531073)
- Algorithm defaults (OpenSSH 10.2, OpenSSL 3.5.5) were read from the installed tools (`ssh -G`, `ssh -Q`, `openssl s_client`), not from web sources.

*Scope: reconstructed from the October 6 and October 16 conversation summaries, then corrected, completed with standard references, and checked by running every command. The B26–B36 task numbers refer to the earlier role and are not reproduced; §8.6 is an independent reference implementation of the same phases.*
