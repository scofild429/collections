---
title: "VI.A.06 S/MIME：用证书签名和加密电子邮件"
unlisted: true
permalink: infra/cryptography_and_certificates/smime_email_encryption_zh
---

[[smime-email-encryption_en|VI.A.06 English]] · [[security/cryptography/pki/index|VI.A.00 公钥基础设施]] · [[identity-and-pki-overview_zh|VI.A.01 身份与 PKI 总览]]

S/MIME 把[[cryptography-fundamentals_zh|VI.A.02 密码学基础]]中的构件（签名和混合加密）以及 [[pki-and-x509-certificates_zh|VI.A.04 X.509 证书]]用于存储的电子邮件。本篇解释签名与加密、哪些信息仍然可见、如何用 `openssl cms` 动手测试，以及如何在 Thunderbird 中配置大学邮件证书。与 TLS 和 SSH 不同，S/MIME 保护的是*静态存储*的消息，这也是它没有前向保密的原因。

![VI.A.03 海报面板 ⑤：S/MIME 签名、加密与 Thunderbird 配置（英文）](cryptography_ssh_workflow_a3.svg)

## 1. S/MIME 是什么

S/MIME（RFC 8551）把 MIME 邮件封装在 **CMS** 结构（RFC 5652）中：签名用 `SignedData`，加密用 `EnvelopedData` 或 `AuthEnvelopedData`。它是**邮件客户端之间的端到端**保护；邮件服务器只存储和转发不透明的数据块。

用于 S/MIME 的证书在 SAN `rfc822Name` 中带有邮箱地址，EKU 为 `emailProtection`。

## 2. 签名

```text
Alice：消息 ──► 用 Alice 的私钥签名 ──► multipart/signed（正文 + 含 Alice 证书链的 smime.p7s）──► Bob
Bob：  用 Alice 证书中的公钥验证签名
       → 验证到受信任 CA 的证书链，用途 = emailProtection
       → 检查证书中的邮件地址与 From: 地址一致
```

- Alice 需要自己的证书**和**对应私钥。Bob 验证时**不需要**自己的任何密钥。
- 常用的是**分离式**格式（`multipart/signed` 加 `smime.p7s`），不支持 S/MIME 的客户端仍能显示正文。不透明格式（`application/pkcs7-mime; smime-type=signed-data`）则会让这些客户端看不到正文。
- 签名邮件**没有加密**。由于签名中带有 Alice 的证书，签名邮件通常也是 Bob **获得 Alice 证书**的途径。

## 3. 加密

```text
Alice 获取 Bob 的加密证书（来自他的签名邮件、目录服务或 LDAP）→ 验证它
Alice：随机 K → 用 K 加密消息（AES-GCM 或 AES-CBC）
       → 用 Bob 的公钥保护 K，同时也用 Alice 自己的公钥保护 K（已发送邮件的副本）
Bob：  用 Bob 的私钥取回 K → 解密
```

这正是[[cryptography-fundamentals_zh#6.2 混合加密|VI.A.02 密码学基础]]中的混合加密。

- Alice 需要 Bob **有效、受信任、且密钥可用于加密的证书**：RSA 需要 `keyEncipherment`，EC 需要 `keyAgreement`。有些 CA 会分别签发签名证书和加密证书。
- Thunderbird 会为 **Alice 自己的证书**也加一份“受保护的 K”，这样她能阅读“已发送”文件夹。
- **保留所有旧的解密密钥。** 存储的邮件始终按收到时有效的密钥加密。续期证书后删掉旧私钥，那些邮件就永远打不开了。
- **没有前向保密。** 日后拿到 Bob 私钥的人，可以解密所有曾加密给这个密钥的存储邮件。今天录下邮件、等待未来量子计算机解密的攻击者（“先收集，后解密”）同样如此：RSA 和 ECDH 密钥传输都易受量子攻击。

## 4. 同时签名和加密，以及哪些信息仍然可见

- 客户端通常**先签名，再加密**签好名的消息，这样签名（以及签名者身份）就藏在加密内容里。注意暗中转发问题（见[[cryptography-fundamentals_zh#8.1 有效签名不能证明什么|VI.A.02 签名不能证明什么]]）。
- **即使是加密的 S/MIME 邮件，以下内容仍然可见**：`From`、`To`、`Cc`、`Date`、**`Subject`**（经典 S/MIME）、大小以及服务器路由头。有些客户端实现了*头部保护*（真实主题放在里面，外面显示占位符），但不要依赖它。
- **EFAIL（2018）**利用 CBC 模式 `EnvelopedData` 的可延展性，通过 HTML 内容窃取明文。缓解措施：使用 AEAD（以 AES-GCM 实现的 `AuthEnvelopedData`，RFC 5083/5084，S/MIME 4.0 推荐），并且不在邮件中加载远程内容。各客户端对 `AuthEnvelopedData` 的支持程度不一。

## 5. 用 `openssl cms` 动手测试

```bash
# Alice 签名（分离式 multipart/signed，包含中间证书）
openssl cms -sign -signer alice.pem -inkey alice.key -certfile chain.pem \
  -in mail.txt -out signed.eml
# Bob 针对受信任根证书、按 S/MIME 签名用途验证
openssl cms -verify -CAfile root.pem -purpose smimesign -in signed.eml -out /dev/null
#   -> CMS Verification successful

# Alice 用 AES-256-GCM（AuthEnvelopedData）把签名邮件加密给 Bob 和她自己
openssl cms -encrypt -aes-256-gcm -in signed.eml -out enc.eml bob.pem alice.pem
#   Content-Type: application/pkcs7-mime; smime-type=authEnveloped-data
# 可选：用 OAEP 代替默认的 PKCS#1 v1.5 RSA 密钥传输
#   加上：-recip bob.pem -keyopt rsa_padding_mode:oaep

# Bob 用自己的私钥解密，再验证 Alice 的内层签名
openssl cms -decrypt -recip bob.pem -inkey bob.key -in enc.eml -out dec.eml
openssl cms -verify -CAfile root.pem -in dec.eml
# Alice 也能用 alice.key 解密自己已发送的副本
```

`openssl cms -cmsout -print -in enc.eml` 会显示**两个** `KeyTransRecipientInfo` 条目（Bob 和 Alice）和一个 `aes-256-gcm` 内容加密：混合加密结构一目了然。

## 6. 在 Thunderbird 中使用大学邮件证书

大学提供了证书、私钥、证书链、“证书 + 证书链”合并文件以及一个 `.p12`。既然提供方把私钥交给了你，私钥就是提供方生成的（[[pki-and-x509-certificates_zh#4. CSR，以及由谁生成密钥|VI.A.04 这意味着什么]]）。

**1. 导入前先检查材料。**

```bash
openssl pkey -in private-key.pem -pubout | openssl sha256      # 必须与下一行相同 ↓
openssl x509 -in certificate.pem -noout -pubkey | openssl sha256
openssl x509 -in certificate.pem -noout -subject -ext subjectAltName,extendedKeyUsage -dates
#   应看到：email:<你的大学邮箱>、E-mail Protection、未来的 notAfter
```

**2. 使用提供的 `.p12`，或用 PEM 文件自己生成一个。**

```bash
umask 077
openssl pkcs12 -export -name "University S/MIME" \
  -inkey private-key.pem -in certificate.pem -certfile chain.pem \
  -out university-email.p12            # 会提示设置一个强导出口令
```

OpenSSL 3 生成的是 PBKDF2 + AES-256-CBC 加密、SHA-256 MAC 的文件，当前版本的 Thunderbird 可以导入。只有*旧的*导入程序拒绝时才加 `-legacy`。

**3. Thunderbird**（不同版本菜单名称略有差异）：

1. ≡ → **设置 → 隐私与安全 → 证书 → 管理证书**。也可以从账户设置 → 端到端加密 → **管理 S/MIME 证书**打开同一个对话框。
2. **您的证书 → 导入…** → 选择 `.p12` → 输入口令。
3. 如果签发 CA 尚未受信任（Thunderbird 不列出你的证书，或显示为无效），在**证书颁发机构**选项卡导入根证书和中间证书，并勾选信任其**标识电子邮件用户**。只有 Thunderbird 认为有效的证书才能被选中。
4. **账户设置 →（你的大学账户）→ 端到端加密 → S/MIME**：为**数字签名**和**加密**选择个人证书（如果密钥用法允许，两者可用同一张证书）。
5. 可选：默认签名。撰写邮件时使用工具栏的安全 / 加密选项；如果同时配置了 OpenPGP，请选择 S/MIME。
6. **测试**：给使用支持 S/MIME 客户端的同事发一封*签名*邮件，确认签名显示有效，再请对方*签名*回复。这样你们都持有了对方的证书（证书管理器 → **个人**），可以互发*加密*邮件。

**关于 Gmail。** S/MIME 由客户端完成，而不是由邮件服务商完成：

- Thunderbird 可以在**任何** IMAP/SMTP 账户上签名和加密，包括 Gmail。
- 大学证书绑定的是你的**大学邮箱地址**。用它给*从* Gmail 地址发出的邮件签名，接收方会看到地址不匹配的警告；请在大学身份下使用。
- 只有 Gmail 的**网页界面**（托管 S/MIME）取决于账户类型：仅部分 Google Workspace 版本提供，且需管理员启用。个人 Gmail 网页版无法验证或解密 S/MIME。
- 因此，有意义的端到端测试需要**两个支持 S/MIME 的客户端**，各自持有与发件地址匹配的证书。

## 7. S/MIME 与传输层、域级机制的比较

| 机制 | 保护什么 | 不保护什么 |
|---|---|---|
| 基于 TLS 的 SMTP/IMAP（STARTTLS、隐式 TLS） | 分别保护每一跳网络传输 | 服务器上的内容；你无法控制的跳。除非强制 MTA-STS 或 DANE，机会式 STARTTLS 可被降级 |
| DKIM / SPF / DMARC | **发信域**的服务器签署或发送了邮件 | 不是端到端；不涉及具体发件人；无机密性 |
| S/MIME 签名 | 内容完整性，以及**具体密钥持有者**的来源认证（借助证书信任） | 机密性；经典 S/MIME 不保护主题和其他头部 |
| S/MIME 加密 | 正文和附件，只有预定的密钥持有者能读 | 发件人、收件人、日期、**主题**（经典）、大小、路由；前向保密 |

一旦明文出现在被攻陷的端点上，以上机制全部失效。
