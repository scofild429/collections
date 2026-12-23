---
title: "VI-C-01 GPG Encrypt and Sign"
permalink: notes/linux_handbook/gpg_encryption_and_signing_en
---

[[gpg-encryption-and-signing_zh|VI-C-01 中文版]] · [[security/file-encryption/index|VI-C File encryption]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

**GnuPG** (GPG) lets you lock a file so only a chosen person can open it, and "sign" a file so others can check it really came from you and wasn't changed.

This page lists the commands for managing keys, encrypting and decrypting files, and making and checking signatures, plus the two Emacs commands for the same job. TLS certificates, a different public-key system, are in [[linux-tls-certificates-in-practice_en|VI-B-02 TLS Certificates in Practice]]. To keep a whole folder encrypted, use [[linux-encrypted-folder-gocryptfs_en|VI-C-02 gocryptfs]]. What `gpg -e` does behind the scenes (locking the file with a random key, then locking that key separately for each recipient) is explained in [[cryptography-fundamentals_en#6.2 Hybrid encryption|VI-A-02 Cryptography Fundamentals, section 6.2]].

```mermaid
flowchart LR
  K["1. Keys:<br/>create, list, export, import"] --> E["2. Encrypt / decrypt"]
  K --> S["3. Sign / verify"]
```

## 1. Manage keys

| Action | Command |
|---|---|
| Create a key pair | `gpg --full-generate-key` |
| List public / secret keys | `gpg --list-keys` / `gpg --list-secret-keys` |
| Export public key | `gpg --armor --export KEYID > pub.asc` |
| Import a key | `gpg --import key.asc` |

## 2. Encrypt and decrypt

| Action | Command |
|---|---|
| Encrypt for someone | `gpg -r RECIPIENT -e file` → `file.gpg` |
| Encrypt with a password | `gpg -c file` |
| Decrypt | `gpg -d file.gpg > file` |
| Encrypt / decrypt in Emacs | `M-x epa-encrypt-file` / `M-x epa-decrypt-file` |

## 3. Sign and verify

| Action | Command |
|---|---|
| Sign (detached) | `gpg --detach-sign file` → `file.sig` |
| Verify | `gpg --verify file.sig file` |
