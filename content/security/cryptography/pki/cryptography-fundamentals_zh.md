---
title: "VI.A.02 密码学基础：加密、哈希、MAC 与数字签名"
unlisted: true
permalink: infra/cryptography_and_certificates/cryptography_fundamentals_zh
---

[[cryptography-fundamentals_en|VI.A.02 English]] · [[security/cryptography/pki/index|VI.A.00 公钥基础设施]] · [[identity-and-pki-overview_zh|VI.A.01 身份与 PKI 总览]]

后面的每一篇笔记（证书、TLS、SSH、FreeIPA、OIDC 令牌）都由同样几种基本构件组合而成。本篇解释这些构件，以及每一种能保证什么、不能保证什么。公钥如何与名字绑定，是下一步的内容：[[pki-and-x509-certificates_zh|VI.A.04 PKI 与 X.509 证书]]。全部笔记的地图见[[identity-and-pki-overview_zh|VI.A.01 总览]]。

下面海报的面板 ① 和 ② 画的就是本篇内容，其余面板分属 TLS、S/MIME 和 SSH 笔记。

![VI.A.03 非对称密码学、证书、S/MIME 与 SSH：A3 海报（英文）。面板 ① 基础概念，面板 ② 加密与签名](cryptography_ssh_workflow_a3.svg)

## 1. 不同的问题，不同的机制

密码学提供的是几种**相互独立**的安全属性。大多数错误都源于以为其中一种属性自动包含另一种。

| 属性 | 回答的问题 | 典型机制 |
|---|---|---|
| 机密性 | 谁能读到？ | 加密：数据用对称 AEAD；用公钥或 KEM 传递密钥 |
| 完整性 | 内容被改过吗？ | MAC、AEAD 认证标签、数字签名 |
| 身份认证 | 是谁产生的？我在和谁通信？ | MAC（共享密钥）、数字签名、挑战-应答、证书 |
| 不可否认性 | 产生者事后能否向第三方否认？ | 数字签名，加上可信的“密钥—人”绑定，再加上密钥保管。**不是** MAC：双方都持有 MAC 密钥 |
| 授权 | 这个已认证的身份可以做什么？ | 访问策略、文件权限、`authorized_keys`、sudo 规则 |
| 信任 | 凭什么相信这个公钥属于对方？ | CA 信任锚、核对过的指纹、预先配置的密钥、SSH CA |

协议中还会出现另外两个属性：

- **新鲜性**：这是不是旧消息的重放？由 nonce、时间戳和会话绑定提供。
- **前向保密**：长期密钥被盗后，过去的会话会不会暴露？临时密钥协商（第 5 节）可以防止。

## 2. 对称加密与 AEAD

双方使用同一个秘密密钥 `K`。拥有 `K` 的人既能加密也能解密。

```text
Alice                                           Bob
明文 ──► AEAD-Encrypt(K, nonce, aad) ──► 密文 + 标签 ──► AEAD-Decrypt(K, nonce, aad) ──► 明文
                                                          （标签不对则拒绝）
```

**AES-GCM** 和 **ChaCha20-Poly1305** 属于*带关联数据的认证加密*（AEAD）：一次运算同时提供机密性和完整性。密文、标签或关联数据中哪怕改动一位，解密都会失败。

- 对称密码速度快，适合大量数据。它的难题是**如何把 `K` 安全地送到双方手里**，这正是非对称密码要解决的（第 5、6 节）。
- **同一个密钥绝不能重复使用 nonce。** nonce 重复会泄露两段明文的异或，对 GCM 还会导致标签可被伪造。TLS 和 SSH 因此用计数器派生 nonce。
- 128 位密钥目前足够；256 位密钥对量子搜索（Grover 算法）留有充分余量。

## 3. 消息认证码（MAC）

MAC 是**带密钥**的校验值：`tag = MAC(K, message)`。例如 HMAC-SHA-256，以及 AEAD 内部的 Poly1305 或 GHASH 标签。只有持有 `K` 的人才能生成或校验标签，所以 MAC 在**密钥持有者之间**提供完整性和身份认证。

MAC **不提供不可否认性**：接收方自己也能算出同样的标签，第三方无法判断是两人中的哪一个生成的。数字签名（第 8 节）解决了这个问题。

## 4. 非对称（公钥）密码

一个密钥对包含两个在数学上相关的密钥：

- **私钥**：保密，始终由所有者控制（最好放在令牌、TPM 或 HSM 中）。
- **公钥**：可以自由分发。别人用它**验证**签名，或**加密 / 封装**，取决于算法。

从私钥推出公钥很容易；反过来必须在计算上不可行。

| 算法 | 用途 | 说明 |
|---|---|---|
| RSA | 密钥传输（**RSA-OAEP**）和签名（**RSA-PSS**，或旧式 PKCS#1 v1.5） | 长期密钥至少 3072 位。绝不使用“教科书式” RSA。避免 PKCS#1 v1.5 *加密*（Bleichenbacher 填充预言攻击） |
| Ed25519 | 仅签名（EdDSA） | SSH 密钥的默认选择。签名是确定性的，不会因每次签名的随机数出问题 |
| ECDSA（P-256/P-384） | 仅签名 | 每次签名都需要高质量随机数 |
| X25519、ECDH（P-256） | 仅密钥协商 | 临时使用可提供前向保密 |
| ML-KEM（FIPS 203） | 密钥封装，后量子 | OpenSSH 10 和 TLS 中与 X25519 组合使用 |
| ML-DSA（FIPS 204）、SLH-DSA（FIPS 205） | 后量子签名 | OpenSSL 3.5 已支持；在 SSH 和 S/MIME 中尚不常见 |
| AES | **对称**加密 | 不是公钥/私钥算法 |

**并非每种非对称密钥都能做所有事。** Ed25519 和 ECDSA 不能加密，X25519 和 ML-KEM 不能签名。而且“签名 = 用私钥加密”并不是现代签名的工作方式（第 8 节）。

## 5. 密钥协商与密钥封装

TLS 和 SSH 中所有“临时会话密钥”都来自这一机制。

```text
Diffie-Hellman 式密钥协商（如 X25519）

Alice：随机数 a，发送 A = a·G   ─────────────►
                                ◄─────────────  Bob：随机数 b，发送 B = b·G
Alice 计算 a·B  ══════════  相同的共享秘密  ══════════  Bob 计算 b·A
        └───────── KDF(共享秘密, 握手记录) ─► 对称会话密钥 ─┘
```

```text
KEM 方式（如 ML-KEM-768）

Alice：生成 (ek, dk)，发送 ek ─────────────►
                              ◄─────────────  Bob：(密文 c, 秘密 s) = Encaps(ek)
Alice：s = Decaps(dk, c)       双方都得到 s ─► KDF ─► 会话密钥
```

- **前向保密**：会话结束后丢弃临时值，日后即使长期密钥被盗，也无法还原过去的会话密钥。
- **单靠密钥协商不能认证任何人。** 主动攻击者可以分别与 Alice 和 Bob 各做一次交换（中间人攻击）。协议的对策是让服务器用客户端已经信任的长期密钥**对交换记录签名**：TLS 证书密钥（[[tls-handshake-and-verification_zh|VI.B.01 TLS]]）或 SSH 主机密钥（[[ssh-host-and-user-keys_zh|VI.D.01 SSH]]）。
- **混合后量子**交换同时运行 X25519 和 ML-KEM，并合并两个秘密。只要*任一*算法安全，会话就安全。

## 6. 用公钥加密

Alice 想给 Bob 发一条保密消息。

```text
Bob 的公钥  ─── 真实副本（证书、核对过的指纹）───►  Alice

Alice                                                Bob
消息 ──► 用 Bob 的公钥加密 ──────────────────────►  用 Bob 的私钥解密 ──► 消息
```

- Alice 需要一份**真实的** Bob 公钥，这正是证书的用途。Bob 的私钥哪里也不去。
- 这只提供**机密性**，并不能证明消息来自 Alice：任何拥有 Bob 公钥的人都能给 Bob 加密。

### 6.1 为什么从不直接用公钥加密消息本身

RSA 只能加密小于“模长减去填充”的数据。RSA-3072 配合 OAEP-SHA-256 时上限是 `384 − 2·32 − 2 = 318` 字节：318 字节可以加密，319 字节会报 *data too large for key size*。公钥运算还比 AES 慢几个数量级。因此公钥只用来保护一个随机的对称密钥，这就是**混合加密**。

### 6.2 混合加密

```text
发送方：
  1. 生成随机的内容加密密钥 K（如 256 位 AES 密钥）。
  2. 用 K 以 AEAD（AES-GCM）加密消息；旧式 S/MIME 用 AES-CBC。
  3. 为每个接收方保护 K：
       - 密钥传输：RSA-OAEP(接收方公钥, K)                              （使用 RSA 证书的 S/MIME）
       - 密钥协商：ECDH(发送方临时密钥, 接收方密钥) → KEK → 包装 K        （使用 EC 证书的 S/MIME）
       - KEM：     Encaps(接收方公钥) → 秘密 → 包装 K                    （后量子）
  4. 发送：[每个接收方各一份受保护的 K] + [加密后的消息]。

接收方：
  1. 用自己的私钥取回 K。
  2. 用 K 解密并校验消息。
```

S/MIME 和 OpenPGP 消息正是这种结构。加密给多个接收方（包括自己），只是多加几份“受保护的 K”（见 [[smime-email-encryption_zh|VI.A.06 S/MIME]]）。日常使用的 OpenPGP 命令见 [[gpg-encryption-and-signing_zh|VI.C.01 GPG 加密与签名]]。

### 6.3 交互式协议改用临时密钥协商

TLS 1.3 彻底取消了 RSA 密钥传输：每次完整握手都使用 (EC)DHE 或混合 KEM（仅凭预共享密钥的会话恢复 `psk_ke` 是唯一例外）。OpenSSH 的所有密钥交换方法都基于 DH、ECDH 或 KEM。在这些协议中，长期密钥**只负责签名**，从不加密会话密钥。所以 TLS 和 SSH 有前向保密，而 S/MIME 这类存储型消息加密没有。

## 7. 密码学哈希函数

哈希把任意长度的输入映射为固定长度的摘要，例如 `消息 → SHA-256 → 256 位摘要`。安全的哈希需要具备：

- **抗原像**：给定摘要，找不到能产生它的输入。
- **抗第二原像**：给定一个输入，找不到另一个摘要相同的输入。
- **抗碰撞**：找不到任意两个摘要相同的输入。签名依赖这一点。

MD5 和 SHA-1 的**抗碰撞性已被攻破**（自 2017 年起已有实用的 SHA-1 碰撞），不得用于签名或证书。请使用 SHA-256/384/512 或 SHA-3。

哈希不是加密，无法“解密”。单独的哈希**认证不了任何东西**：攻击者改了消息，重新算一遍哈希即可。只有当摘要本身经由可信渠道获得时（例如从服务器控制台读出的指纹，或随后被签名的摘要），哈希才能保护完整性。可猜测值（密码、电话号码）的哈希也不是秘密，可以被暴力破解。密码需要专门的慢函数，如 Argon2id、scrypt 或 bcrypt。

## 8. 数字签名

```text
Alice（签名者）                                  Bob（验证者）
消息 M                                           收到 M + 签名 S
   │                                                   │
Sign(Alice 私钥, M) ──► S ─────────────────────►  Verify(Alice 公钥, M, S) ──► 有效 / 无效
```

- 签名方案在内部对 `M` 做哈希（RSA-PSS 和 ECDSA 先哈希；Ed25519 的哈希是其构造的一部分），并把结果与私钥绑定。
- 验证**有效**说明 `M` 未被修改，且是由与*这个*公钥配对的私钥持有者签的。
- 这个公钥是否真的属于 **Alice**，是另一个问题，由信任来回答：证书、核对过的指纹或预先配置的密钥。
- 签名**不会**让消息保密。“签名 = 用私钥加密”只大致适用于原始 RSA；PSS、ECDSA 和 EdDSA 都有各自的签名和验证算法。

### 8.1 有效签名不能证明什么

- **新鲜性。** 旧的签名消息可以被重放。协议会加入 nonce、时间戳或会话绑定：TLS 对握手记录签名，SSH 用户认证对会话标识签名。
- **预定接收方。** 签名消息可以被转发，转发后照样验证通过。在*先签名后加密*时，Bob 可以解密 Alice 的消息，再加密给 Carol，而签名仍然有效（“暗中转发”）。如果接收方很重要，就把它写进被签名的内容里。
- **某个人认可了它。** 签名只证明*密钥*签过。把密钥与人联系起来的是密钥保管（口令、令牌、HSM）和证书策略。

## 9. 加密、签名与 MAC 对比

| 操作 | 发送方使用 | 接收方使用 | 提供 |
|---|---|---|---|
| 公钥加密 / KEM | 接收方**公钥** | 接收方**私钥** | 机密性 |
| 数字签名 | 发送方**私钥** | 发送方**公钥** | 完整性、来源认证、不可否认性（需配合信任） |
| MAC | 共享密钥 | 同一共享密钥 | 仅在密钥持有者之间提供完整性和认证 |
| 签名并加密 | 发送方私钥 + 接收方公钥 | 接收方私钥 + 发送方公钥 | 两者兼有（注意第 8.1 节） |

**记住：加密是*为*接收方做的（用对方的公钥）；签名是*以*自己的身份做的（用自己的私钥）。**

## 10. 用 OpenSSL 动手试一试

请在临时目录中操作，不要使用生产环境的密钥路径。`umask 077` 让新文件从创建起就是私有的。

```bash
umask 077
openssl genpkey -algorithm RSA -aes-256-cbc \
  -pkeyopt rsa_keygen_bits:3072 -out private.pem       # 会提示输入口令
openssl pkey -in private.pem -pubout -out public.pem

printf 'Hello from Alice\n' > message.txt

# RSA PKCS#1 v1.5 签名（OpenSSL 对 RSA 的默认方式）
openssl dgst -sha256 -sign private.pem -out signature.bin message.txt
openssl dgst -sha256 -verify public.pem -signature signature.bin message.txt
#   -> Verified OK      （修改 message.txt 后："Verification failure"，退出码 1）

# 现代的 RSA-PSS 签名
openssl dgst -sha256 -sign private.pem -sigopt rsa_padding_mode:pss \
  -sigopt rsa_pss_saltlen:-1 -out sig-pss.bin message.txt
openssl dgst -sha256 -verify public.pem -sigopt rsa_padding_mode:pss \
  -signature sig-pss.bin message.txt                    # -> Verified OK
```

Ed25519 在内部做哈希，所以对 Ed25519 密钥使用 `openssl dgst -sha256 -sign` 会**失败**（"Explicit digest not allowed with EdDSA operations"）。应改用 `pkeyutl -rawin`：

```bash
openssl genpkey -algorithm ED25519 -out ed.pem
openssl pkey -in ed.pem -pubout -out ed.pub.pem
openssl pkeyutl -sign   -inkey ed.pem -rawin -in message.txt -out ed.sig
openssl pkeyutl -verify -pubin -inkey ed.pub.pem -rawin -in message.txt -sigfile ed.sig
#   -> Signature Verified Successfully
```

要观察第 6.1 节的 RSA 长度上限，可对 318 字节的文件（成功）和 319 字节的文件（失败）运行 `openssl pkeyutl -encrypt -pubin -inkey public.pem -pkeyopt rsa_padding_mode:oaep -pkeyopt rsa_oaep_md:sha256`。

## 11. 算法选择与后量子迁移

截至 2026 年末的状况：

- 优先使用 **Ed25519**（或 ECDSA P-256）和配合 PSS/OAEP 的 **RSA ≥ 3072**；**AES-GCM** 或 **ChaCha20-Poly1305**；**SHA-256** 或更强。MD5 和 SHA-1 证书不可接受。
- **会话密钥交换默认已是混合后量子**：OpenSSH 10 使用 `mlkem768x25519-sha256`，OpenSSL 3.5 的 TLS 使用 `X25519MLKEM768`。两者都要保持更新。
- **签名**（主机密钥、用户密钥、证书）仍是经典算法。这不那么紧迫，因为伪造签名需要*在连接发生时*就拥有量子计算机。
- **存储的密文才是暴露面**（“先收集，后解密”）：今天用 RSA 或 ECDH 密钥传输加密的 S/MIME 邮件，一旦出现大型量子计算机就可能被解密。
- NIST IR 8547 计划在 2030 年后弃用、2035 年后禁止易受量子攻击的公钥算法（RSA、ECDSA、EdDSA、(EC)DH），混合方案仍然允许。
- **端点是极限。** 被攻陷的客户端或服务器能看到明文，也能使用已加载的密钥。密码学只在其威胁模型范围内保护传输中和静态的数据。

## 12. 小结

```text
对称密钥（AEAD） = 对大量数据提供快速的机密性和完整性；绝不重复使用 nonce
MAC              = 持有同一共享密钥的双方之间的完整性/认证；无不可否认性
哈希             = 固定长度的指纹；只有摘要本身可信时才保护完整性
私钥             = 控制某个密码学身份的秘密凭证；永不离开所有者
公钥             = 与私钥配对，用于验证签名或加密/封装
密钥协商 / KEM   = 双方得出新的共享秘密；临时使用 → 前向保密
混合加密         = 数据用随机对称密钥加密，公钥只保护这个密钥
数字签名         = 证明某个密钥签过某份数据（不证明新鲜性，不证明接收方）
```

下一步：公钥如何与名字绑定，见 [[pki-and-x509-certificates_zh|VI.A.04 PKI 与 X.509 证书]]。
