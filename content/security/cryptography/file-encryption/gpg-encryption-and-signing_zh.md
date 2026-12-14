---
title: "VI.C.01 GPG 加密与签名"
unlisted: true
permalink: notes/linux_handbook/gpg_encryption_and_signing_zh
---

[[gpg-encryption-and-signing_en|VI.C.01 English]] · [[security/cryptography/file-encryption/index|VI.C.00 文件加密]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

用 GnuPG 管理密钥、加密和解密文件、制作和检查签名的命令，包括在 Emacs 中完成同样工作的两个命令。TLS 证书是另一套公钥体系，见 [[linux-tls-certificates-in-practice_zh|VI.B.02 TLS 证书实践]]。要让整个文件夹保持加密，用 [[linux-encrypted-folder-gocryptfs_zh|VI.C.02 gocryptfs]]。`gpg -e` 在底层做了什么，即用一个随机密钥加密文件、再为每个接收方保护这个密钥，见[[cryptography-fundamentals_zh#6.2 混合加密|VI.A.02 密码学基础第 6.2 节]]。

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
