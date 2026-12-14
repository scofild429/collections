---
title: "VI.B.01 TLS 握手与证书验证"
unlisted: true
permalink: infra/cryptography_and_certificates/tls_handshake_and_verification_zh
---

[[tls-handshake-and-verification_en|VI.B.01 English]] · [[security/cryptography/tls/index|VI.B.00 TLS]] · [[identity-and-pki-overview_zh|VI.A.01 身份与 PKI 总览]]

TLS 是证书与实际连接相遇的地方。本篇跟随一次 HTTPS 连接（客户端访问 `ipa01.idm.example.com` 上的 FreeIPA Web UI），走一遍 TLS 1.3 握手，列出客户端究竟检查哪些内容，比较单向 TLS 与双向 TLS，并演示如何用 `openssl s_client` 和 `curl` 测试与排错。阅读前提是了解[[cryptography-fundamentals_zh|VI.A.02 密钥协商与签名]]以及[[pki-and-x509-certificates_zh|VI.A.04 证书与路径验证]]。

![VI.A.03 海报面板 ④：TLS 1.3 握手（英文）](cryptography_ssh_workflow_a3.svg)

## 1. TLS 能提供什么，不能提供什么

TLS 为连接提供三种属性：

- **机密性**：别人读不到流量。
- **完整性**：别人无法悄悄修改流量。
- **服务器认证**：对端确实是 URL 中指明的服务器，而不是冒充者。

**TLS 不是应用层授权。** 验证通过的 HTTPS 或 LDAPS 连接只说明你连上了*哪台服务器*，以及没人能读取或篡改流量。服务器仍然可能拒绝你：*用户*是谁、能做什么，要由密码、Kerberos 票据或 OIDC 令牌另行决定（见 [[oauth2-oidc-and-jwt_zh|VI.H.01 OAuth 2.0 与 OIDC]]、[[freeipa-ldap-and-kerberos_zh|VI.E.07 LDAP 与 Kerberos]]）。TLS 连接成功并不能证明调用者是 FreeIPA 用户、某个项目的成员，或有权读取存储。

## 2. TLS 1.3 握手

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

- **证书私钥只负责签名。** `CertificateVerify` 是对握手记录的签名（PKI 图中的 M₃，步骤 ⑪ 和 ⑫）。它证明服务器持有与证书匹配的私钥，并把临时密钥交换与这个身份绑定，从而挫败中间人。握手记录每次都不同，签名无法被重放。
- **会话密钥来自临时交换**，而不是证书密钥，因此具有前向保密（[[cryptography-fundamentals_zh#6.3 交互式协议改用临时密钥协商|VI.A.02 原因]]）。
- 使用 OpenSSL 3.5 时，客户端和服务器默认协商出 `TLSv1.3`、`TLS_AES_256_GCM_SHA384` 和混合后量子组 **`X25519MLKEM768`**。
- **不联系 CA。** CA 私钥从不离开 CA；客户端信任库中的一张 CA 证书就能验证该 CA 签发的所有叶证书。

只有**两项**检查都通过，服务器才算通过认证：证书把名字绑定到公钥（步骤 ⑩），`CertificateVerify` 证明持有对应私钥（步骤 ⑫）。

## 3. 客户端在每次连接时检查什么

1. **解析名字。** DNS 给出的是地址，而不是信任。
2. **建立连接并发送 ClientHello**，其中带有 **SNI**（服务器名，供服务器选择正确的证书）和密钥份额。
3. **构建证书链**：从服务器的叶证书一直到**本地安装的**信任锚，检查每个签名、`CA:TRUE` 和路径约束。服务器发来的根证书不会因为“发来了”就被信任（OpenSSL 错误 19）。
4. **用本地时钟检查有效期。** 这就是时间同步重要的原因。
5. **检查名字**：客户端请求的主机名必须出现在 **DNS SAN** 中（按 IP 连接时为 IP SAN）。不使用 CN（RFC 9525）。
6. **检查用途和吊销**：EKU 必须包含 `serverAuth`；若客户端强制要求，还要检查 CRL/OCSP（FreeIPA 证书的 CRL 和 OCSP 位于 `ipa-ca.idm.example.com`）。
7. **验证 `CertificateVerify` 和 `Finished`**，派生会话密钥，交换加密的应用数据。

## 4. 单向 TLS 与双向 TLS（mTLS）

| | 仅认证服务器的 TLS | 双向 TLS |
|---|---|---|
| 服务器出示证书并证明持有私钥 | 是 | 是 |
| 客户端出示证书并证明持有私钥 | 否 | 是（服务器发送 `CertificateRequest`） |
| 客户端信任服务器的 CA | 是 | 是 |
| 服务器信任客户端的 CA | 不需要 | 是 |
| 仍需应用层权限 | 是 | 是 |

不要仅仅为了让客户端能连接 HTTPS 或 LDAPS 服务就发放客户端证书；普通 TLS 加上应用层认证就够了。只有在双方都支持、且认证模型确实需要时才使用 mTLS。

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
| `-connect host:port` | 要测试的 TCP 端点 |
| `-servername` | 发送 SNI，让服务器选择正确的证书。它**不**检查名称 |
| `-verify_hostname` | 用这个名字检查证书的 DNS SAN（不符时报错误 62 `hostname mismatch`） |
| `-CAfile` | 用于验证的信任锚，而不是依赖默认信任库 |
| `-verify_return_error` | 出现任何验证错误即中止握手；不加时 s_client 只报告错误并继续 |
| `-showcerts` | 打印服务器发送的每张证书，用于检查出示的证书链 |
| `</dev/null` | 关闭标准输入，使命令在握手后退出 |

不加 `-verify_hostname` 和 `-verify_return_error` 时，`s_client` 运行“成功”几乎说明不了什么。对使用 StartTLS 的 LDAP，加上 `-starttls ldap` 并连接 389 端口。LDAPS、StartTLS 和 AD 的 SASL 签名三者的比较见[[ldap-security_zh#4. 传输加密|VI.G.10 LDAP 安全第 4 节]]。

### 5.2 `curl`

```bash
curl -sS --cacert ./ipa-ca.crt https://ipa01.idm.example.com/ipa/ui/ \
  -o /dev/null -w '%{http_code}\n'
echo "curl exit code: $?"

# 在 DNS 记录生效前测试某个名字；名称检查依然有效
curl -sS --cacert ./ipa-ca.crt --resolve app.idm.example.com:443:192.168.1.80 \
  https://app.idm.example.com/ -o /dev/null -w '%{http_code}\n'
```

curl 退出码为 **0** 表示 TLS 成功，无论 HTTP 状态码是什么：302 重定向或 401 也算 TLS 成功。证书失败时输出 `000`，退出码为 **60**。绝不要用 `-k` / `--insecure` 来“修复”失败，那会关闭验证。

### 5.3 错误信息及其含义

| 信息 | 含义 |
|---|---|
| curl 退出码 60，OpenSSL 错误 **20** `unable to get local issuer certificate` | 缺少信任锚（或中间证书）：服务器只发了叶证书，或客户端用的并不是你以为的那个 CA 文件 |
| OpenSSL 错误 **19** `self-signed certificate in certificate chain` | 服务器发来了根证书，但客户端不信任它 |
| OpenSSL 错误 **62** `hostname mismatch` | 你连接的名字不在 SAN 中 |
| `certificate has expired` / `certificate is not yet valid` | 有效期问题或时钟偏差 |
| 错误 **26** `unsuitable certificate purpose` | EKU 不对，例如在服务器上使用了客户端证书或 S/MIME 证书 |
| Go：`x509: certificate signed by unknown authority` | 同错误 20 |
| Java：`PKIX path building failed` | 信任库中缺少该 CA |

## 6. 按层次分析故障

自下而上排查，先修复最低一层的问题：

1. **DNS**：`Could not resolve host`。客户端解析不了名字（检查它实际使用的解析器）。
2. **网络**：超时或 `Connection refused`。防火墙、路由或服务未运行。此时还没开始看证书。
3. **信任**：curl 退出码 60，OpenSSL 错误 20 或 19。检查 CA 文件是否存在*并且被使用*。
4. **身份**：错误 62。使用证书中的 FQDN 连接，或用正确的 SAN 重新签发证书。
5. **时间**：已过期 / 尚未生效。检查时钟和证书日期。
6. **认证 / 授权**：HTTP 401/403、LDAP 绑定失败。**TLS 已经没问题了**；检查凭据、令牌和组成员关系。

Kubernetes 特有的层次（运行中的 Pod 缓存了旧的信任、Pod 无法启动）见 [[kubernetes-trust-freeipa-ca_zh#9. 故障排查|VI.F.01 Kubernetes：信任 FreeIPA CA]]。

## 7. 小结

```text
签发   申请者密钥对 → CSR → CA 检查身份与策略 → CA 签名 → 叶证书
信任   通过已认证渠道获得 CA 证书 → 客户端信任库
连接   服务器发送叶证书 + 中间证书并对握手记录签名 → 客户端检查证书链、名称、
       时间、用途 → 临时密钥 → 加密会话
```

几乎所有 TLS 配置错误都源于把这三种操作混为一谈：客户端只需要信任，却给了它服务器证书；把 CA 私钥复制到只该放 CA 证书的地方；或指望 TLS 替用户完成登录。
