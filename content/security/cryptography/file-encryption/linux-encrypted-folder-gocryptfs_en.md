---
title: "VI.C.02 Encrypted Folder with gocryptfs"
permalink: notes/linux_handbook/linux_encrypted_folder_gocryptfs_en
---

[[linux-encrypted-folder-gocryptfs_zh|VI.C.02 中文版]] · [[security/cryptography/file-encryption/index|VI.C.00 File encryption]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

gocryptfs keeps important files in an encrypted directory and shows them decrypted in a second directory only while it is mounted. It encrypts file by file, so the encrypted directory can be backed up like any other folder. Encrypting a single file or a message for someone else is done with [[gpg-encryption-and-signing_en|VI.C.01 GPG]].

## 1. How it works

```mermaid
flowchart LR
  E["encrypted/<br/>encrypted files + gocryptfs.conf"] -->|"gocryptfs encrypted decrypted<br/>(password)"| D["decrypted/<br/>plain view of the same files"]
  D -->|"fusermount3 -u decrypted"| X["decrypted/ is empty again"]
```

| Directory | Holds | Back up or sync it? |
|---|---|---|
| `encrypted/` | The encrypted files and `gocryptfs.conf` (the master key, encrypted with your password) | Yes: it contains only ciphertext |
| `decrypted/` | Nothing on disk; while mounted, the decrypted view of `encrypted/` | No: keep it out of synced folders |

## 2. Create and use an encrypted folder

```bash
sudo apt install gocryptfs
mkdir encrypted decrypted
gocryptfs --init encrypted               # once: choose the password
gocryptfs encrypted decrypted            # mount: asks for the password
# work with the files in decrypted/
fusermount3 -u decrypted                 # unmount when done
```

- `--init` prints a **master key**. Store it somewhere safe: with it you can still mount the folder if you forget the password or `gocryptfs.conf` is damaged.
- Don't delete `encrypted/gocryptfs.conf`. Without it and without the printed master key, the files cannot be decrypted.
