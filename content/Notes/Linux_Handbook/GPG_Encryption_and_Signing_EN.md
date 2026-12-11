---
title: "GPG Encryption and Signing"
---

# GPG Encryption and Signing

中文版：[[GPG_Encryption_and_Signing_ZH]] · Overview: [[Linux_Handbook_Overview_EN|Linux Handbook]]

GnuPG commands for managing keys, encrypting and decrypting files, and making and checking signatures, including the two Emacs commands for the same job. TLS certificates, a different public-key system, are in [[Linux_TLS_Certificates_in_Practice_EN|TLS Certificates in Practice]]. To keep a whole folder encrypted, use [[Linux_Encrypted_Folder_gocryptfs_EN|gocryptfs]]. What `gpg -e` does underneath, encrypting the file with a random key and protecting that key for each recipient, is explained in [[Cryptography_Fundamentals_EN#6.2 Hybrid encryption|Cryptography Fundamentals, section 6.2]].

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
