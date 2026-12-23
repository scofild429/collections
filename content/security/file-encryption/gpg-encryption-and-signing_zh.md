---
title: "VI-C-01 GPG 加密与签名"
unlisted: true
permalink: notes/linux_handbook/gpg_encryption_and_signing_zh
---

[[gpg-encryption-and-signing_en|VI-C-01 English]] · [[security/file-encryption/index|VI-C 文件加密]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

**GnuPG**（GPG）能把一个文件锁起来，只让你选定的人打开；也能给文件“签名”，让别人检查它确实来自你、没被改过。

这一篇列出管理密钥、加密和解密文件、制作和检查签名的命令，还有在 Emacs 里做同样事情的两个命令。TLS 证书是另一套公钥体系，见 [[linux-tls-certificates-in-practice_zh|VI-B-02 TLS 证书实践]]。要让整个文件夹保持加密，用 [[linux-encrypted-folder-gocryptfs_zh|VI-C-02 gocryptfs]]。`gpg -e` 在背后做了什么（先用一把随机密钥锁住文件，再为每个接收方分别锁住这把密钥），见[[cryptography-fundamentals_zh#6.2 混合加密|VI-A-02 密码学基础第 6.2 节]]。

```mermaid
flowchart LR
  K["1. 密钥：<br/>创建、列出、导出、导入"] --> E["2. 加密 / 解密"]
  K --> S["3. 签名 / 验证"]
```

## 1. 管理密钥

| 操作 | 命令 |
|---|---|
| 创建密钥对 | `gpg --full-generate-key` |
| 列出公钥 / 私钥 | `gpg --list-keys` / `gpg --list-secret-keys` |
| 导出公钥 | `gpg --armor --export KEYID > pub.asc` |
| 导入密钥 | `gpg --import key.asc` |

## 2. 加密与解密

| 操作 | 命令 |
|---|---|
| 为某人加密 | `gpg -r RECIPIENT -e file` → `file.gpg` |
| 用密码加密 | `gpg -c file` |
| 解密 | `gpg -d file.gpg > file` |
| 在 Emacs 中加密 / 解密 | `M-x epa-encrypt-file` / `M-x epa-decrypt-file` |

## 3. 签名与验证

| 操作 | 命令 |
|---|---|
| 签名（分离式） | `gpg --detach-sign file` → `file.sig` |
| 验证 | `gpg --verify file.sig file` |
