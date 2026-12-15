---
title: "VI-C-02 gocryptfs 加密文件夹"
unlisted: true
permalink: notes/linux_handbook/linux_encrypted_folder_gocryptfs_zh
---

[[linux-encrypted-folder-gocryptfs_en|VI-C-02 English]] · [[security/file-encryption/index|VI-C 文件加密]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

**gocryptfs** 把重要文件放在一个加密的文件夹里，只有在解锁（**挂载**，mount）期间，才在第二个文件夹里显示能读的内容。可以把它想成一个带窗户的保险箱：保险箱是磁盘上存的东西，窗户只在你打开它时才看得见里面。它一个文件一个文件地加密，所以加密的文件夹可以像普通文件夹一样备份。要为别人加密单个文件或一条消息，用 [[gpg-encryption-and-signing_zh|VI-C-01 GPG]]。

## 1. 工作原理

```mermaid
flowchart LR
  E["encrypted/<br/>加密后的文件 + gocryptfs.conf"] -->|"gocryptfs encrypted decrypted<br/>（输入密码）"| D["decrypted/<br/>同一批文件的明文视图"]
  D -->|"fusermount3 -u decrypted"| X["decrypted/ 重新变空"]
```

| 文件夹 | 装着什么 | 能备份或同步吗？ |
|---|---|---|
| `encrypted/` | 加密后的文件和 `gocryptfs.conf`（主密钥，用你的密码锁着） | 能：里面只有打乱的数据 |
| `decrypted/` | 磁盘上什么都没有；解锁期间是 `encrypted/` 能读的样子 | 不要：别放进同步文件夹 |

## 2. 创建和使用加密文件夹

```bash
sudo apt install gocryptfs
mkdir encrypted decrypted
gocryptfs --init encrypted               # 只需一次：设置密码
gocryptfs encrypted decrypted            # 挂载：要求输入密码
# 在 decrypted/ 中处理文件
fusermount3 -u decrypted                 # 用完后卸载
```

- `--init` 会打印一个**主密钥**（master key）。把它放在安全的地方：忘了密码或 `gocryptfs.conf` 坏了，你仍然能用它解锁文件夹。
- 别删 `encrypted/gocryptfs.conf`。没有它，又没有打印出来的主密钥，谁也解不开这些文件，包括你自己。
