---
title: "VI-A-04 PKI 与 X.509 证书"
unlisted: true
permalink: infra/cryptography_and_certificates/pki_and_x509_certificates_zh
---

[[pki-and-x509-certificates_en|VI-A-04 English]] · [[security/pki/index|VI-A 密码学与 PKI]] · [[identity-and-pki-overview_zh|VI-A-01 身份与 PKI 总览]]

签名只能证明*某把*密钥签过某样东西（[[cryptography-fundamentals_zh|VI-A-02 密码学基础]]）。

这一篇回答下一个问题：**凭什么相信一个公钥属于某台服务器、某个人或某个服务？**答案是**证书**：一张签了名的卡片，就像身份证，上面写着“这把密钥属于这个名字”。

这一篇讲谁来签发证书（证书颁发机构）、X.509 证书里有什么、怎样根据申请（CSR）签发一张证书、证书链以及怎样检查它、受信任签发者的名单、吊销证书、文件格式，以及查看这一切的 OpenSSL 命令。证书在真实连接里怎样使用，见 [[tls-handshake-and-verification_zh|VI-B-01 TLS 握手与验证]]；我们环境里负责签发证书的 FreeIPA CA，见 [[freeipa-certificate-authority_zh|VI-E-08 FreeIPA 证书颁发机构]]。

## 1. 为什么单有公钥还不够

公钥可以随便分发，但攻击者可以把 Bob 的公钥**偷换**成自己的。如果 Alice 不检查就接受，她就会把消息加密给攻击者，或者把攻击者的签名当成 Bob 的。没有这一步检查，加密照样“能用”：只不过你得到的是一条通往错误对象的私密线路。所以必须有东西把一把密钥和一个身份绑在一起：

| 信任怎样建立 | 谁在用 | 绑定从哪里来 |
|---|---|---|
| 带证书颁发机构的 PKI | TLS、S/MIME、代码签名、FreeIPA | 一个你已经信任的 CA 对（身份，密钥）签名 |
| 第一次信任，之后记住（TOFU 加固定） | 默认的 SSH 主机密钥 | 记住第一次看到的密钥；之后有任何变化就报警 |
| 通过另一条渠道核对的密钥 | SSH `authorized_keys`、从控制台读出的指纹 | 管理员用别的办法核对过 |
| SSH CA | 很多台 SSH 机器 | SSH CA 对（principal，密钥，有效日期）签名 |
| 信任网 | OpenPGP | 其他用户的签名 |

**证书颁发机构（CA）**是做这种绑定的受信任方，就像护照办公室。它签发一张证书，把一个身份（DNS 名、电子邮件地址）和一个公钥绑在一起，核查申请人时按它自己的规则办事。**PKI**（public key infrastructure，公钥基础设施）是围绕它的整套体系：签发者、证书、受信任的根、规则、保管密钥、续期和吊销。

CA **不**转发流量，也不加密消息。它在任何人通信*之前*建立对身份的信任。证书签发之后，程序自己检查它，不用每次连接都去联系 CA（检查证书是否已吊销可能需要额外信息，第 8 节）。

## 2. X.509 证书里有什么

证书是一块**由签发者签了名**的数据（`TBSCertificate`，即“待签名部分”）。它把一个**公钥**和一个**身份**以及一些限制绑在一起。证书里从不包含私钥。

| 字段 / 扩展 | 含义 |
|---|---|
| Subject / Issuer | 持有者和签名 CA 的完整名称（可分辨名称，DN） |
| Subject Public Key Info | 持有者的**公钥**和算法 |
| 序列号 | 在同一个签发者内唯一；吊销列表里用它 |
| 有效期（notBefore / notAfter） | 证书可以被接受的起止日期 |
| 使用者备用名称（SAN） | 真正被检查的身份：TLS 用 `dNSName` / IP，S/MIME 用 `rfc822Name`（邮件地址）。CN 已经不再用来匹配主机名（RFC 9525） |
| Basic Constraints | `CA:TRUE`（可以签发证书，可选 `pathlen`）或 `CA:FALSE`（终端证书） |
| Key Usage | 比如 `digitalSignature`、`keyEncipherment`、`keyAgreement`、`keyCertSign`、`cRLSign` |
| 扩展密钥用法（EKU） | 比如 `serverAuth`、`clientAuth`、`emailProtection` |
| 使用者 / 颁发机构密钥标识符（SKI / AKI） | 帮助拼出证书链：一张证书的 AKI 等于它签发者的 SKI |
| CRL 分发点、颁发机构信息访问（AIA） | 去哪里找吊销信息和签发者的证书 |
| 证书策略 | 这张证书是按 CA 的哪套规则（核查得多仔细）签发的 |
| 签名算法 + 签名 | 签发者对上面全部内容的签名 |

**CA 证书**也是一张 X.509 证书，带有 `CA:TRUE` 和 `keyCertSign`。它的公钥用来检查这个 CA 签发的证书。**叶证书**（终端证书）标识一台服务器、一个用户或一个服务，不能再签发别的证书。

记住：**证书不是签名。**它是*包含*一个签名的文件。CSR 是申请者对自己签了名的声明；证书是签发者对持有者签了名的声明。

## 3. 签发过程逐步拆解

下图把每个密钥、消息（M）和签名（σ）都只画一次，分成三个部分。这一节走一遍 A 部分，也就是证书：步骤 ① 到 ⑨，加上客户端的检查 T6。B 部分接着画 TLS 握手，步骤 T1 到 T9（[[tls-handshake-and-verification_zh#2. TLS 1.3 握手|VI-B-01 TLS 笔记]]）。C 部分画一次 SSH 登录，步骤 S1 到 S9（[[ssh-host-and-user-keys_zh#2. 会话建立的每一步|VI-D-01 SSH 笔记]]）。

![VI-A-05 一张图看懂 PKI、TLS 与 SSH：A 部分证书 ①–⑨，B 部分 TLS 1.3 握手 T1–T9，C 部分 SSH 登录 S1–S9（英文）](pki_keys_signatures_certificates.svg)

| 步骤 | 谁 | 发生什么 | 实验命令 |
|---|---|---|---|
| ① | CA | 生成 CA 密钥对；公钥由私钥算出来（只能单向算） | `openssl genpkey … -out ca.key` |
| ② | CA | CA 对自己的 `TBSCertificate` M₀ 签名（issuer = subject，`CA:TRUE`）：`ca.crt` 是**自签名**的 | `openssl req -x509 -new -key ca.key …` |
| ③ | 客户端管理员 | 通过**一条独立的、可信的渠道**把 `ca.crt` 装成受信任的根。自签名本身只证明它没被改过；信任来自“安装”这个动作 | 复制到信任库，或用 `-CAfile` |
| ④ | 服务器 | 生成服务器密钥对；`server.key` 从不离开服务器 | `openssl genpkey … -out server.key` |
| ⑤ | 服务器 | 服务器对自己的 `CertificationRequestInfo` M₁（subject、公钥、申请的 SAN）签名：这就是 **CSR** | `openssl req -new -key server.key …` |
| ⑥ | CA | 检查 CSR 签名：只证明**申请者持有** `server.key`，别的什么都不证明。CSR 的签名不会被复制进证书 | `openssl req -in server.csr -verify -noout` |
| ⑦ | CA | **身份和规则检查**：申请者有权使用这个名字和 SAN 吗？真正的 CA 会核查域名或组织；FreeIPA 检查 Kerberos principal；实验里跳过 | （策略） |
| ⑧ | CA | 拼出一个**新的** `TBSCertificate` M₂：序列号、有效日期、issuer = CA 的 subject、AKI = CA 的 SKI，subject 和公钥从 CSR 复制，扩展由 CA 来选 | `-CAcreateserial -days -extfile` |
| ⑨ | CA | 用 CA 私钥对 M₂ 签名，得到 `server.crt`，再交还给服务器 | `-CA ca.crt -CAkey ca.key` |
| T6 | 客户端 | 用信任名单里 CA 的公钥检查 CA 对 M₂ 的签名，再做证书链的其余检查（第 5 节） | `openssl verify -CAfile ca.crt server.crt` |

这张图讲清楚了三点：

- **⑥ 证明谁持有密钥，⑦ 决定身份。**任何人都能为任何名字做出一份有效的 CSR。只有 CA 的检查能把冒名者拦下来，就像谁都能填护照申请表，但办公室会查你的出生证明。
- **证书里写什么由 CA 决定。**除非加上 `-copy_extensions`，`openssl x509 -req` 会忽略 CSR 里申请的扩展；FreeIPA 同样会改写 subject（第 4 节）。
- **签名签了两次，TLS 客户端再倒着检查两次。**服务器先给自己的申请签名（⑤），CA 再给证书签名（⑨）。握手时，客户端先检查 CA 的签名（T6），从而得到一把可以信任的服务器公钥，再用这把公钥检查服务器的签名（T7）。第二个签名不是 CSR 上的那个，那个在 ⑥ 里已经被 CA 用掉了：服务器每次握手都会用同一把私钥重新签一次（T5）。SSH 没有证书要先检查，所以每个方向签一次、查一次就够了（服务器是 S4 和 S5，用户是 S7 和 S8）。

### 3.1 实验：用 OpenSSL 建一个私有 CA 并签发一张服务器证书

下面在一个用完即删的目录里用 OpenSSL 3.5 重现上图。它只演示原理：真正的 CA 会把私钥离线保存或放进 HSM，而 FreeIPA 会替你做完这一切。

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

# T6 只针对这个根证书验证，并检查用途和名称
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

正常的做法：

1. 申请者**在自己的机器上**生成密钥对。
2. 申请者创建一份 **CSR**（PKCS#10）：公钥加上想要的身份，用自己的私钥签名。这个签名只**证明申请者持有这把密钥**；关于申请者是谁，它什么也不证明。
3. CA 按**它自己的**规则核查身份（对某个邮箱或域名的控制权，FreeIPA 里的 Kerberos principal）。它可以忽略或改写申请的字段。
4. CA 签发证书，并提供中间证书。
5. 申请者把签发的证书和从未离开自己机器的私钥配在一起用。

**CA 需要的是 CSR，从来不是私钥。**CSR 本身还不是受信任的证书。

有些提供方会**替你生成密钥**，交给你一个密钥文件或 `.p12`（[[smime-email-encryption_zh|VI-A-06 S/MIME]] 里的大学邮件证书就是例子）。这种做法可以接受，但你得到的保证会有所不同：

- **加密密钥**：提供方生成密钥时，往往也留一份副本（**密钥托管**，key escrow），这样你丢了密钥，机构还能恢复加密邮件。这可能是有意为之。
- **签名密钥**：除你以外的人曾经拿到过私钥，这会**削弱不可否认性**，也就是“你无法否认是你签的”。能选的话，用一张基于 CSR、密钥由你自己生成的签名证书。
- **实际操作**：包含密钥的下载文件和密钥本身一样敏感。导入之后删掉多余的副本。

## 5. 证书链与路径验证

```text
根 CA 证书（自签名；之所以可信，仅仅因为它被安装为信任锚）
   │  根私钥签名 ▼
中间 CA 证书（CA:TRUE, pathlen:0, keyCertSign）
   │  中间 CA 私钥签名 ▼
叶证书 / 终端实体证书（CA:FALSE, EKU serverAuth 或 emailProtection）
   └─ 身份（SAN）+ 持有者的公钥
```

根通常签发中间证书，中间证书再签发终端证书（叶证书）。像 FreeIPA 根这样的私有 CA 常常直接签发叶证书。它就像一串介绍人：你信任根，根为中间担保，中间再为服务器担保。第 3 节的图在 T4 下面画出了这条更长的链。

检查的一方从叶证书出发，**拼出**一条通往它已有的受信任根的路径（服务器发来叶证书和中间证书；根来自本地名单），然后**检查**这条路径（RFC 5280）：

1. 每个签名都能用签发者的公钥检查通过。
2. 检查的那一刻，每张证书都在有效日期之内（所以时钟很重要）。
3. 每个签发者都有 `CA:TRUE` 和 `keyCertSign`，并且遵守它的 `pathlen` 和名称限制。
4. 叶证书的 Key Usage 和 EKU 允许这种用途：S/MIME 签名证书不是 TLS 服务器证书。
5. 按检查方规则的要求，没有证书被吊销（CRL / OCSP）。
6. **在应用里**：身份必须匹配。TLS 中，你连接的主机名必须在 SAN `dNSName` 里；S/MIME 中，`From:` 地址必须在 SAN `rfc822Name` 里。

由此可以得出：

- **根之所以可信，是因为它被作为信任锚安装了进来**（操作系统名单、浏览器、Java 信任库、公司策略），而不是因为它给自己签了名。谁都能给自己的证书签名。服务器在握手时发来自己的根，并不会让客户端信任它。
- **服务器必须发送它的中间证书。**客户端就算信任正确的根，少了一张中间证书也会失败。
- **每个 CA 自己保管自己的私钥。**证书持有者永远看不到它。

## 6. 公共 CA 与私有 CA

| | 公共 Web PKI | 私有 PKI（如 FreeIPA） |
|---|---|---|
| 谁来分发信任 | 操作系统和浏览器厂商运营的根证书计划 | 你的管理员 |
| 主要用途 | 公网 HTTPS 网站 | 内部机器和服务 |
| 全新的容器镜像是否信任它 | 通常信任，靠镜像自带的 CA 名单 | 不信任：你得自己添加 |
| 例子 | 链到公共可信根的 Let's Encrypt 证书链 | FreeIPA 内置的根 CA |

私有 CA 提供的 TLS 一样强。区别在于**信任怎样分发**，而不在加密。公共 CA 不能为你随便起的内部私有名字签发证书；公开注册的名字，只要 CA 能核查服务器，就能拿到公共证书。为公开网站申请 Let's Encrypt 证书、为本地开发生成自签名证书的命令，见 [[linux-tls-certificates-in-practice_zh|VI-B-02 TLS 证书实践]]。

## 7. 信任库与 CA 服务器

**信任库**是你检查别人时所信任的一组证书。**CA 服务器**持有（或能使用）签名密钥，并按规则签发证书。两者是不同的东西，就像一份受信任的护照办公室名单和护照办公室本身：

- Rocky Linux 的 `ca-certificates` 软件包提供的是受信任 CA 的**证书**，不是它们的私钥。装上它并不会多出一个签发者。
- 把 CA 证书放进 Pod，不会让 Pod 变成 CA。

Rocky Linux 10 里的位置：

```text
/etc/pki/ca-trust/source/anchors/                   # 本地添加的信任锚（输入）
/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem   # 生成的证书包（输出）
/etc/pki/tls/certs/ca-bundle.crt                    # 指向该证书包的兼容符号链接
```

永远不要直接编辑 `extracted/` 下生成的文件。添加根证书，然后重新生成：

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

- **第一份副本必须核实过。**谁控制了你装的那份副本，谁就控制了之后所有信任它的东西。要通过你已经信任的渠道获取（主机密钥核对过的 SSH、虚拟机控制台），并把它的 SHA-256 指纹和在 CA 机器上读到的指纹比对。绝不要信任一个刚通过 HTTPS 下载、却没核实过的文件。FreeIPA 的步骤见 [[freeipa-certificate-authority_zh#5. 建立对 IdM CA 的初始信任|VI-E-08 FreeIPA 证书颁发机构]]。
- **在整台机器上添加信任，会扩大这台机器信任的范围。**只在批准过的机器上添加；不需要大范围信任时，只给那一个应用设置信任。
- **应用可能不看操作系统的名单**：Java 用自己的信任库，Python 的 `certifi` 自带根证书，很多工具接受你指定的 CA 文件。这在容器里很重要（[[kubernetes-trust-freeipa-ca_zh|VI-F-01 Kubernetes：信任 FreeIPA CA]]）。
- 加入 FreeIPA 的机器会自动拿到 IdM CA（[[freeipa-client-enrollment_zh|VI-E-05 客户端注册]]）；在这些机器上不要再手动添加。

## 8. 吊销与有效期

- **吊销**（revocation）是指 CA 在证书到期前宣布它作废（密钥泄露、有人离职）。程序通过 **CRL**（签了名的、已吊销序列号的列表）或 **OCSP**（在线查询）得知。如果无法完成检查，程序往往照样继续，所以吊销实际上比看起来弱。公共网络正在转向 CRL：CA/浏览器论坛已经规定，公共可信的 TLS 证书必须提供 CRL，OCSP 改为可选。
- **短有效期**是限制损害的主要办法。按照 CA/浏览器论坛 SC-081 投票，公共可信 TLS 证书**自 2026 年 3 月 15 日起最长 200 天**，2027 年 3 月 15 日降到 100 天，2029 年 3 月 15 日降到 47 天。把续期自动化（ACME）。这些限制不适用于私有 PKI 和 S/MIME，它们有自己的规则（CA/B 论坛 S/MIME 基线要求，自 2023 年 9 月 1 日起生效）。
- **SSH** 没有 CRL：被吊销的密钥和证书放进**密钥吊销列表（KRL）**（见 [[ssh-host-and-user-keys_zh#9. SSH 证书|VI-D-01 SSH 证书]]）。

## 9. 文件与编码

| 对象 / 文件 | 常见文件名 | 内容 | 是否保密 |
|---|---|---|---|
| CA 私钥 | `ca.key`（FreeIPA 把它放在 Dogtag 的 NSS 数据库里，不是单独的文件） | 签发者的签名密钥 | **是，极其敏感** |
| CA 证书 | `ca.crt` | CA 身份、公钥、签名 | 否，但要确保途中没人能把它掉包 |
| 服务器 / 用户私钥 | `server.key`、`tls.key` | 持有者的私钥，最好加密 | **是**：权限 `0600`，绝不放进 Git 或邮件 |
| 服务器 / 用户证书 | `server.crt`、`tls.crt`、`.cer`、`.pem`、`.der` | 身份、公钥、有效期、签发者签名 | 否 |
| CSR | `server.csr` | 公钥 + 申请的身份，由申请者签名 | 否；要确保它没被改过 |
| 证书链 / CA 证书包 | `chain.pem`、`ca-bundle.crt` | 中间 CA 证书，有时也有根证书 | 否；防止它被未经批准地修改 |
| 完整链 | `fullchain.pem` | 叶证书，后面跟着中间证书 | 否 |
| PKCS#12 | `.p12`、`.pfx` | 私钥 + 叶证书 + 证书链，用口令保护 | 里面有密钥时（通常都有）**是** |
| PKCS#7 | `.p7b`、`.p7c` | 只有证书 | 否 |
| OpenSSH 公钥 | `.pub` | 一行：`ssh-ed25519 AAAA… comment` | 否 |
| OpenSSH 私钥 | `id_ed25519` | `BEGIN OPENSSH PRIVATE KEY` | **是**：`0600` |

PEM 就是把 DER 写成 Base64 文本，夹在 `-----BEGIN <LABEL>-----` 和 `-----END <LABEL>-----` 两行之间（RFC 7468）；DER 是二进制形式。**文件内容是什么要看标签，不看文件后缀。**

| PEM 标签 | 内容 |
|---|---|
| `CERTIFICATE` | X.509 证书 |
| `CERTIFICATE REQUEST` | CSR |
| `PRIVATE KEY` / `ENCRYPTED PRIVATE KEY` | PKCS#8 私钥（未加密 / 加密） |
| `RSA PRIVATE KEY` / `EC PRIVATE KEY` | 旧式密钥格式（可能带有 `Proc-Type: 4,ENCRYPTED`） |
| `PUBLIC KEY` | 只有公钥 |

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

`openssl verify` 做 RFC 5280 的证书链检查。证书是干什么用的、属于谁，**只有你要求时**才检查（`-purpose`、`-verify_hostname`、`-verify_email`）。浏览器、邮件程序和 TLS 库会自己做这些检查。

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

下一步：程序在连接过程中怎样使用这一切，见 [[tls-handshake-and-verification_zh|VI-B-01 TLS 握手与验证]]。
