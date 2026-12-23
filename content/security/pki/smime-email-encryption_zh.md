---
title: "VI-A-06 用 S/MIME 保护电子邮件"
unlisted: true
permalink: infra/cryptography_and_certificates/smime_email_encryption_zh
---

[[smime-email-encryption_en|VI-A-06 English]] · [[security/pki/index|VI-A 密码学与 PKI]] · [[identity-and-pki-overview_zh|VI-A-01 身份与 PKI 总览]]

S/MIME 把[[cryptography-fundamentals_zh|VI-A-02 密码学基础]]里的基本构件（签名和混合加密）以及 [[pki-and-x509-certificates_zh|VI-A-04 X.509 证书]]用到电子邮件上。**S/MIME** 让你给邮件签名（这样读者能检查它确实来自你、没被改过），也能给它加密（这样只有指定的读者能打开）。

这一篇讲签名和加密、哪些信息始终可见、用 `openssl cms` 动手试一试，以及在 Thunderbird 里设置大学邮件证书。和 TLS、SSH 不同，S/MIME 保护的是*存储中*的消息，而不只是传输途中的消息，这也是它没有前向保密的原因。

![VI-A-03 海报面板 ③：S/MIME 签名、加密与 Thunderbird 配置（英文）](cryptography_ssh_workflow_a3.svg)

## 1. S/MIME 是什么

S/MIME（RFC 8551）把邮件包在 **CMS** 结构（RFC 5652）里：签名用 `SignedData`，加密用 `EnvelopedData` 或 `AuthEnvelopedData`。它在**邮件程序之间端到端**地起作用；邮件服务器只负责存放和转交自己读不了的密封包裹。

S/MIME 用的证书在 SAN 的 `rfc822Name` 字段里写着邮箱地址，用途标签（EKU）是 `emailProtection`。

## 2. 签名

```text
Alice：消息 ──► 用 Alice 的私钥签名 ──► multipart/signed（正文 + 含 Alice 证书链的 smime.p7s）──► Bob
Bob：  用 Alice 证书中的公钥验证签名
       → 验证到受信任 CA 的证书链，用途 = emailProtection
       → 检查证书中的邮件地址与 From: 地址一致
```

- Alice 需要她的证书**和**对应的私钥。Bob 检查签名时**不需要**自己的任何密钥。
- 常用的格式是**分离式**（detached，`multipart/signed` 加 `smime.p7s`），所以不支持 S/MIME 的邮件程序照样能显示正文。密封式（`application/pkcs7-mime; smime-type=signed-data`）会让它们看不到正文。
- 签了名的邮件**没有加密**。因为签名里带着 Alice 的证书，签名邮件通常也是 Bob **拿到 Alice 证书**的途径。

## 3. 加密

```text
Alice 获取 Bob 的加密证书（来自他的签名邮件、目录服务或 LDAP）→ 验证它
Alice：随机 K → 用 K 加密消息（AES-GCM 或 AES-CBC）
       → 用 Bob 的公钥保护 K，同时也用 Alice 自己的公钥保护 K（已发送邮件的副本）
Bob：  用 Bob 的私钥取回 K → 解密
```

这正是[[cryptography-fundamentals_zh#6.2 混合加密|VI-A-02 密码学基础]]里的混合加密。

- Alice 需要 Bob 的一张**有效、受信任、而且密钥允许加密的证书**：RSA 要 `keyEncipherment`，EC 要 `keyAgreement`。有些 CA 会分别签发签名用和加密用的证书。
- Thunderbird 会给 **Alice 自己的证书**也加一份“锁好的 K”，这样她能读自己的“已发送”文件夹。
- **每一把旧的解密密钥都要留着。**存储的邮件始终用它到达时所用的那把密钥锁着。续期证书后删掉旧私钥，那些邮件就永远打不开了。
- **没有前向保密。**以后拿到 Bob 私钥的人，能打开所有用这把密钥加密并存储下来的邮件。今天把邮件录下来、指望将来用量子计算机破解的攻击者（“先收集，后解密”）也一样：这里用的 RSA 和 ECDH 方法都能被量子计算机破解。

## 4. 同时签名和加密，以及哪些信息仍然可见

- 邮件程序通常**先签名，再把签好名的消息加密**，这样签名（以及是谁签的）就藏在加密里面。小心有人悄悄把你签了名的邮件转给别人（[[cryptography-fundamentals_zh#8.1 有效签名不能证明什么|VI-A-02 签名不能证明什么]]）。
- **即使是加密的 S/MIME 邮件，以下信息仍然可见：**`From`、`To`、`Cc`、`Date`、**`Subject`**（经典 S/MIME 里）、大小，以及服务器写的路由行。有些邮件程序提供*头部保护*（真正的主题放在里面，外面放一个占位主题），但别指望它。
- **EFAIL（2018）**利用了 CBC 模式的 `EnvelopedData` 可以被人悄悄篡改这一点，通过 HTML 内容把解密后的正文泄露出去。防御办法：用同时能发现篡改的加密（AEAD：用 AES-GCM 的 `AuthEnvelopedData`，RFC 5083/5084，S/MIME 4.0 推荐），以及不在邮件里加载远程内容。各个邮件程序对 `AuthEnvelopedData` 的支持不一样。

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

`openssl cms -cmsout -print -in enc.eml` 会显示**两个** `KeyTransRecipientInfo` 条目（Bob 和 Alice）和一个 `aes-256-gcm` 内容加密：混合加密的结构一目了然。

## 6. 在 Thunderbird 中使用大学邮件证书

大学给了我一张证书、一把私钥、证书链、一个“证书加证书链”的合并文件，以及一个 `.p12`。既然提供方把私钥交了过来，私钥就是提供方生成的（影响见 [[pki-and-x509-certificates_zh#4. CSR，以及由谁生成密钥|VI-A-04 PKI 与证书 §4]]）。

### 6.1 导入前先检查材料

```bash
openssl pkey -in private-key.pem -pubout | openssl sha256      # 必须与下一行相同 ↓
openssl x509 -in certificate.pem -noout -pubkey | openssl sha256
openssl x509 -in certificate.pem -noout -subject -ext subjectAltName,extendedKeyUsage -dates
#   应看到：email:<你的大学邮箱>、E-mail Protection、未来的 notAfter
```

### 6.2 准备 `.p12` 文件

使用提供的 `.p12`，或者用 PEM 文件自己生成一个：

```bash
umask 077
openssl pkcs12 -export -name "University S/MIME" \
  -inkey private-key.pem -in certificate.pem -certfile chain.pem \
  -out university-email.p12            # 会提示设置一个强导出口令
```

OpenSSL 3 写出来的是 PBKDF2 加 AES-256-CBC、带 SHA-256 MAC 的文件，现在的 Thunderbird 能导入。只有*旧*程序无法识别这个文件时，才加 `-legacy`。

### 6.3 导入 Thunderbird

不同版本的菜单名字略有不同。

1. ≡ → **设置 → 隐私与安全 → 证书 → 管理证书**。也可以从账户设置 → 端到端加密 → **管理 S/MIME 证书**打开同一个对话框。
2. **您的证书 → 导入…** → 选择 `.p12` → 输入口令。
3. 如果签发它的 CA 还没被信任（Thunderbird 不列出你的证书，或者显示无效），就在**证书颁发机构**选项卡导入根证书和中间证书，并打开**标识电子邮件用户**这项信任。你只能选 Thunderbird 认为有效的证书。
4. **账户设置 →（你的大学账户）→ 端到端加密 → S/MIME**：为**数字签名**和**加密**选好个人证书（如果密钥用途两样都允许，就是同一张证书）。
5. 如果愿意，可以设置为默认签名。写邮件时用工具栏上的安全 / 加密选项；如果也设置了 OpenPGP，就选 S/MIME。
6. **测试：**给一位邮件程序支持 S/MIME 的同事发一封*签了名*的邮件，看签名是否显示有效，再请对方*签名*回复。这样你们就都有了对方的证书（证书管理器 → **个人**），可以互发*加密*邮件了。

### 6.4 Gmail 能用吗？

S/MIME 由你的邮件程序实现，而不是由邮件服务商实现：

- Thunderbird 可以在**任何** IMAP/SMTP 账户上签名和加密，包括 Gmail。
- 大学证书绑定的是你的**大学邮箱地址**。用它给*从* Gmail 地址发出的邮件签名，收件人会看到“地址不匹配”的警告；请只在大学邮箱地址下使用它。
- Gmail **网页版**能否使用 S/MIME（托管 S/MIME）要看账户类型：只有某些 Google Workspace 版本支持，而且要管理员打开。个人 Gmail 网页版既查不了也打不开 S/MIME 邮件。
- 所以真正的端到端测试需要**两个支持 S/MIME 的邮件程序**，各自有一张和发信地址匹配的证书。

## 7. S/MIME 与传输层、域级机制的比较

| 机制 | 保护什么 | 不保护什么 |
|---|---|---|
| 基于 TLS 的 SMTP/IMAP（STARTTLS、隐式 TLS） | 逐段保护服务器之间的每一段传输 | 存放在服务器上的内容；你控制不了的那几段传输。“有就用”的 STARTTLS 可以被攻击者去掉，除非强制 MTA-STS 或 DANE |
| DKIM / SPF / DMARC | 邮件确实由**发信域**的服务器签名或发出 | 不是端到端；不说明具体是哪个人发的；不提供任何保密 |
| S/MIME 签名 | 内容没被改过，而且来自**持有这把密钥的人**（靠证书信任） | 保密；经典 S/MIME 不保护主题和其他头部 |
| S/MIME 加密 | 正文和附件，只有指定的密钥持有者能读 | 发件人、收件人、日期、**主题**（经典）、大小、路由；前向保密 |

如果任何一端的电脑被入侵，正文一旦在那里解密，这些机制全都帮不上忙。
