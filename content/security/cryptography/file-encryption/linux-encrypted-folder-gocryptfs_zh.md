---
title: "VI.C.02 用 gocryptfs 建立加密文件夹"
unlisted: true
permalink: notes/linux_handbook/linux_encrypted_folder_gocryptfs_zh
---

[[linux-encrypted-folder-gocryptfs_en|VI.C.02 English]] · [[security/cryptography/file-encryption/index|VI.C.00 文件加密]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

gocryptfs 把重要文件保存在一个加密目录中，只有在挂载期间，才会在第二个目录中显示解密后的内容。它逐个文件加密，所以加密目录可以像普通文件夹一样备份。为别人加密单个文件或消息要用 [[gpg-encryption-and-signing_zh|VI.C.01 GPG]]。

## 1. 工作原理

```mermaid
flowchart LR
  E["encrypted/<br/>加密后的文件 + gocryptfs.conf"] -->|"gocryptfs encrypted decrypted<br/>（输入密码）"| D["decrypted/<br/>同一批文件的明文视图"]
  D -->|"fusermount3 -u decrypted"| X["decrypted/ 重新变空"]
```

| 目录 | 内容 | 能否备份或同步？ |
|---|---|---|
| `encrypted/` | 加密后的文件和 `gocryptfs.conf`（用你的密码加密的主密钥） | 可以：里面只有密文 |
| `decrypted/` | 磁盘上没有内容；挂载期间显示 `encrypted/` 的解密视图 | 不要：不要放在同步文件夹中 |

## 2. 创建和使用加密文件夹

```bash
sudo apt install gocryptfs
mkdir encrypted decrypted
gocryptfs --init encrypted               # 只需一次：设置密码
gocryptfs encrypted decrypted            # 挂载：要求输入密码
# 在 decrypted/ 中处理文件
fusermount3 -u decrypted                 # 用完后卸载
```

- `--init` 会打印一个**主密钥**。把它保存在安全的地方：忘记密码或 `gocryptfs.conf` 损坏时，仍然可以用它挂载文件夹。
- 不要删除 `encrypted/gocryptfs.conf`。没有它，也没有打印出来的主密钥，文件就无法解密。
