---
title: "VI.A.04 PKI 与 X.509 证书：从公钥到可信身份"
unlisted: true
permalink: infra/cryptography_and_certificates/pki_and_x509_certificates_zh
---

[[pki-and-x509-certificates_en|VI.A.04 English]] · [[security/cryptography/pki/index|VI.A.00 公钥基础设施]] · [[identity-and-pki-overview_zh|VI.A.01 身份与 PKI 总览]]

签名只能证明“*某个*密钥签过某样东西”（见[[cryptography-fundamentals_zh|VI.A.02 密码学基础]]）。本篇回答下一个问题：**凭什么相信某个公钥属于某台服务器、某个人或某个服务？** 内容包括证书颁发机构（CA）、X.509 证书里有什么、如何从 CSR 签发证书、证书链与路径验证、信任库、吊销、文件格式，以及检查这一切的 OpenSSL 命令。证书在实际连接中如何使用，见 [[tls-handshake-and-verification_zh|VI.B.01 TLS 握手与验证]]；我们环境中负责签发证书的 FreeIPA CA，见 [[freeipa-certificate-authority_zh|VI.E.08 FreeIPA 证书颁发机构]]。

## 1. 为什么单有公钥还不够

公钥可以随意分享，但攻击者可以把自己的公钥**冒充**成 Bob 的。如果 Alice 不加检查就接受，她就会把消息加密给攻击者，或把攻击者的签名当作 Bob 的。缺少这一检查时加密照样“能用”，只不过建立的是通往错误对象的加密通道。因此必须有某种东西把密钥和身份绑定起来：

| 信任模型 | 使用者 | 绑定来自 |
|---|---|---|
| 带证书颁发机构的 PKI | TLS、S/MIME、代码签名、FreeIPA | 你已信任的 CA 对（身份，密钥）签名 |
| 首次使用即信任（TOFU）加固定 | SSH 主机密钥的默认方式 | 记住第一次看到的密钥，之后有任何变化就报警 |
| 带外核验的密钥 | SSH `authorized_keys`、从控制台读出的指纹 | 管理员通过独立渠道核对过 |
| SSH CA | 大规模 SSH 集群 | SSH CA 对（principal，密钥，有效期）签名 |
| 信任网 | OpenPGP | 其他用户的签名 |

**证书颁发机构（CA）**是受信任来做这种绑定的实体。它按自己的签发策略签署证书，把一个身份（DNS 名、电子邮件地址）与一个公钥绑在一起。**PKI**（公钥基础设施）是围绕它的整套体系：颁发机构、证书、信任锚、策略、密钥管理、续期和吊销。

CA **不**转发流量，也不加密消息。它在通信*之前*建立对身份的信任。证书签发后，客户端在本地验证即可，每次连接都无需联系 CA（吊销检查可能需要额外信息，见第 8 节）。

## 2. X.509 证书里有什么

证书是一种**由签发者签名**的数据结构（`TBSCertificate`，即“待签名部分”），它把一个**公钥**与一个**身份**及若干约束关联起来。证书里从不包含私钥。

| 字段 / 扩展 | 含义 |
|---|---|
| Subject / Issuer | 持有者以及签名 CA 的可分辨名称（DN） |
| Subject Public Key Info | 持有者的**公钥**及算法 |
| 序列号 | 在同一签发者内唯一；吊销列表用它标识证书 |
| 有效期（notBefore / notAfter） | 证书可被接受的时间窗口 |
| 使用者备用名称（SAN） | 真正被检查的身份：TLS 用 `dNSName` / IP，S/MIME 用 `rfc822Name`（邮件地址）。主机名匹配已不再使用 CN（RFC 9525） |
| Basic Constraints | `CA:TRUE`（可签发证书，可选 `pathlen`）或 `CA:FALSE`（终端实体） |
| Key Usage | 如 `digitalSignature`、`keyEncipherment`、`keyAgreement`、`keyCertSign`、`cRLSign` |
| 扩展密钥用法（EKU） | 如 `serverAuth`、`clientAuth`、`emailProtection` |
| 使用者 / 颁发机构密钥标识符（SKI / AKI） | 帮助构建证书链：叶证书的 AKI 等于其签发者的 SKI |
| CRL 分发点、颁发机构信息访问（AIA） | 去哪里获取吊销信息和签发者证书 |
| 证书策略 | 证书按哪种 CA 策略（验证级别）签发 |
| 签名算法 + 签名 | 签发者对以上全部内容的签名 |

**CA 证书**同样是 X.509 证书，带有 `CA:TRUE` 和 `keyCertSign`，其公钥用来验证该 CA 签发的证书。**叶证书**（终端实体证书）标识一台服务器、一个用户或一个服务，不能再签发其他证书。

记住：**证书不是签名**，而是*包含*签名的文档。CSR 是申请者关于自己的签名声明；证书是签发者关于持有者的签名声明。

## 3. 签发过程逐步拆解

下图中每个密钥、消息（M）和签名（σ）都只画一次。编号 ① 到 ⑫ 表示顺序；本节讲 ① 到 ⑩，⑪–⑫（TLS 握手）在 [[tls-handshake-and-verification_zh#2. TLS 1.3 握手|VI.B.01 TLS 笔记]]中继续。

![VI.A.05 一张图看懂 PKI：密钥、签名、CSR、证书与 TLS，步骤 ① 到 ⑫（英文）](pki_keys_signatures_certificates.svg)

| 步骤 | 谁 | 发生了什么 | 实验命令 |
|---|---|---|---|
| ① | CA | 生成 CA 密钥对；公钥由私钥推导（单向） | `openssl genpkey … -out ca.key` |
| ② | CA | CA 对自己的 `TBSCertificate` M₀ 签名（issuer = subject，`CA:TRUE`）：`ca.crt` 是**自签名**的 | `openssl req -x509 -new -key ca.key …` |
| ③ | 客户端管理员 | 通过**带外**方式把 `ca.crt` 安装为信任锚。自签名只证明完整性；信任来自安装这一动作 | 复制到信任库，或用 `-CAfile` |
| ④ | 服务器 | 生成服务器密钥对；`server.key` 从不离开服务器 | `openssl genpkey … -out server.key` |
| ⑤ | 服务器 | 服务器对自己的 `CertificationRequestInfo` M₁（subject、公钥、申请的 SAN）签名，得到 **CSR** | `openssl req -new -key server.key …` |
| ⑥ | CA | 验证 CSR 签名：只证明**持有** `server.key`，别无其他。CSR 的签名不会被复制到证书中 | `openssl req -in server.csr -verify -noout` |
| ⑦ | CA | **身份与策略检查**：申请者有权使用这个 subject 和 SAN 吗？生产 CA 会验证域名或组织；FreeIPA 检查 Kerberos principal；实验中跳过 | （策略） |
| ⑧ | CA | 构建一个**新的** `TBSCertificate` M₂：序列号、有效期、issuer = CA 的 subject、AKI = CA 的 SKI，subject 和公钥从 CSR 复制，扩展由 CA 决定 | `-CAcreateserial -days -extfile` |
| ⑨ | CA | 用 CA 私钥对 M₂ 签名，得到 `server.crt` | `-CA ca.crt -CAkey ca.key` |
| ⑩ | 客户端 | 用信任库中 CA 的公钥验证 σ₂，再完成其余的路径验证（第 5 节） | `openssl verify -CAfile ca.crt server.crt` |

图中让两点一目了然：

- **⑥ 证明持有，⑦ 决定身份。** 任何人都能为任何名字生成有效的 CSR，只有 CA 的策略检查能拦住他们。
- **证书内容由 CA 决定。** 除非加上 `-copy_extensions`，`openssl x509 -req` 会忽略 CSR 中申请的扩展；FreeIPA 也会改写 subject（第 4 节）。

### 3.1 实验：用 OpenSSL 建一个私有 CA 并签发一张服务器证书

下面在临时目录中用 OpenSSL 3.5 复现上图，只演示原理：真正的 CA 会把私钥离线保存或放进 HSM，而 FreeIPA 会替你完成这一切。

```bash
umask 077
# ① ② CA：密钥对和自签名证书
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -out ca.key
openssl req -x509 -new -key ca.key -sha256 -days 3650 \
  -subj "/CN=My Root CA/O=PKI Lab" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign" -out ca.crt

# ④ ⑤ 服务器：密钥对和 CSR
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -out server.key
openssl req -new -key server.key -subj "/CN=ipa.idm.example.com" \
  -addext "subjectAltName=DNS:ipa.idm.example.com" -out server.csr

# ⑥ 持有证明
openssl req -in server.csr -verify -noout          # "Certificate request self-signature verify OK"

# ⑦ ⑧ ⑨ CA 决定内容并签名
cat > server.ext <<'EOF'
basicConstraints = critical, CA:FALSE
keyUsage = critical, digitalSignature, keyEncipherment
extendedKeyUsage = serverAuth
subjectAltName = DNS:ipa.idm.example.com
authorityKeyIdentifier = keyid,issuer
subjectKeyIdentifier = hash
EOF
openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial \
  -days 365 -sha256 -extfile server.ext -out server.crt

# ⑩ 只针对这个根证书验证，并检查用途和名称
openssl verify -no-CApath -no-CAstore -CAfile ca.crt \
  -purpose sslserver -verify_hostname ipa.idm.example.com server.crt     # server.crt: OK
openssl verify -no-CApath -no-CAstore -CAfile ca.crt \
  -verify_hostname wrong.idm.example.com server.crt                      # error 62 hostname mismatch

# CSR 和证书中的公钥相同（diff 无输出）
diff <(openssl req -in server.csr -pubkey -noout) <(openssl x509 -in server.crt -pubkey -noout)
# server.crt 的 issuer = ca.crt 的 subject；server.crt 的 AKI = ca.crt 的 SKI
openssl x509 -in server.crt -noout -issuer -ext authorityKeyIdentifier
openssl x509 -in ca.crt     -noout -subject -ext subjectKeyIdentifier
```

## 4. CSR，以及由谁生成密钥

正常的签发流程：

1. 申请者在**本地**生成密钥对。
2. 申请者创建 **CSR**（PKCS#10）：公钥加上申请的身份，并用申请者的私钥签名。这个签名只是**持有证明**，与身份无关。
3. CA 按**自己的**策略验证身份（邮箱控制权、域名控制权、FreeIPA 中的 Kerberos principal）。它可以忽略或改写申请的字段。
4. CA 签发证书，并提供中间证书。
5. 申请者把签发的证书与从未离开本机的私钥配对使用。

**CA 需要的是 CSR，从来不需要私钥。** CSR 本身还不是受信任的证书。

有些提供方会**替你生成密钥**，交给你一个密钥文件或 `.p12`（[[smime-email-encryption_zh|VI.A.06 S/MIME]] 中的大学邮件证书就是例子）。这是合理的模式，但会改变安全属性：

- **加密密钥**：提供方生成往往伴随**密钥托管**，机构可以在你丢失密钥时恢复加密邮件，这可能是有意设计的。
- **签名密钥**：除你以外的人在某个时刻拥有过私钥，这会**削弱不可否认性**。能选择时，优先使用基于 CSR、在本地生成密钥的签名证书。
- **实际操作**：包含密钥的下载文件与密钥本身一样敏感。导入后删除多余的副本。

## 5. 证书链与路径验证

```text
根 CA 证书（自签名；之所以可信，仅仅因为它被安装为信任锚）
   │  根私钥签名 ▼
中间 CA 证书（CA:TRUE, pathlen:0, keyCertSign）
   │  中间 CA 私钥签名 ▼
叶证书 / 终端实体证书（CA:FALSE, EKU serverAuth 或 emailProtection）
   └─ 身份（SAN）+ 持有者的公钥
```

根 CA 通常签发中间 CA，中间 CA 再签发叶证书。FreeIPA 根 CA 这样的私有 CA 常常直接签发叶证书。

验证者从叶证书出发**构建**一条通往已配置信任锚的路径（服务器发送叶证书和中间证书，根证书来自本地信任库），然后按 RFC 5280 **验证**：

1. 每个签名都能用签发者的公钥验证通过。
2. 检查时，每张证书都在有效期内（所以时钟很重要）。
3. 每个签发者都具有 `CA:TRUE` 和 `keyCertSign`，并遵守其 `pathlen` 和名称约束。
4. 叶证书的 Key Usage 和 EKU 允许当前用途：S/MIME 签名证书不是 TLS 服务器证书。
5. 按验证者的策略要求，没有证书被吊销（CRL / OCSP）。
6. **应用层**：身份匹配。TLS 中，你连接的主机名必须出现在 SAN `dNSName` 中；S/MIME 中，`From:` 地址必须出现在 SAN `rfc822Name` 中。

由此得出：

- **根证书之所以可信，是因为它被有意安装为可信**（操作系统信任库、浏览器、Java 信任库、企业策略），而不是因为它是自签名的。任何人都能自签名。服务器在握手中发来自己的根证书，并不会让客户端信任它。
- **服务器必须发送中间证书。** 即使客户端信任正确的根，缺少中间证书仍会失败。
- **每个 CA 只保管自己的私钥。** 证书持有者永远看不到它。

## 6. 公共 CA 与私有 CA

| | 公共 Web PKI | 私有 PKI（如 FreeIPA） |
|---|---|---|
| 由谁分发信任 | 操作系统和浏览器厂商的根证书计划 | 你的管理员 |
| 主要用途 | 公网 HTTPS 端点 | 内部主机和服务 |
| 新容器镜像是否信任 | 通常信任，靠镜像自带的 CA 证书包 | 不信任：必须显式添加 |
| 例子 | 链到公共可信根的 Let's Encrypt 证书链 | FreeIPA 集成根 CA |

私有 CA 提供的 TLS 在密码学上同样强。区别在于**信任如何分发**，而不在加密强度。公共 CA 不能为任意内部私有名称签发证书；公开注册的域名只要端点能通过验证，就可以获得公共证书。为公开网站申请 Let's Encrypt 证书、为本地开发生成自签名证书的命令，见 [[linux-tls-certificates-in-practice_zh|VI.B.02 TLS 证书实践]]。

## 7. 信任库与 CA 服务器

**信任库**是一组用于验证的受信任证书。**CA 服务器**持有（或能够使用）签名密钥，并按策略签发证书。两者是不同的东西：

- Rocky Linux 的 `ca-certificates` 软件包提供的是受信任 CA 的**证书**，而不是它们的私钥。安装它不会产生一个颁发机构。
- 把 CA 证书挂载进 Pod，并不会让 Pod 变成 CA。

Rocky Linux 10 中的位置：

```text
/etc/pki/ca-trust/source/anchors/                   # 本地添加的信任锚（输入）
/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem   # 生成的证书包（输出）
/etc/pki/tls/certs/ca-bundle.crt                    # 指向该证书包的兼容符号链接
```

不要直接编辑 `extracted/` 下生成的文件，而是添加信任锚后重新生成：

```bash
# Rocky Linux / RHEL
sudo install -m 0644 ./my-root-ca.crt /etc/pki/ca-trust/source/anchors/my-root-ca.crt
sudo update-ca-trust extract
trust list --filter=ca-anchors | grep -A3 -i 'my root'

# Ubuntu / Debian（每个 .crt 文件只放一张 PEM 证书；证书包需先拆分）
sudo install -m 0644 ./my-root-ca.crt /usr/local/share/ca-certificates/my-root-ca.crt
sudo update-ca-certificates
```

添加私有根证书的规则：

- **第一份副本必须经过认证。** 谁控制了你安装的那份副本，谁就控制了之后所有信任它的东西。要通过已认证的渠道获取（主机密钥已核对的 SSH、虚拟机控制台），并把它的 SHA-256 指纹与在 CA 主机上读到的指纹比对。绝不要信任刚从未经验证的 HTTPS 下载的文件。FreeIPA 的具体步骤见 [[freeipa-certificate-authority_zh#5. 建立对 IdM CA 的初始信任|VI.E.08 FreeIPA 证书颁发机构]]。
- **系统级信任会扩大机器信任的范围。** 只在批准的主机上添加；不需要广泛信任时，优先使用应用级信任。
- **应用可能不使用操作系统信任库**：Java 有自己的信任库，Python 的 `certifi` 自带根证书，许多工具接受显式指定的 CA 文件。这在容器中尤其重要（见 [[kubernetes-trust-freeipa-ca_zh|VI.F.01 Kubernetes：信任 FreeIPA CA]]）。
- 加入 FreeIPA 的主机会自动获得 IdM CA（见[[freeipa-client-enrollment_zh|VI.E.05 客户端注册]]），不要再手工添加信任锚。

## 8. 吊销与有效期

- **吊销**是 CA 在证书到期前宣布其无效（密钥泄露、人员离职）。客户端通过 **CRL**（已签名的吊销序列号列表）或 **OCSP**（在线查询）得知。检查往往是“失败即放行”，因此吊销的实际效果比看上去弱。公共 Web PKI 正在转向 CRL：CA/浏览器论坛已规定公共可信 TLS 证书必须提供 CRL，OCSP 改为可选。
- **缩短有效期**是限制损害的主要手段。根据 CA/浏览器论坛 SC-081 投票，公共可信 TLS 证书**自 2026 年 3 月 15 日起最长 200 天**，2027 年 3 月 15 日降至 100 天，2029 年 3 月 15 日降至 47 天。请自动化续期（ACME）。这些限制不适用于私有 PKI 和 S/MIME，后两者有各自的规则（CA/B 论坛 S/MIME 基线要求，自 2023 年 9 月 1 日起生效）。
- **SSH** 没有 CRL：被吊销的密钥和证书列入**密钥吊销列表（KRL）**（见 [[ssh-host-and-user-keys_zh#9. SSH 证书|VI.D.01 SSH 证书]]）。

## 9. 文件与编码

| 对象 / 文件 | 常见文件名 | 内容 | 是否保密 |
|---|---|---|---|
| CA 私钥 | `ca.key`（FreeIPA 把它放在 Dogtag 的 NSS 数据库中，不是单独文件） | 颁发机构的签名密钥 | **是，极其敏感** |
| CA 证书 | `ca.crt` | CA 身份、公钥、签名 | 否，但分发时须保证完整性 |
| 服务器 / 用户私钥 | `server.key`、`tls.key` | 持有者的私钥，最好加密 | **是**：权限 `0600`，绝不放进 Git 或邮件 |
| 服务器 / 用户证书 | `server.crt`、`tls.crt`、`.cer`、`.pem`、`.der` | 身份、公钥、有效期、签发者签名 | 否 |
| CSR | `server.csr` | 公钥 + 申请的身份，自签名 | 否；须保护其完整性 |
| 证书链 / CA 证书包 | `chain.pem`、`ca-bundle.crt` | 中间 CA 证书，有时含根证书 | 否；须防止未经授权的修改 |
| 完整链 | `fullchain.pem` | 叶证书后接中间证书 | 否 |
| PKCS#12 | `.p12`、`.pfx` | 私钥 + 叶证书 + 证书链，口令保护 | 含私钥时（通常都含）**是** |
| PKCS#7 | `.p7b`、`.p7c` | 仅证书 | 否 |
| OpenSSH 公钥 | `.pub` | 一行：`ssh-ed25519 AAAA… comment` | 否 |
| OpenSSH 私钥 | `id_ed25519` | `BEGIN OPENSSH PRIVATE KEY` | **是**：`0600` |

PEM 是夹在 `-----BEGIN <LABEL>-----` 和 `-----END <LABEL>-----` 之间、经过 Base64 编码的 DER（RFC 7468）；DER 是二进制形式。**内容由标签决定，而不是由扩展名决定。**

| PEM 标签 | 内容 |
|---|---|
| `CERTIFICATE` | X.509 证书 |
| `CERTIFICATE REQUEST` | CSR |
| `PRIVATE KEY` / `ENCRYPTED PRIVATE KEY` | PKCS#8 私钥（未加密 / 加密） |
| `RSA PRIVATE KEY` / `EC PRIVATE KEY` | 旧式密钥格式（可能带有 `Proc-Type: 4,ENCRYPTED`） |
| `PUBLIC KEY` | 仅公钥 |

```bash
grep -- '-----BEGIN' somefile.pem       # 列出一个 PEM 文件里实际有什么
```

## 10. 用 OpenSSL 检查证书

```bash
# 可读的完整输出
openssl x509 -in certificate.pem -noout -text

# Subject、Issuer、SAN、有效期、SHA-256 指纹
openssl x509 -in certificate.pem -noout -subject -issuer -ext subjectAltName \
  -dates -fingerprint -sha256

# openssl x509 只显示证书包中的第一张证书。列出全部：
openssl crl2pkcs7 -nocrl -certfile bundle.pem | openssl pkcs7 -print_certs -noout

# 只针对你指定的根证书验证。
# 不加 -no-CApath -no-CAstore 时，OpenSSL 还会信任系统信任库，可能错误地报告 OK。
openssl verify -no-CApath -no-CAstore -CAfile trusted-root.pem \
  -untrusted chain.pem certificate.pem

# 同时检查用途和身份
openssl verify -no-CApath -no-CAstore -CAfile trusted-root.pem -untrusted chain.pem \
  -purpose sslserver -verify_hostname host.idm.example.com certificate.pem
openssl verify -no-CApath -no-CAstore -CAfile trusted-root.pem -untrusted chain.pem \
  -purpose smimesign -verify_email alice@uni.example certificate.pem
#   名称不对   -> error 62 hostname mismatch / error 63 email address mismatch
#   用途不对   -> error 26 unsuitable certificate purpose

# 这个私钥属于这张证书吗？（两个哈希必须相同）
openssl x509 -in certificate.pem -noout -pubkey | openssl sha256
openssl pkey -in private-key.pem -pubout       | openssl sha256

# N 秒后是否仍然有效？（退出码 0 = 是，1 = N 秒内到期）
openssl x509 -in certificate.pem -noout -checkend 2592000     # 30 天

# PKCS#12：不导出私钥即可检查；列出其中的证书
openssl pkcs12 -in bundle.p12 -info -noout          # 旧式 RC2-40 文件需加 -legacy
openssl pkcs12 -in bundle.p12 -nokeys | grep -E '^(subject|issuer)'
```

`openssl verify` 执行 RFC 5280 路径验证。用途和身份**只在你要求时**才检查（`-purpose`、`-verify_hostname`、`-verify_email`）。浏览器、邮件客户端和 TLS 库会自行完成这些检查。

## 11. 小结

```text
证书          = 签发者签名的绑定：身份 + 公钥 + 约束 + 有效期
CSR           = 公钥 + 申请的身份，签名只用于证明持有密钥
CA 策略检查   = 真正决定身份的一步（图中的 ⑦）
证书链        = 从叶证书到本地配置的信任锚的验证路径
信任锚        = 你在认证副本之后有意安装的根证书
信任库        = 你信任的证书；CA 服务器 = 签发证书的密钥 + 策略
吊销          = CRL / OCSP（X.509）、KRL（SSH）；短有效期限制损害
```

下一步：客户端在连接过程中如何使用这些内容，见 [[tls-handshake-and-verification_zh|VI.B.01 TLS 握手与验证]]。
