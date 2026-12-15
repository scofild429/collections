---
title: "VI-C-02 gocryptfs Folders"
permalink: notes/linux_handbook/linux_encrypted_folder_gocryptfs_en
---

[[linux-encrypted-folder-gocryptfs_zh|VI-C-02 中文版]] · [[security/file-encryption/index|VI-C File encryption]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

**gocryptfs** keeps important files in an encrypted folder and shows them readable in a second folder only while it's unlocked (**mounted**). Think of a safe with a window: the safe is what's on disk, and the window only shows the contents while you have it open. It encrypts file by file, so the encrypted folder can be backed up like any other folder. Encrypting a single file or a message for someone else is done with [[gpg-encryption-and-signing_en|VI-C-01 GPG]].

## 1. How it works

```mermaid
flowchart LR
  E["encrypted/<br/>encrypted files + gocryptfs.conf"] -->|"gocryptfs encrypted decrypted<br/>(password)"| D["decrypted/<br/>plain view of the same files"]
  D -->|"fusermount3 -u decrypted"| X["decrypted/ is empty again"]
```

| Directory | Holds | Back up or sync it? |
|---|---|---|
| `encrypted/` | The encrypted files and `gocryptfs.conf` (the master key, locked with your password) | Yes: it only contains scrambled data |
| `decrypted/` | Nothing on disk; while unlocked, a readable view of `encrypted/` | No: keep it out of synced folders |

## 2. Create and use an encrypted folder

```bash
sudo apt install gocryptfs
mkdir encrypted decrypted
gocryptfs --init encrypted               # once: choose the password
gocryptfs encrypted decrypted            # mount: asks for the password
# work with the files in decrypted/
fusermount3 -u decrypted                 # unmount when done
```

- `--init` prints a **master key**. Keep it somewhere safe: with it you can still unlock the folder if you forget the password or `gocryptfs.conf` gets damaged.
- Don't delete `encrypted/gocryptfs.conf`. Without it and without the printed master key, nobody can decrypt the files, including you.
