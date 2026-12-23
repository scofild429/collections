---
title: "VI-B-01 TLS 握手"
unlisted: true
permalink: infra/cryptography_and_certificates/tls_handshake_and_verification_zh
---

[[tls-handshake-and-verification_en|VI-B-01 English]] · [[security/tls/index|VI-B TLS]] · [[identity-and-pki-overview_zh|VI-A-01 身份与 PKI 总览]]

**TLS** 就是浏览器里的那把小锁：证书在真实连接中就是在这里发挥作用的。

这一篇跟随一次 HTTPS 连接（浏览器打开 `ipa01.idm.example.com` 上的 FreeIPA 网页），走一遍 TLS 1.3 **握手**（handshake），也就是双方商定密钥的那段简短交互。它列出发起连接的一方到底检查什么，比较单向 TLS 和双向（mutual）TLS，并演示怎样用 `openssl s_client` 和 `curl` 测试和排错。阅读前需要了解[[cryptography-fundamentals_zh|VI-A-02 密钥协商与签名]]以及[[pki-and-x509-certificates_zh|VI-A-04 证书与路径验证]]。

![VI-A-05 海报 B 部分：TLS 1.3 握手，步骤 T1 到 T9（英文）](pki_keys_signatures_certificates.svg)

## 1. TLS 能提供什么，不能提供什么

TLS 的全称是 Transport Layer Security（传输层安全）。它取代了已经过时的 **SSL**，不过人们还常说“SSL 证书”，指的其实是 TLS 证书。

TLS 为一条连接提供三种保护：

- **隐私（机密性，confidentiality）**：别人读不到流量。
- **不被篡改（完整性，integrity）**：别人没法悄悄改动它。
- **连到正确的服务器（服务器认证，server authentication）**：另一端确实是地址里写的那台服务器，不是冒充者。

**TLS 不决定你可以做什么。**一条检查过的 HTTPS 或 LDAPS 连接只告诉你连到了*哪台服务器*，以及没人能读或改流量。服务器照样可能拒绝你：*用户*是谁、能做什么，是另外由密码、Kerberos 票据或 OIDC 令牌决定的（见 [[oauth2-oidc-and-jwt_zh|VI-H-01 OAuth 2.0 与 OIDC]]、[[freeipa-ldap-and-kerberos_zh|VI-E-07 LDAP 与 Kerberos]]）。TLS 连接能用，并不证明连过来的人是 FreeIPA 用户、某个项目的成员，或者有权读存储。

SSH 用同样的几种零件保护连接，但信任服务器密钥和让用户登录的方式不同。两者的对照见 [[ssh-host-and-user-keys_zh#10. SSH 与 TLS 对照|VI-D-01 SSH 与 TLS 对照]]。

## 2. TLS 1.3 握手

上面海报的 B 部分把这些消息画成步骤 T1 到 T9，并标出哪把密钥签名、哪把密钥检查。

```text
客户端                                                         服务器（证书 + 私钥）
ClientHello：版本、密码套件、SNI、key_share（如 X25519MLKEM768） ──►
                                     ◄── ServerHello：选定的套件、服务器 key_share
         双方从（混合）共享秘密派生握手密钥；以下内容全部加密
                                     ◄── {EncryptedExtensions}
                                     ◄── {Certificate}：叶证书 + 中间证书
                                     ◄── {CertificateVerify}：对握手记录哈希的签名
                                     ◄── {Finished}：对握手记录的 MAC
客户端：验证到信任锚的证书链，检查 SAN 中的主机名，
        用叶证书公钥验证 CertificateVerify，检查 Finished
{Finished} ──►
<═══════════════ 在 AEAD 会话密钥保护下传输应用数据 ═══════════════>
```

- **证书的私钥只负责签名。**`CertificateVerify` 是对到此为止的握手记录的签名（海报里的 M₃，步骤 T5 和 T7）。它证明服务器持有和证书配对的私钥，并把这次一次性的密钥交换和这个身份绑在一起，从而挡住了中间人。每次握手的记录都不一样，所以签名无法被复制下来重复使用。
- **会话用的密钥来自一次性（临时，ephemeral）交换**，不是来自证书的密钥，这带来前向保密：以后就算偷到服务器的密钥，也解不开以前的流量（原因见 [[cryptography-fundamentals_zh#6.3 交互式协议改用临时密钥协商|VI-A-02 密码学基础 §6.3]]）。
- 用 OpenSSL 3.5 时，双方默认商定 `TLSv1.3`、`TLS_AES_256_GCM_SHA384` 和混合组 **`X25519MLKEM768`**，这个组是为了抵御将来的量子计算机设计的。
- **没有人去联系 CA。**CA 的私钥从不离开 CA；发起连接一方信任名单里的一张 CA 证书，就足以检查这个 CA 签发的每一张服务器证书。

只有**两项**检查都通过，服务器才算证明了自己是谁：证书把名字和公钥绑在一起（步骤 T6），`CertificateVerify` 证明服务器持有配对的私钥（步骤 T7）。

两项检查用的公钥不同。证书上的签名，用签发它的 CA 的公钥来检查，而不是服务器自己的公钥；`CertificateVerify` 则用这张证书里的服务器公钥来检查。服务器在握手中会主动发出 `CertificateVerify`，客户端不用另外去要。

## 3. 客户端在每次连接时检查什么

1. **解析名字。**DNS 只给出地址，不提供信任。
2. **建立连接，发送 ClientHello**，里面带着 **SNI**（服务器名，让服务器选出正确的证书）和自己那一半的密钥交换。
3. **构建证书链**：从服务器自己的证书逐级向上，到一个**装在这台机器上**的受信任根证书，检查每个签名、`CA:TRUE` 和路径限制。服务器发来的根证书，不会因为它被发过来就受到信任（OpenSSL 错误 19）。
4. **用本地时钟检查日期。**这就是时钟保持同步很重要的原因。
5. **检查名字**：你要访问的主机名必须在 **DNS SAN** 里（按 IP 地址连接时是 IP SAN）。不看 CN（RFC 9525）。
6. **检查用途，以及是否已被吊销**：EKU 必须包含 `serverAuth`；如果程序要求，还要查吊销信息（CRL/OCSP）（FreeIPA 证书的 CRL 和 OCSP 在 `ipa-ca.idm.example.com`）。
7. **检查 `CertificateVerify` 和 `Finished`**，算出会话密钥，开始发送加密数据。

## 4. 单向 TLS 与双向 TLS（mTLS）

| | 只认证服务器的 TLS | 双向 TLS |
|---|---|---|
| 服务器出示证书，并证明持有私钥 | 是 | 是 |
| 客户端出示证书，并证明持有私钥 | 否 | 是（服务器发送 `CertificateRequest`） |
| 客户端信任服务器的 CA | 是 | 是 |
| 服务器信任客户端的 CA | 不需要 | 是 |
| 仍然需要应用自己的权限 | 是 | 是 |

不要只为了让程序能连上 HTTPS 或 LDAPS 服务就签发客户端证书；普通 TLS 加上应用自己的登录就够了。只有在双方都支持、而且你登录用户的方式确实需要时，才用 mTLS。

## 5. 测试 TLS 端点

### 5.1 `openssl s_client`

```bash
openssl s_client \
  -connect ipa01.idm.example.com:443 \
  -servername ipa01.idm.example.com \
  -verify_hostname ipa01.idm.example.com \
  -CAfile ./ipa-ca.crt \
  -verify_return_error -showcerts </dev/null
# 末尾应显示：Verify return code: 0 (ok)
```

| 参数 | 作用 |
|---|---|
| `-connect host:port` | 要测试的地址和端口 |
| `-servername` | 发送 SNI，让服务器选出正确的证书。它**不**检查名字 |
| `-verify_hostname` | 用这个名字匹配证书的 DNS SAN（不匹配时报错误 62 `hostname mismatch`） |
| `-CAfile` | 用来核对的受信任根证书，而不是靠默认名单 |
| `-verify_return_error` | 出现任何检查错误就停止握手；不加的话，s_client 只报告错误，然后继续执行 |
| `-showcerts` | 打印服务器发来的每一张证书，好让你检查它出示的链 |
| `</dev/null` | 关掉输入，让命令在握手后结束 |

不加 `-verify_hostname` 和 `-verify_return_error`，`s_client` 即使运行“成功”，也几乎说明不了什么。对用 StartTLS 的 LDAP，加上 `-starttls ldap` 并连 389 端口。LDAPS、StartTLS 和 AD 的 SASL 签名的比较，见[[ldap-security_zh#4. 传输加密|VI-G-10 LDAP 安全第 4 节]]。

### 5.2 `curl`

```bash
curl -sS --cacert ./ipa-ca.crt https://ipa01.idm.example.com/ipa/ui/ \
  -o /dev/null -w '%{http_code}\n'
echo "curl exit code: $?"

# 在 DNS 记录生效前测试某个名字；名称检查依然有效
curl -sS --cacert ./ipa-ca.crt --resolve app.idm.example.com:443:192.168.1.80 \
  https://app.idm.example.com/ -o /dev/null -w '%{http_code}\n'
```

curl 退出码 **0** 表示 TLS 成功，不管 HTTP 状态码是什么：302 重定向或 401 也算 TLS 成功。证书出问题时会打印 `000`，退出码是 **60**。千万不要用 `-k` / `--insecure` 来“解决”失败，那等于把检查关掉。

### 5.3 错误信息及其含义

| 信息 | 意思 |
|---|---|
| curl 退出码 60，OpenSSL 错误 **20** `unable to get local issuer certificate` | 缺少受信任的根证书（或中间证书）：服务器只发了自己的证书，或者程序用的不是你以为的那个 CA 文件 |
| OpenSSL 错误 **19** `self-signed certificate in certificate chain` | 服务器发来了根证书，但这一边不信任它 |
| OpenSSL 错误 **62** `hostname mismatch` | 你连的名字不在 SAN 里 |
| `certificate has expired` / `certificate is not yet valid` | 不在有效日期内，或者两边时钟不一致 |
| 错误 **26** `unsuitable certificate purpose` | EKU 不对，比如在服务器上用了客户端证书或 S/MIME 证书 |
| Go：`x509: certificate signed by unknown authority` | 和错误 20 一样 |
| Java：`PKIX path building failed` | 信任名单（truststore）里没有这个 CA |

## 6. 按层次分析故障

从下往上检查，先修复最底层出问题的那一层：

1. **DNS**：`Could not resolve host`。机器查不到这个名字（检查它实际在用的 DNS 服务器）。
2. **网络**：超时或 `Connection refused`。原因是防火墙、路由，或者服务没在运行。这时还没有检查任何证书。
3. **信任**：curl 退出码 60，OpenSSL 错误 20 或 19。检查 CA 文件是否存在，*并且确实被使用了*。
4. **名字**：错误 62。用证书里的完整名字（FQDN）连接，或者用正确的 SAN 重新签发证书。
5. **时间**：已过期 / 还没生效。检查时钟和证书日期。
6. **登录和权限**：HTTP 401/403、LDAP 绑定失败。**TLS 已经没问题了**；去查密码、令牌和组成员关系。

Kubernetes 额外的几层（运行中的 Pod 仍保留旧的信任、Pod 根本启动不了）见 [[kubernetes-trust-freeipa-ca_zh#9. 故障排查|VI-F-01 Kubernetes：信任 FreeIPA CA]]。

## 7. 小结

```text
签发   申请者密钥对 → CSR → CA 检查身份与策略 → CA 签名 → 叶证书
信任   通过已认证渠道获得 CA 证书 → 客户端信任库
连接   服务器发送叶证书 + 中间证书并对握手记录签名 → 客户端检查证书链、名称、
       时间、用途 → 临时密钥 → 加密会话
```

几乎每个 TLS 错误都来自把这三件事搞混：客户端只需要信任 CA，却给了它一张服务器证书；把 CA 的私钥复制到只该放 CA 证书的地方；或者指望 TLS 替用户登录。
