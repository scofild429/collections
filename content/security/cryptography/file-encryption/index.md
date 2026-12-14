---
title: "VI.C.00 File encryption"
cssclasses: [reading-index]
---

Choose a tool for the data you need to protect. GPG handles individual files and signatures. gocryptfs exposes a decrypted directory while it is mounted.

- **[[gpg-encryption-and-signing_en|VI.C.01 GPG Encryption and Signing]]** — Use GPG keys to encrypt a file and sign its contents. For the key exchange behind GPG, see [[cryptography-fundamentals_en#6.2 Hybrid encryption|VI.A.02 hybrid encryption]]. For signed mail, see [[smime-email-encryption_en|VI.A.06 S/MIME]].
- **[[linux-encrypted-folder-gocryptfs_en|VI.C.02 Encrypted Folder with gocryptfs]]** — Mount an encrypted directory to see its decrypted contents and unmount it to close that view.
