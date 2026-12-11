---
title: "GPG 加密与签名"
unlisted: true
---

# GPG 加密与签名

English version: [[GPG_Encryption_and_Signing_EN]] · 总览：[[Linux_Handbook_Overview_ZH|Linux 手册]]

用 GnuPG 管理密钥、加密和解密文件、制作和检查签名的命令，包括在 Emacs 中完成同样工作的两个命令。TLS 证书是另一套公钥体系，见 [[Linux_TLS_Certificates_in_Practice_ZH|TLS 证书实践]]。要让整个文件夹保持加密，用 [[Linux_Encrypted_Folder_gocryptfs_ZH|gocryptfs]]。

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
