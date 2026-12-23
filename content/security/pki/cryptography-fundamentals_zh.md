---
title: "VI-A-02 密码学基础"
unlisted: true
permalink: infra/cryptography_and_certificates/cryptography_fundamentals_zh
---

[[cryptography-fundamentals_en|VI-A-02 English]] · [[security/pki/index|VI-A 密码学与 PKI]] · [[identity-and-pki-overview_zh|VI-A-01 身份与 PKI 总览]]

后面的每一篇笔记（证书、TLS、SSH、FreeIPA、OIDC 令牌）都建立在同样几种基础工具上：给数据用的锁、封印和指纹。这一篇讲这几种工具，以及每一种能保证什么、不能保证什么。下一步是公钥怎样和一个名字绑在一起，见[[pki-and-x509-certificates_zh|VI-A-04 PKI 与 X.509 证书]]。全部笔记的地图见[[identity-and-pki-overview_zh|VI-A-01 总览]]。

下面海报的面板 ① 和 ② 画的就是这一篇。其余面板属于 S/MIME 和 SSH 那几篇。证书、TLS 握手和 SSH 登录另有一张海报：[VI-A-05 一张图看懂 PKI、TLS 与 SSH](pki_keys_signatures_certificates.svg)。

![VI-A-03 密码学、S/MIME 与 SSH 密钥：A3 海报（英文）。面板 ① 基础概念，面板 ② 加密与签名](cryptography_ssh_workflow_a3.svg)

## 1. 不同的问题，不同的机制

密码学给你几种**彼此独立**的保护。大多数错误都来自以为有了其中一种，就自动有了另一种。

| 保护 | 回答什么问题 | 常用工具 |
|---|---|---|
| 机密性（保密） | 谁能读到？ | 加密：数据用共享密钥的 AEAD；用公钥或 KEM 把这把密钥送过去 |
| 完整性（不被篡改） | 被改过吗？ | MAC、AEAD 标签、数字签名 |
| 身份认证（是谁） | 是谁做的，或者我在和谁通信？ | MAC（共享密钥）、数字签名、一问一答（挑战-应答）、证书 |
| 不可否认性（无法抵赖） | 作者事后能不能对别人否认？ | 数字签名，加上密钥和人之间可信的联系，再加上把密钥保管好。MAC **做不到**：双方都持有 MAC 密钥 |
| 授权（权限） | 这个检查过的身份可以做什么？ | 访问规则、文件权限、`authorized_keys`、sudo 规则 |
| 信任 | 凭什么相信这个公钥真是对方的？ | 一个受信任的 CA、一个核对过的指纹、一把事先设好的密钥、一个 SSH CA |

协议里还会出现另外两种：

- **新鲜性**：这是不是一条被重放的旧消息？一次性数字（nonce）、时间戳和把消息绑定到一次会话上，可以防止这种情况。
- **前向保密**：如果有人偷走了长期使用的密钥，能读到过去的会话吗？一次性的密钥协商（第 5 节）可以防止。

## 2. 对称加密与 AEAD

双方用同一把秘密密钥 `K`，就像两个人共用一把家门钥匙。谁有 `K`，谁就能锁上也能打开。

```text
Alice                                           Bob
明文 ──► AEAD-Encrypt(K, nonce, aad) ──► 密文 + 标签 ──► AEAD-Decrypt(K, nonce, aad) ──► 明文
                                                          （标签不对则拒绝）
```

**AES-GCM** 和 **ChaCha20-Poly1305** 属于*带关联数据的认证加密*（AEAD）：一步就同时提供保密和篡改检测。打乱后的文本（密文）、标签或附加数据里哪怕改了一位，解锁都会失败。

- 共享密钥加密很快，适合大量数据。它的难处是**怎样把 `K` 安全地送到双方手里**。公钥密码学解决的就是这个（第 5、6 节）。
- **同一把密钥绝不能重复用 nonce。**nonce 重复会泄露两段原始消息的异或（XOR）结果，对 GCM 还会让攻击者能伪造标签。所以 TLS 和 SSH 用计数器来生成 nonce。
- 128 位密钥今天够用。256 位密钥面对量子搜索（Grover 算法）也留有充足余量。

## 3. 消息认证码（MAC）

MAC 是一种需要**密钥**的校验值：`tag = MAC(K, message)`。例如 HMAC-SHA-256，以及 AEAD 里面的 Poly1305 或 GHASH 标签。只有持有 `K` 的人才能生成或检查标签，所以 MAC 能证明消息没被篡改、是谁发的，但只在**密钥持有者之间**有效。

MAC **不提供不可否认性**：接收方自己也能做出同样的标签，所以外人分不清是两人中的哪一个做的。签名（第 8 节）解决了这个问题。

## 4. 非对称（公钥）密码

一个密钥对里有两把靠数学联系在一起的密钥：

- **私钥**：保密，留在所有者手里（最好放在安全密钥、TPM 或 HSM 里）。
- **公钥**：可以交给任何人。别人用它来**检查**签名，或者**加密 / 封装**，取决于算法。

一个好比喻是带投信口的信箱：谁都能把信投进去（公钥），但只有所有者有打开它的钥匙（私钥）。从私钥算出公钥很容易，反过来则必须在实际中做不到。

| 算法 | 做什么 | 说明 |
|---|---|---|
| RSA | 传递密钥（**RSA-OAEP**）和签名（**RSA-PSS**，或更老的 PKCS#1 v1.5） | 长期密钥至少 3072 位。绝不用“教科书式” RSA。避免 PKCS#1 v1.5 *加密*（Bleichenbacher 填充预言攻击） |
| Ed25519 | 只签名（EdDSA） | SSH 密钥的常用选择。每次签名不需要新的随机数，所以这一环不会出错 |
| ECDSA（P-256/P-384） | 只签名 | 每次签名都需要好的随机数 |
| X25519、ECDH（P-256） | 只做密钥协商 | 一次性使用时，能提供前向保密 |
| ML-KEM（FIPS 203） | 密钥封装，为抵御量子计算机而设计 | 在 OpenSSH 10 和 TLS 里与 X25519 组合使用 |
| ML-DSA（FIPS 204）、SLH-DSA（FIPS 205） | 为抵御量子计算机而设计的签名 | OpenSSL 3.5 已支持；在 SSH 和 S/MIME 里还不常见 |
| AES | **共享密钥**加密 | 不是公钥/私钥算法 |

**不是每种公钥算法都能做所有事。**Ed25519 和 ECDSA 不能加密；X25519 和 ML-KEM 不能签名。而且“签名 = 用私钥加密”并不是现代签名的工作方式（第 8 节）。

## 5. 密钥协商与密钥封装

TLS 和 SSH 里的每个“一次性会话密钥”都靠它产生：双方在公开的线路上商定一个共享秘密，却从不发送这个秘密本身。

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

- **Diffie-Hellman 既不是签名，也不是加密。**没有谁用对方的公钥锁上一段内容，再让对方打开。双方各自拿自己的秘密数和对方的公开数来算，算出的结果相同。
- **前向保密**：会话结束后把一次性的值扔掉，以后就算长期密钥被偷，也还原不出过去的会话密钥。
- **只靠密钥协商，证明不了任何人的身份。**攻击者可以站在中间，和 Alice 做一次交换，再和 Bob 做另一次。协议的对策是让服务器用客户端已经信任的长期密钥**对这次交换的记录签名**：TLS 证书密钥（[[tls-handshake-and-verification_zh|VI-B-01 TLS]]）或 SSH 主机密钥（[[ssh-host-and-user-keys_zh|VI-D-01 SSH]]）。
- 为抵御量子计算机而设计的**混合**交换，同时运行 X25519 和 ML-KEM，再把两个秘密合起来。只要*任何一个*算法没被攻破，会话就安全。

## 6. 用公钥加密

Alice 想给 Bob 发一条私密消息。

```text
Bob 的公钥  ─── 真实副本（证书、核对过的指纹）───►  Alice

Alice                                                Bob
消息 ──► 用 Bob 的公钥加密 ──────────────────────►  用 Bob 的私钥解密 ──► 消息
```

- Alice 需要一份**真实的** Bob 公钥；证书就是为此而存在的。Bob 的私钥始终留在 Bob 那里。
- 这**只做到保密**。它证明不了是 Alice 发的：任何有 Bob 公钥的人都能给 Bob 加密。

### 6.1 为什么从不直接用公钥加密消息本身

RSA 只能加密比“密钥长度减去填充”更小的东西。RSA-3072 配合 OAEP-SHA-256 时，上限是 `384 − 2·32 − 2 = 318` 字节：318 字节能加密，319 字节会报 *data too large for key size*。公钥运算还比 AES 慢几百到几千倍。所以公钥只用来保护一把随机的共享密钥，再由这把共享密钥锁住消息。这就是**混合加密**：好比把文件放进上锁的箱子，再把箱子钥匙装进一个只有 Bob 能打开的密封信封寄出去。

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

S/MIME 和 OpenPGP 消息正是这样搭起来的。加密给好几个人（包括你自己），只是每人多加一份“锁住的 K”（见 [[smime-email-encryption_zh|VI-A-06 S/MIME]]）。日常用的 OpenPGP 命令见 [[gpg-encryption-and-signing_zh|VI-C-01 GPG 加密与签名]]。

### 6.3 交互式协议改用临时密钥协商

TLS 1.3 完全去掉了用 RSA 传递密钥：每次完整握手都用 (EC)DHE 或混合 KEM（只凭预共享密钥恢复旧会话的 `psk_ke` 是唯一例外）。OpenSSH 的所有密钥交换方法都基于 DH、ECDH 或 KEM。在这些协议里，长期密钥**只负责签名**，从不加密会话密钥。所以 TLS 和 SSH 有前向保密，而 S/MIME 这类对存起来的消息的加密没有。

## 7. 密码学哈希函数

哈希把任意长度的输入变成一段长度固定的简短摘要（**digest**），例如 `消息 → SHA-256 → 256 位摘要`。可以把它想成数据的指纹。一个安全的哈希保证：

- **抗原像**：给你一个摘要，你找不到能产生它的输入。
- **抗第二原像**：给你一个输入，你找不到另一个摘要相同的输入。
- **抗碰撞**：你找不到任意两个摘要相同的输入。签名靠的就是这一点。

MD5 和 SHA-1 **在碰撞上已经被攻破**（2017 年起就有真实的 SHA-1 碰撞），不能再用于签名或证书。用 SHA-256/384/512 或 SHA-3。

哈希不是加密，也无法逆向还原。单独一个哈希**证明不了是谁发的**：攻击者改了消息，重新算一遍哈希就行。只有当摘要本身来自你信得过的地方时，它才能显示出篡改，比如从服务器控制台上读到的指纹，或者之后被签了名的摘要。可猜的东西（密码、电话号码）的哈希也不是秘密，因为攻击者可以把每种猜测都试一遍。密码需要专门的慢函数，比如 Argon2id、scrypt 或 bcrypt。

## 8. 数字签名

```text
Alice（签名者）                                  Bob（验证者）
消息 M                                           收到 M + 签名 S
   │                                                   │
Sign(Alice 私钥, M) ──► S ─────────────────────►  Verify(Alice 公钥, M, S) ──► 有效 / 无效
```

- 签名算法自己对 `M` 做哈希（RSA-PSS 和 ECDSA 先哈希；Ed25519 的哈希是它工作方式的一部分），再把结果和私钥绑在一起。
- 结果**有效**，说明 `M` 没被改过，而且是由持有和*这个*公钥配对的私钥的人签的。
- 这个公钥是不是真的属于 **Alice**，是另一个问题，由信任来回答：一张证书、一个核对过的指纹，或者一把事先设好的密钥。
- 签名**不会**让消息保密。“签名 = 用私钥加密”只大致适用于原始 RSA；PSS、ECDSA 和 EdDSA 都有自己的签名和检查步骤。

### 8.1 有效签名不能证明什么

- **它是新的。**一条旧的签名消息可以被重放。协议会加上 nonce、时间戳，或者把消息绑定到一次会话：TLS 对握手记录签名，SSH 的用户登录对会话 ID 签名。
- **它是发给谁的。**签了名的消息可以被转发，转发后照样检查得过。在*先签名再加密*时，Bob 可以解开 Alice 的消息，再重新锁好发给 Carol，Alice 的签名依然有效（“暗中转发”）。如果接收方很重要，就把接收方的名字写进被签名的内容里。
- **某个人认可了它。**它证明的是*密钥*签过。密钥怎样保管（口令、安全密钥、HSM）和证书的规则，才是把密钥和人联系起来的东西。

## 9. 加密、签名与 MAC 对比

| 操作 | 发送方用 | 接收方用 | 提供 |
|---|---|---|---|
| 公钥加密 / KEM | 接收方的**公钥** | 接收方的**私钥** | 保密 |
| 数字签名 | 发送方的**私钥** | 发送方的**公钥** | 没被篡改、证明是谁发的、无法抵赖（需配合信任） |
| MAC | 共享的秘密密钥 | 同一把共享密钥 | 没被篡改和是谁发的，但只在密钥持有者之间 |
| 签名并加密 | 发送方私钥 + 接收方公钥 | 接收方私钥 + 发送方公钥 | 两者都有（注意第 8.1 节） |

**简单记法：加密是*为*接收方做的（用对方的公钥）；签名是*以*你自己的身份做的（用你的私钥）。**

## 10. 用 OpenSSL 动手试一试

在一个用完就删的目录里操作，绝不要用真实密钥的路径。`umask 077` 让新文件从创建那一刻起就是私有的。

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

Ed25519 自己做哈希，所以对 Ed25519 密钥用 `openssl dgst -sha256 -sign` 会**失败**（"Explicit digest not allowed with EdDSA operations"）。改用 `pkeyutl -rawin`：

```bash
openssl genpkey -algorithm ED25519 -out ed.pem
openssl pkey -in ed.pem -pubout -out ed.pub.pem
openssl pkeyutl -sign   -inkey ed.pem -rawin -in message.txt -out ed.sig
openssl pkeyutl -verify -pubin -inkey ed.pub.pem -rawin -in message.txt -sigfile ed.sig
#   -> Signature Verified Successfully
```

想看第 6.1 节的 RSA 大小上限，就对一个 318 字节的文件（成功）和一个 319 字节的文件（失败）运行 `openssl pkeyutl -encrypt -pubin -inkey public.pem -pkeyopt rsa_padding_mode:oaep -pkeyopt rsa_oaep_md:sha256`。

## 11. 算法选择与后量子迁移

截至 2026 年末的状况：

- 优先用 **Ed25519**（或 ECDSA P-256）和配合 PSS/OAEP 的 **RSA ≥ 3072**；**AES-GCM** 或 **ChaCha20-Poly1305**；**SHA-256** 或更强。MD5 和 SHA-1 证书不能接受。
- **会话密钥交换默认已经用上了抗量子的混合方案**：OpenSSH 10 用 `mlkem768x25519-sha256`，OpenSSL 3.5 的 TLS 用 `X25519MLKEM768`。两者都要保持更新。
- **签名**（主机密钥、用户密钥、证书）还在用经典方法。这没那么紧迫，因为伪造签名需要*在你连接的那一刻*就有一台量子计算机。
- **存起来的加密数据才是薄弱点**（“先收集，后解密”）：今天用 RSA 或 ECDH 传递密钥加密的 S/MIME 邮件，一旦出现大型量子计算机，就可能被打开。
- NIST IR 8547 计划在 2030 年后逐步淘汰、2035 年后禁止量子计算机能破解的公钥算法（RSA、ECDSA、EdDSA、(EC)DH）；混合方法仍然允许。
- **两端的电脑是保护的边界。**被入侵的客户端或服务器能看到明文数据，也能使用它加载的任何密钥。密码学只能在它设计要防的威胁面前，保护传输中和存储中的数据。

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

下一步：公钥怎样和一个名字绑在一起，见 [[pki-and-x509-certificates_zh|VI-A-04 PKI 与 X.509 证书]]。
