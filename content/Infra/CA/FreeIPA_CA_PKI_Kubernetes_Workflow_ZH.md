# 证书颁发机构（CA）、FreeIPA 与 Kubernetes

**从公钥基础设施（PKI）到 Pod 集成，理解证书签发与 TLS 验证的完整流程**

本文以运行在 Proxmox 上的 Rocky Linux 9 虚拟机为例。FreeIPA 使用集成 CA，DNS 沿用现有服务，Kubernetes 集群单独管理。涉及集群部署工具时，以 Kubespray 为例。文中的名称和地址均为虚构示例，使用时请替换为实际值。这里介绍的 PKI 原理也适用于 FreeIPA 以外的系统。所有命令均为操作示例，尚未在你的集群上实测。

英文原文修订于 2026 年 12 月 1 日，本次修订核对并更正了命令参数，补充了遗漏的步骤。变更清单及各阶段的说明见 `FreeIPA_CA_Workflow_Explained.md`，单页流程图见 `FreeIPA_CA_Kubernetes_Workflow_A3.svg`。

## 目录

1. [为什么需要 CA](#1-为什么需要-ca)
2. [密钥、签名、证书与证书签名请求](#2-密钥签名证书与证书签名请求)
3. [证书链与信任库](#3-证书链与信任库)
4. [TLS 通信全流程](#4-tls-通信全流程)
5. [Rocky Linux 和 FreeIPA 各自提供什么 CA](#5-rocky-linux-和-freeipa-各自提供什么-ca)
6. [安装 FreeIPA 并创建 CA](#6-安装-freeipa-并创建-ca)
7. [分发并验证 CA 证书](#7-分发并验证-ca-证书)
8. [Kubernetes Pod 作为 TLS 客户端](#8-kubernetes-pod-作为-tls-客户端)
9. [LDAP、Keycloak、SSSD 与 JupyterHub](#9-ldapkeycloaksssd-与-jupyterhub)
10. [Kubernetes 工作负载作为 TLS 服务器](#10-kubernetes-工作负载作为-tls-服务器)
11. [独立的 Kubernetes CA 与其他信任体系](#11-独立的-kubernetes-ca-与其他信任体系)
12. [证书生命周期与生产运维](#12-证书生命周期与生产运维)
13. [故障排查与部署清单](#13-故障排查与部署清单)
14. [总结与参考资料](#14-总结与参考资料)

---

## 1. 为什么需要 CA

假设一个 Pod 要连接 `https://ipa01.hpc.example.org`。这次通信需要满足三个条件。

- **机密性**：第三方无法读取传输内容。
- **完整性**：第三方篡改传输内容时，通信双方能够发现。
- **身份认证**：Pod 能确认远端确实是它要访问的 FreeIPA 服务器，能够识别冒充者。

仅靠加密无法确认服务器身份。攻击者也可以出示自己的公钥，与不知情的客户端建立加密连接。因此，客户端需要一种可靠的方法，确认某个公钥确实属于指定名称的服务器。

**证书颁发机构（Certificate Authority，CA）** 负责为这种对应关系作证。CA 按照签发策略对证书签名，将某个身份（例如 DNS 名称）与公钥绑定。客户端信任这个 CA，就有了验证这种绑定关系的依据。**公钥基础设施（Public Key Infrastructure，PKI）** 的范围更广，涵盖 CA、证书、信任锚、相关策略，以及密钥管理、证书续期和吊销。

CA 通常不转发业务流量，也不逐条加密消息。它的作用是在通信开始前，为身份验证提供可信依据。证书签发后，客户端通常可以在本地验证，无需每次连接都联系 CA。检查证书是否已被吊销时，则可能需要额外的信息。

## 2. 密钥、签名、证书与证书签名请求

### 2.1 密钥对与数字签名

一个密钥对包含一把需要妥善保管的私钥，以及一把可以分发的公钥。签名方用私钥生成数字签名，验证方用对应的公钥验证签名。

签名和验证使用的数据如下。

```text
签名方：数据 + 签名方的私钥 → 数字签名
验证方：数据 + 数字签名 + 签名方的公钥 → 签名有效或无效
```

签名本身不会加密数据，因此不能保证机密性。通过验证的签名表明，签名方持有对应的私钥，且签名所覆盖的数据没有被篡改。至于签名方究竟是谁，还取决于验证方通过什么途径确认这个公钥可信。

现代 TLS 通常使用非对称密码技术来验证端点身份并建立双方共享的会话秘密，再使用带认证的对称加密保护应用数据。在 TLS 1.3 中，服务器通常用与证书配对的私钥对握手数据签名。后续业务流量使用协商出的会话密钥加解密。

### 2.2 六种容易混淆的对象

| 对象 | 常见文件名 | 内容 | 是否需要保密 |
|---|---|---|---|
| CA 私钥 | 示意名称 `ca.key` | CA 用于签发证书的私钥 | **是，极其敏感** |
| CA 证书 | `ca.crt` | CA 的身份、公钥和证书签名 | 否，但分发时必须保证完整性 |
| 服务器私钥 | `server.key`、`tls.key` | 服务器自己的私钥 | **是** |
| 服务器证书 | `server.crt`、`tls.crt` | 服务器身份、公钥、有效期和签发者的签名 | 否 |
| 证书签名请求（CSR） | `server.csr` | 申请的身份、公钥和申请方持有对应私钥的证明 | 通常不需要，但须保护请求的完整性 |
| CA 证书包 | `ca-bundle.crt` | 多张 CA 证书 | 否，但须防止未经授权的修改 |

仅凭扩展名无法确定文件的实际内容或编码。FreeIPA 通常通过 Dogtag 和 NSS 管理其内部 CA 的私钥，因此一般找不到一个单独存放的 `ca.key` 文件。

TLS 服务器证书采用 X.509 结构，通常包含主体（subject）、签发者（issuer）、序列号、有效期、公钥、密钥用途、扩展密钥用途、主体备用名称（Subject Alternative Name，SAN）和签发者的签名。现代客户端依据 SAN 验证主机名，不能仅凭通用名称（Common Name，CN）可靠地完成验证。

CA 证书同样采用 X.509 结构，但带有 CA 专用的约束，例如 `CA:TRUE`，并声明相应的密钥用途。验证方使用其中的公钥，校验该 CA 所签发证书上的签名。

### 2.3 一张证书是怎样签发的

```mermaid
sequenceDiagram
    participant S as 服务器（证书申请方）
    participant CA as 证书颁发机构
    participant C as TLS 客户端
    Note over S: 生成服务器私钥和公钥
    S->>CA: 提交 CSR，包含公钥和申请的身份
    Note over CA: 核验申请方及其申请的身份，检查签发策略
    Note over CA: 用 CA 私钥签发证书
    CA-->>S: 返回已签发的服务器证书
    Note over S: 服务器私钥保留在本地
    Note over C: 通过独立渠道获取可信的 CA 证书
    C->>S: 发起 TLS 连接
    S-->>C: 出示证书，并证明持有对应的服务器私钥
    Note over C: 验证信任链、主机名和握手签名
```

申请方只向 CA 提交 CSR，服务器私钥由申请方自行保管。CSR 自身的签名证明申请方持有对应的私钥。CA 还要另行确认该申请方有权使用所申请的身份。客户端不能把 CSR 当作已经受信任的服务器证书。

## 3. 证书链与信任库

### 3.1 根 CA 与中间 CA

```mermaid
flowchart TD
    R["根 CA 证书（信任锚）"] -->|签发| I["中间 CA 证书"]
    I -->|签发| L["服务器叶证书"]
    R2["独立的 FreeIPA 根 CA"] -->|本例中直接签发| L2["FreeIPA HTTPS 证书"]
```

根 CA 通常使用自签名证书。中间 CA 的证书由上级 CA 签发，它可以在证书约束允许的范围内继续签发证书。位于证书链末端的**叶证书**用于标识通信端点，没有签发其他证书的权限。

根证书上的自签名本身不会使它获得信任。管理员通过安全途径将根证书安装为客户端的信任锚，才建立了这份信任。即使服务器在 TLS 握手中发来了根证书，客户端也不会仅凭这一点就信任它。

服务器的叶证书由中间 CA 签发时，服务器应一并发送叶证书和构建证书链所需的中间证书。客户端通常已持有根证书。即使客户端信任正确的根，只要服务器漏发了必需的中间证书，验证仍可能失败。

### 3.2 公共 CA 与私有 CA

| 比较项 | 公共 Web PKI | 私有 PKI（例如 FreeIPA） |
|---|---|---|
| 如何分发信任锚 | 操作系统或浏览器厂商通过根证书计划分发 | 由本机构的管理员分发 |
| 主要用途 | 面向公众的 HTTPS 端点 | 内部主机和服务 |
| 新建的 Pod 是否信任 | 取决于镜像或应用自带的公共 CA 证书包 | 通常需要显式添加 CA |
| 示例 | Let's Encrypt 的证书链可追溯到公开受信任的根 CA | FreeIPA 集成根 CA |

私有 CA 同样可以提供高强度的 TLS 加密。两类 PKI 的主要区别在于如何分发信任锚，采用私有 CA 本身不会降低加密强度。公共 CA 无法为任意内部私有名称签发普通的公开受信任 TLS 证书。机构可以为符合条件的端点使用公开注册的域名，并完成相应的验证。

### 3.3 信任库与 CA 服务器各做什么

**信任库（trust store）** 保存验证证书时愿意信任的一组证书。**CA 服务器**持有签名私钥或有权调用该私钥，并按照签发策略颁发证书。

Rocky Linux 的 `ca-certificates` 软件包提供一组受信任的 CA 证书，其中没有这些 CA 的签名私钥。安装软件包不会赋予系统签发证书的能力。同理，把 CA 证书挂载到 Pod，也只是给 Pod 提供了验证对端身份的材料。

Rocky Linux 通常使用以下路径。

```text
/etc/pki/tls/certs/ca-bundle.crt                  # 系统 CA 证书包的兼容路径（符号链接）
/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem  # 上述符号链接指向的自动生成文件
/etc/pki/ca-trust/source/anchors/                 # 本地添加的信任锚放在这里，作为生成证书包的输入
```

新增信任锚时，把证书放入 `source/anchors/`，然后运行 `update-ca-trust` 重新生成证书包。不要直接编辑 `extracted/` 下自动生成的文件。

应用可能读取操作系统的信任库，也可能使用专用信任库（如 Java）、自带的根证书包（如 Python 的 certifi），或者显式指定的 CA 文件。在容器中配置证书时，需要确认应用实际读取的是哪一处。

## 4. TLS 通信全流程

以下以 Kubernetes Pod 通过 HTTPS 访问 FreeIPA 为例。这里采用常见的单向 TLS，由客户端验证服务器身份，无需客户端证书。

```mermaid
sequenceDiagram
    participant P as Pod 中的应用
    participant DNS as DNS 解析器
    participant F as FreeIPA HTTPS 服务器
    P->>DNS: 解析 ipa01.hpc.example.org
    DNS-->>P: 返回 FreeIPA 的 IP 地址
    P->>F: 建立 TCP 连接，发送 TLS ClientHello（含 SNI 和密钥共享参数）
    F-->>P: 返回 TLS 握手消息、证书链和私钥持有证明
    Note over P: 对照本地信任锚验证证书链，并核对 DNS SAN、有效期和策略
    Note over P,F: 完成密钥协商与握手认证
    P->>F: 发送加密的 HTTP 请求
    F-->>P: 返回加密的 HTTP 响应
    Note over P,F: 应用按需执行身份认证和授权
```

从客户端的角度，一次连接依次涉及以下检查和操作。

1. 解析要访问的 DNS 名称，确认能够连接相应端点。
2. 确认证书链可以追溯到本地信任的 CA，链上各证书的签名有效，并且符合证书约束。
3. 确认当前时间处于证书有效期内。
4. 确认请求的主机名与 SAN 中的 DNS 名称匹配。按 IP 地址连接时，则须与 SAN 中的 IP 地址匹配。
5. 检查证书用途和算法。如果客户端配置为强制检查吊销状态，还须检查吊销信息。
6. 验证服务器确实持有与证书公钥配对的私钥，并完成带有身份认证的握手。
7. 交换加密的应用数据。

CA 私钥始终保留在 CA 一侧，无需发送给 Pod。CA 也无需为每次连接重新签发证书。只要信任一张 CA 证书，客户端就可以验证该 CA 签发的多张叶证书。

**应用还要单独进行授权。** 即使客户端成功验证了 HTTPS 或 LDAPS 端点，该端点仍可拒绝身份未经认证或权限不足的调用方。TLS 握手成功，不能证明调用方是 FreeIPA 用户、属于某个 HPC 项目，或有权访问 CephFS。

### 4.1 单向 TLS 与双向 TLS（mTLS）

| 比较项 | 单向 TLS（验证服务器身份） | 双向 TLS（mTLS） |
|---|---|---|
| 服务器出示证书并证明持有对应私钥 | 是 | 是 |
| 客户端出示证书并证明持有对应私钥 | 通常不需要 | 是 |
| 客户端须信任签发服务器证书的 CA | 是 | 是 |
| 服务器须信任签发客户端证书的 CA | 单向 TLS 不进行客户端证书认证，无此要求 | 是 |
| 应用仍需自行检查权限 | 视应用需要而定 | 视应用需要而定 |

如果 Pod 只需通过 HTTPS 或 LDAPS 连接 FreeIPA，就不必为每个 Pod 签发客户端证书。只有在双方都支持 mTLS，且身份认证方案确实需要双向认证时，才使用 mTLS。

## 5. Rocky Linux 和 FreeIPA 各自提供什么 CA

FreeIPA 在 RHEL 文档中称为 Identity Management（IdM，身份管理）。它集成了 **Dogtag PKI** 证书系统、LDAP、Kerberos 及管理服务。FreeIPA 安装程序可以创建 CA，并为 FreeIPA 的内部服务配置证书 [1–3]。

| 安装模式 | 安装前需要为 CA 做哪些准备 | 适用场景 |
|---|---|---|
| 集成 CA，自签名根证书（默认） | 无需预先准备 CA，安装程序会创建 | 为 HPC 环境建立独立的内部 PKI |
| 集成 CA，由外部 CA 签名（`--external-ca`） | 安排机构现有的 CA 为 FreeIPA 的 CA 证书签名请求（CSR）签名 | 机构的集中式 PKI 策略允许签发下级 CA 证书 |
| 不部署集成 CA（即无 Dogtag CA）。安装程序**没有** `--no-ca` 选项。需同时提供 `--http-cert-file`、`--dirsrv-cert-file`、`--pkinit-cert-file`（或 `--no-pkinit`）和 `--ca-cert-file` 来选择此模式 | 提供适当的外部服务器证书、对应私钥及 CA 证书链 | 机构另有流程管理服务证书的签发 |

采用外部 CA 签名时，FreeIPA 仍然运行 Dogtag，并持有自己的签名私钥。无集成 CA 模式则不运行 Dogtag CA。外部签名模式的安装分两步完成。

1. 运行 `ipa-server-install --external-ca`。如果上级 CA 是 Microsoft AD CS，再加上 `--external-ca-type=ms-cs`。安装程序把 FreeIPA CA 的 CSR 写入 `/root/ipa.csr` 后会暂停。
2. 获准签名的上级 CA 签发证书后，再次运行安装程序。将 `--external-cert-file` 指定两次，分别传入刚签发的 FreeIPA CA 证书和上级 CA 证书链。完整命令为 `ipa-server-install --external-cert-file=/root/ipa.crt --external-cert-file=/root/parent-ca-chain.crt`。

上级 CA 的私钥应始终由上级 CA 保管，切勿交给 FreeIPA。如果机构要求采用这种架构，请严格遵循参考文档 [1] 的步骤。

下面是无集成 CA 模式的安装示例，便于对照。证书文件可以采用 PKCS#12 格式，也可以提供 PEM 证书和相应私钥。安装程序会提示输入私钥 PIN，避免将 PIN 写在命令行上。

```bash
sudo ipa-server-install \
  --hostname=ipa01.hpc.example.org \
  --domain=hpc.example.org \
  --realm=HPC.EXAMPLE.ORG \
  --http-cert-file=/root/ipa01-http.p12 \
  --dirsrv-cert-file=/root/ipa01-ldap.p12 \
  --no-pkinit \
  --ca-cert-file=/root/org-ca-chain.crt
```

HTTP 证书、LDAP 证书和 `--ca-cert-file` 提供的 CA 证书必须能够构建出各自通往签发根 CA 的完整证书链。在无集成 CA 模式下，必须提供 `--pkinit-cert-file` 或 `--no-pkinit` 之一，否则安装会被拒绝。

**本文采用的推荐示例**是在 Rocky Linux 虚拟机上部署使用自签名根证书的 FreeIPA 集成 CA。用于生产前，请向学校的 PKI 或安全团队确认是否允许使用私有根 CA，或经授权部署下级 CA。外部 CA 签发的普通 HTTPS 叶证书只标识服务端，不能用作 CA 证书。

## 6. 安装 FreeIPA 并创建 CA

### 6.1 示例拓扑与前提条件

| 项目 | 示例值（使用前请替换） |
|---|---|
| FreeIPA 虚拟机 | `ipa01.hpc.example.org` |
| IP 地址 | `192.0.2.10`（仅供文档示例使用的保留地址） |
| IPA 的 DNS 域 | `hpc.example.org` |
| Kerberos 领域（realm） | `HPC.EXAMPLE.ORG` |
| 现有权威 DNS | 在 FreeIPA 之外管理 |
| Kubernetes 测试命名空间 | `pki-demo` |

准备一台全新安装的 Rocky Linux 9 虚拟机，为其配置固定 IP 和充足的资源。使用集成 CA 时，至少需要 4 GB 内存，目录规模较大时需要更多。将 SELinux 保持在强制模式（Enforcing），确认软件包仓库可用，并完成时间同步。

为服务器选择固定、全小写的完全限定域名（FQDN）。虚拟机和预期客户端都必须能正确解析该名称，且它不能与 DNS 域名本身相同。在现有 DNS 服务中配置正向和反向解析。即使没有 IPv6 网络，也要在内核中启用 IPv6 协议栈，因为 FreeIPA 服务至少需要在回环接口上使用它。`/etc/hosts` 不得将服务器 FQDN 映射到 `127.0.0.1`。避免把 FreeIPA 安装在短期运行的 Pod 中，也不要在安装后更改其主机名。各版本的具体要求见参考文档 [1]。

在虚拟机上设置并检查以下项目。

```bash
sudo hostnamectl set-hostname ipa01.hpc.example.org
hostname -f                                   # 应输出完整的 FQDN
getent ahostsv4 ipa01.hpc.example.org         # 查看系统解析器的结果，其中包括 /etc/hosts
# 请替换为实际 IP。如果没有 dig，先安装 bind-utils。
dig +short ipa01.hpc.example.org A            # 只查询 DNS；客户端需要这条记录
dig +short -x 192.0.2.10                      # 反向解析应返回服务器的 FQDN
sysctl net.ipv6.conf.lo.disable_ipv6          # 预期值为 0
timedatectl status
chronyc tracking
```

即使只有 `/etc/hosts` 中有记录，`getent` 也可能查询成功。应再用 `dig` 直接查询 DNS，因为 Pod 和其他客户端看不到这台虚拟机的 `/etc/hosts`。

### 6.2 安装软件包并配置网络

```bash
sudo dnf update -y
sudo dnf install -y ipa-server ipa-healthcheck ca-certificates bind-utils
rpm -q ipa-server ipa-healthcheck ca-certificates
```

DNS 继续由外部服务提供，因此无需安装 `ipa-server-dns`。如果更新内核后需要重启，请先重启再继续。检查当前生效的防火墙区域（zone），只向获准访问的客户端网络开放必需的 IPA 服务端口。在使用 firewalld 和外部 DNS 的标准安装中，可以使用预定义的 IPA 服务规则。Rocky Linux 默认安装通常使用 `public` 区域。如果将服务规则加入没有绑定接口或来源地址的区域，规则不会对实际流量生效。

```bash
sudo firewall-cmd --get-active-zones          # 记下虚拟机网络接口绑定的区域
sudo firewall-cmd --info-service=freeipa-4    # 包括 http、https、kerberos、kpasswd、ldap 和 ldaps
ZONE=public                                   # 替换为上一条区域查询实际显示的活动区域
sudo firewall-cmd --permanent --zone="$ZONE" --add-service=freeipa-4
sudo firewall-cmd --reload
sudo firewall-cmd --zone="$ZONE" --list-services
```

若只允许指定客户端网段访问 IPA，可采用另一种配置方式：将这些网段绑定到专门按来源匹配的区域，并确保接口所在区域没有放行 `freeipa-4`。这样，放行规则就只适用于指定来源。

```bash
sudo firewall-cmd --permanent --new-zone=ipa-clients
sudo firewall-cmd --permanent --zone=ipa-clients --add-source=10.10.0.0/16   # 客户端或 Kubernetes 节点网段示例
sudo firewall-cmd --permanent --zone=ipa-clients --add-service=freeipa-4
sudo firewall-cmd --reload
```

Pod 流量离开集群时，源地址通常会通过源网络地址转换（SNAT）变为节点 IP，具体取决于 CNI 的配置。因此，防火墙通常应放行实际的 Kubernetes 节点网段，而非 Pod CIDR。

不同 IPA 操作使用不同端口，包括 HTTPS（443）、HTTP（IPA 需要时使用 80）、LDAP/LDAPS（389/636）、Kerberos（TCP/UDP 88）和 Kerberos 密码修改（TCP/UDP 464）。请核对实际服务定义和安装要求，避免对公网开放不必要的端口。若 FreeIPA 还提供 DNS，则还涉及 53 端口。只访问 HTTPS 或 LDAPS 的 Pod 可以进一步收紧出站规则。

### 6.3 使用默认的集成 CA 安装 FreeIPA

```bash
sudo ipa-server-install \
  --hostname=ipa01.hpc.example.org \
  --domain=hpc.example.org \
  --realm=HPC.EXAMPLE.ORG
```

| 参数 | 含义 |
|---|---|
| `--hostname` | 此服务器的 FQDN，必须与正向和反向 DNS 记录一致。安装后不能更改。 |
| `--domain` | IPA 使用的 DNS 域，以小写书写。 |
| `--realm` | Kerberos 领域，惯例是将 DNS 域名全部大写。安装后不能更改。 |
| 省略 `--setup-dns` | 不安装集成的 BIND，继续使用外部 DNS。若交互式安装程序询问是否配置集成 DNS，请回答 `no`。 |

按照交互提示，分别输入目录管理员（Directory Manager）和 IPA 管理员的密码。为避免密码进入 shell 历史记录或 Git，请避免将 `-p`、`-a` 这类明文密码参数与 `--unattended` 配合使用。如果安装程序报告 DNS 或时间问题，先解决再继续。

**首次运行安装程序前**，要决定哪些安装时确定的 CA 选项需要自定义。下列选项均可省略，省略后使用表中的默认设置。

| 选项 | 默认值 | 作用 |
|---|---|---|
| `--ca-subject` | `CN=Certificate Authority,O=HPC.EXAMPLE.ORG` | 指定所有客户端将要信任的根证书的主体可分辨名称（DN）。 |
| `--subject-base` | `O=HPC.EXAMPLE.ORG` | FreeIPA 签发证书时，追加到每张证书主体名称后的基础 DN。 |
| `--ca-signing-algorithm` | `SHA256withRSA` | CA 证书使用的签名算法。 |
| `--random-serial-numbers` | RHEL 9 早期版本默认关闭，较新版本默认开启 | 随机序列号第 3 版（Random Serial Numbers v3），从 RHEL 9.1 / FreeIPA 4.10 开始提供。只能在新建 CA 时选择，请查阅 `ipa-server-install --help`。 |
| `-N`、`--no-ntp` | 默认由安装程序配置 chrony | 仅当时间同步已由其他系统集中管理，且已验证正常时，才使用此选项。 |

随后，FreeIPA 会创建 CA 签名私钥和自签名 CA 证书，并为 Dogtag 的 OCSP 签名、审计签名、子系统和 Dogtag 服务器分别创建证书。它还会创建 IPA 注册机构（RA）代理证书，并为 Apache HTTPS、LDAP（389 Directory Server）以及 KDC 的 PKINIT 端点创建服务证书。这些证书各有用途，使用不同的密钥，无需手动运行 `openssl` 生成根 CA。

如果沿用现有的外部 DNS，除了服务器的 A 和 PTR 记录，还要发布安装程序要求的其他记录，包括 `_kerberos` 和 `_ldap` 的 SRV 记录、`_kerberos` 的 TXT 记录，以及 `ipa-ca` 的 A/AAAA 记录。签发的证书会包含用于查询 OCSP 和获取证书吊销列表（CRL）的主机名 `ipa-ca.hpc.example.org`。ACME 服务也使用这个名称。下面的示例先取得管理员凭据，再生成 DNS 记录。

```bash
kinit admin
ipa dns-update-system-records --dry-run --out ipa-dns-records.nsupdate
# DNS 管理员发布记录后，从客户端进行检查
dig +short SRV _ldap._tcp.hpc.example.org
dig +short SRV _kerberos._udp.hpc.example.org
dig +short ipa-ca.hpc.example.org
```

审阅生成的记录并交给 DNS 管理员，再从客户端验证 SRV 记录。应用 DNS 更新前请核对目标区域，避免写入无关的 DNS 区域。

### 6.4 验证服务和新建的 CA

```bash
sudo ipactl status
sudo getcert list | grep -E 'Request ID|status:|subject:|expires:'
sudo ipa-healthcheck --failures-only
ls -l /etc/ipa/ca.crt
openssl x509 -in /etc/ipa/ca.crt -noout \
  -subject -issuer -dates -fingerprint -sha256
openssl x509 -in /etc/ipa/ca.crt -noout -text
# 列出文件中的全部证书，包括第一张之后的证书
openssl crl2pkcs7 -nocrl -certfile /etc/ipa/ca.crt | \
  openssl pkcs7 -print_certs -noout
kinit admin && ipa ca-show ipa
```

在默认的根 CA 架构中，CA 证书的主体（Subject）和签发者（Issuer）应相同，基本约束（Basic Constraints）中应包含 `CA:TRUE`，密钥用途（Key Usage）中应包含 `Certificate Sign, CRL Sign`。`getcert list` 的每个条目都应显示 `status: MONITORING`。

`/etc/ipa/ca.crt` 的权限模式为 0644，其中存放的是可公开分发的 CA 证书。在使用外部签名或 CA 已续期的架构中，该文件可能包含多张证书。`openssl x509` 只显示证书包中的第一张，所以上例使用 `crl2pkcs7 | pkcs7 -print_certs` 管道列出全部证书。真正用于签发证书的 CA 私钥由 Dogtag 保护和管理，位于 `/etc/pki/pki-tomcat/alias` 下的 NSS 数据库中。

在虚拟机上检查 FreeIPA 的 HTTPS 端点。

```bash
openssl s_client \
  -connect ipa01.hpc.example.org:443 \
  -servername ipa01.hpc.example.org \
  -verify_hostname ipa01.hpc.example.org \
  -CAfile /etc/ipa/ca.crt \
  -verify_return_error -showcerts </dev/null
```

连接和验证成功时，应看到 `Verify return code: 0 (ok)`。

| 参数 | 作用 |
|---|---|
| `-connect host:port` | 指定要测试的 TCP 地址和端口。 |
| `-servername` | 发送服务器名称指示（SNI），让服务器选择合适的证书。此参数**不会核对证书中的主机名**。 |
| `-verify_hostname` | 将给定主机名与证书的 DNS SAN 比对。不匹配时，OpenSSL 报错 62，显示 `hostname mismatch`。 |
| `-CAfile` | 显式指定用于验证的信任锚，无需依赖默认信任库。 |
| `-verify_return_error` | 一旦验证出错就中止握手。省略时，`s_client` 通常只报告错误，然后继续。 |
| `-showcerts` | 打印服务器实际发送的每张证书，以便检查其提供的证书链。 |
| `</dev/null` | 使标准输入立即到达文件末尾，命令会在握手后退出。 |

## 7. 分发并验证 CA 证书

### 7.1 安全地建立初始信任

关键在于确认第一份 CA 证书的来源。不要从尚未通过身份验证的 HTTPS 端点下载证书后就直接信任它。应通过经过身份验证的管理渠道获取证书，例如已核验主机密钥的 SSH 连接或虚拟机控制台。再通过可信渠道在 FreeIPA 虚拟机上取得 SHA-256 指纹，与所获副本的指纹比较。

以下命令在管理工作站上运行，假定你具有相应的 SSH 访问权限，且远端账号可以读取 CA 证书文件。

```bash
scp ipaadmin@ipa01.hpc.example.org:/etc/ipa/ca.crt ./freeipa-ca.crt
openssl x509 -in ./freeipa-ca.crt -noout -fingerprint -sha256
```

先核对指纹，再进行后续操作。若分发的证书包包含多张 CA 证书，需要确认整个证书包的真实性，并逐一核验每个预期的信任锚。只核对第一张证书的指纹并不充分。

可以先显式指定 CA 文件进行测试，无需更改操作系统的信任库。

```bash
curl -sS --cacert ./freeipa-ca.crt \
  https://ipa01.hpc.example.org/ipa/ui/ -o /dev/null -w '%{http_code}\n'
echo "curl exit code: $?"
```

如果 curl 的退出码为 0，收到任何 HTTP 响应（包括重定向或身份认证错误）都说明 TLS 连接已经成功建立。证书验证失败时，上述命令会将 HTTP 状态码打印为 `000`，curl 的退出码为 60。TLS 连接成功后，登录 FreeIPA 仍然需要相应的凭据。

### 7.2 在受管客户端上配置系统级信任（可选）

在 Rocky Linux 上运行以下命令。

```bash
sudo install -m 0644 ./freeipa-ca.crt \
  /etc/pki/ca-trust/source/anchors/freeipa-ca.crt
sudo update-ca-trust extract
trust list --filter=ca-anchors | grep -A3 -i 'Certificate Authority'
```

在 Ubuntu 或 Debian 上，以下命令适用于单张 PEM 证书。如果证书包中有多张证书，先将其拆分成多个 `.crt` 文件，每个文件一张证书。

```bash
sudo install -m 0644 ./freeipa-ca.crt \
  /usr/local/share/ca-certificates/freeipa-ca.crt
sudo update-ca-certificates
```

用 `curl https://ipa01.hpc.example.org/ipa/ui/` 测试系统默认信任是否生效。采用独立信任库的应用可能还要另外配置。全局添加私有 CA 会扩大整台机器的信任范围，因此只在经批准的系统上这样做。如果仅个别应用需要信任该 CA，优先在应用内配置。

通过 `ipa-client-install` 正式加入 FreeIPA 域的客户端，通常会在加入时完成 IPA 信任和身份集成配置。安装程序会写入 `/etc/ipa/ca.crt`，并把 IPA CA 添加到系统信任库。CA 续期后，可用 `ipa-certupdate` 刷新这些副本。在这类主机上无需再次手动添加信任锚。单独安装一张 CA 证书不会让主机加入域，也不会配置 SSSD 或获取 Kerberos 密钥表（keytab）。

## 8. Kubernetes Pod 作为 TLS 客户端

在本文的 HPC 集群方案中，最常见的是由 Pod 主动连接 Kubernetes 集群外的 FreeIPA 服务器。此时，Pod 只需要**经过核验的 CA 证书**。这张证书可以公开分发，用于验证服务器身份。Pod 无需新签发的服务器证书、CA 私钥或 Kubernetes 客户端证书。

```mermaid
flowchart LR
    subgraph VM["Rocky Linux 虚拟机"]
      CA["Dogtag 保护的 CA 签名私钥"]
      IPA["FreeIPA HTTPS / LDAPS"]
      CAC["可公开分发的 IPA CA 证书"]
      CA -->|签发叶证书| IPA
    end
    CAC -->|经身份验证的管理渠道复制| CM
    subgraph K8S["Kubernetes"]
      CM["命名空间中的 ConfigMap：freeipa-ca"] -->|以只读卷挂载| POD["客户端 Pod 中的应用信任库"]
    end
    POD -->|发起 TLS 连接| IPA
    IPA -->|出示叶证书并证明持有对应私钥| POD
```

### 8.1 创建命名空间和 ConfigMap

在管理机上运行以下命令。先核对 Kubernetes 的当前上下文，使用第 7 章已经核验过的 CA 证书。

```bash
kubectl config current-context
kubectl create namespace pki-demo --dry-run=client -o yaml | kubectl apply -f -
kubectl label namespace pki-demo \
  pod-security.kubernetes.io/enforce=restricted --overwrite
kubectl -n pki-demo create configmap freeipa-ca \
  --from-file=ca.crt=./freeipa-ca.crt \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl -n pki-demo get configmap freeipa-ca
# 此处读取的证书指纹必须与第 7.1 节核验过的指纹一致
kubectl -n pki-demo get configmap freeipa-ca -o jsonpath='{.data.ca\.crt}' | \
  openssl x509 -noout -fingerprint -sha256
```

| 参数 | 作用 |
|---|---|
| `--from-file=ca.crt=./freeipa-ca.crt` | `ca.crt` 是 ConfigMap 中的键名，后面是分隔符 `=` 和本地源文件路径。挂载后，这个键名就是 Pod 中的文件名。 |
| `--dry-run=client -o yaml \| kubectl apply -f -` | 先在本地生成对象的 YAML，再将它应用到集群。同一条命令首次执行时创建对象，之后执行时更新对象。 |
| `pod-security.kubernetes.io/enforce=restricted` | Pod 安全准入（Pod Security Admission）会拒绝不符合 `restricted` 安全标准的 Pod。下文的测试 Pod 符合该标准。 |
| `jsonpath='{.data.ca\.crt}'` | 读取已存储的 `ca.crt`。键名中的点需要用反斜杠转义。 |

创建命名空间的命令具有幂等性，可以重复运行。这个 ConfigMap 保存的是公开的 CA 证书，重点是通过 RBAC 限制写权限，防止未经授权的修改。ConfigMap 属于特定命名空间，因此每个需要该信任锚的命名空间都要分发一份。若涉及多个命名空间，可使用 cert-manager 生态中的 trust-manager 等控制器，通过 `Bundle` 资源将同一份经核验的证书包发布到选定的命名空间，无需手动逐一复制。

### 8.2 创建测试 Pod

将以下内容保存为 `ca-test-pod.yaml`。这里的 curl 镜像标签只是示例，未必是最新版本。生产环境应使用经批准的镜像，并通过已验证的镜像摘要（digest）固定版本。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: ca-test
  namespace: pki-demo
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  containers:
    - name: curl
      image: curlimages/curl:8.12.1
      command: ["/bin/sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        runAsNonRoot: true
        runAsUser: 100        # 须指定数字 UID，因为镜像的 USER 写的是用户名 "curl_user"
        runAsGroup: 101
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
        seccompProfile:
          type: RuntimeDefault
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      volumeMounts:
        - name: freeipa-ca
          mountPath: /etc/freeipa-ca
          readOnly: true
  volumes:
    - name: freeipa-ca
      configMap:
        name: freeipa-ca
        items:
          - key: ca.crt
            path: ca.crt
```

```bash
kubectl apply -f ca-test-pod.yaml
kubectl -n pki-demo wait --for=condition=Ready pod/ca-test --timeout=120s
kubectl -n pki-demo exec ca-test -- ls -lL /etc/freeipa-ca
```

这里显式设置 `runAsUser`，是因为单独设置 `runAsNonRoot: true` 时，kubelet 还需要检查镜像声明的 `USER`。`curlimages/curl` 使用名称 `curl_user`（UID 100），kubelet 无法仅凭这个名称确认进程会以非 root 用户运行，于是 Pod 会报错 `CreateContainerConfigError: container has runAsNonRoot and image has non-numeric user`。本例挂载的 CA 文件允许所有用户读取，所以任意非零数字 UID 都能读取它。`ls -lL` 会跟随 ConfigMap 卷使用的 `..data` 符号链接。

此时，应用已经能读取包含信任锚的公开证书文件。**单纯挂载该文件，还没有改变 curl 的默认信任库。**

### 8.3 对比显式指定 CA 前后的验证结果

先让 curl 使用默认信任设置。

```bash
kubectl -n pki-demo exec ca-test -- \
  curl -v --connect-timeout 5 --max-time 15 \
  https://ipa01.hpc.example.org/ipa/ui/ -o /dev/null
```

如果镜像的信任库不包含新建的 IPA 私有根 CA，预期证书验证失败，curl 退出码为 60。服务器只发送叶证书时，OpenSSL 的原因为 `unable to get local issuer certificate (20)`。服务器连根证书也一起发送时，则为 `self-signed certificate in certificate chain (19)`。如果第一次测试就成功，检查镜像是否已经信任该根 CA，或端点是否使用了其他受信任的证书。若出现 DNS 解析失败或超时，应从网络层排查。

接下来，显式指定已经核验的 FreeIPA CA 证书。

```bash
kubectl -n pki-demo exec ca-test -- \
  curl -v --connect-timeout 5 --max-time 15 \
  --cacert /etc/freeipa-ca/ca.crt \
  https://ipa01.hpc.example.org/ipa/ui/ -o /dev/null
```

预期证书验证成功，并收到 HTTP 服务器的响应。遇到验证失败时，请修复信任配置，不要用 `curl -k` 或关闭证书校验来绕过问题。

### 8.4 应用如何使用挂载的 CA 证书

| 应用 | 信任配置示例 | 替换还是扩充默认根证书集合 |
|---|---|---|
| curl | `--cacert /etc/freeipa-ca/ca.crt` 或环境变量 `CURL_CA_BUNDLE` | 替换 |
| Python Requests | `requests.get(url, verify="/etc/freeipa-ca/ca.crt", timeout=10)` 或环境变量 `REQUESTS_CA_BUNDLE` | 替换 certifi 的根证书集合 |
| Python 标准库 | `ssl.create_default_context(cafile=...)` **只信任**指定文件中的证书。保留默认根证书并追加 CA 的写法见下文。 | 指定 `cafile=` 时替换 |
| 基于 OpenSSL 的程序、Linux 上的 Go 程序 | 环境变量 `SSL_CERT_FILE=<bundle>`。Go 还会读取 `SSL_CERT_DIR`。 | 替换默认的证书包文件，因此应指向合并后的证书包 |
| Node.js | 环境变量 `NODE_EXTRA_CA_CERTS=/etc/freeipa-ca/ca.crt` | 追加 |
| Keycloak（24 及以上版本） | `KC_TRUSTSTORE_PATHS=/etc/freeipa-ca/ca.crt` | 添加到 JVM 的默认信任库 |
| OpenLDAP 客户端 | `TLS_CACERT /etc/freeipa-ca/ca.crt` 和 `TLS_REQCERT demand`，对应的环境变量为 `LDAPTLS_CACERT`、`LDAPTLS_REQCERT` | 替换 |
| 通用 Java 应用 | 用 `keytool` 构建 PKCS#12 信任库，通过 `-Djavax.net.ssl.trustStore=...` 指定 | 替换默认信任库。若以 `cacerts` 的副本为起点，则可保留原有根证书。 |

在 Java 中，可以复制 JDK 自带的 `cacerts`，在副本中导入 IPA CA，从而保留公共根证书。下面的命令从环境变量读取密码，避免直接写在命令行上。

```bash
cp "$JAVA_HOME/lib/security/cacerts" ./truststore.p12
keytool -importcert -noprompt -alias freeipa-ca \
  -file ./freeipa-ca.crt -keystore ./truststore.p12 \
  -storetype PKCS12 -storepass:env TRUSTSTORE_PASS
# 供应用使用的 JVM 启动参数
#   -Djavax.net.ssl.trustStore=/path/truststore.p12 -Djavax.net.ssl.trustStoreType=PKCS12
```

`cacerts` 的默认密码 `changeit` 是公开信息。如果沿用这个密码，信任库的保护就依赖其文件权限，以及谁有权写入承载它的 ConfigMap 或 Secret。

某些应用显式指定 CA 文件后，会替换原有的公共根证书集合。如果同一个进程既要访问公共 HTTPS 服务，又要访问 FreeIPA，可以保留公共根证书并追加 IPA 证书，或仅为连接 IPA 的那一次请求指定 CA 文件。切勿用单张 IPA CA 证书覆盖整个系统 CA 证书包。

以下 Python 标准库示例先加载默认信任库，再追加 IPA CA。

```python
import ssl
import urllib.request

context = ssl.create_default_context()
context.load_verify_locations(cafile="/etc/freeipa-ca/ca.crt")
with urllib.request.urlopen(
    "https://ipa01.hpc.example.org/ipa/ui/", context=context, timeout=10
) as response:
    print(response.status)
```

生产环境还可以构建受管的容器镜像，在镜像原有的信任库中添加经批准的 CA。另一种方式是使用初始化容器（init container），从正确的基础信任库出发，在 `emptyDir` 卷中生成合并证书包。还要让主容器的应用实际读取这个文件。更新 Kubernetes 节点的 CA 信任库，**不会自动更新**每个容器镜像或正在运行的应用。

下面是 Pod `spec` 中的初始化容器配置片段。初始化容器应与应用使用**相同的基础镜像**，这样系统证书包的路径才一致。Debian、Ubuntu 和 Alpine 使用 `/etc/ssl/certs/ca-certificates.crt`，RHEL、UBI 和 Rocky 使用 `/etc/pki/tls/certs/ca-bundle.crt`。

```yaml
initContainers:
  - name: build-trust-bundle
    image: registry.example.org/my-app:1.0      # 与应用使用相同的基础镜像
    command: ["/bin/sh", "-c"]
    args:
      - cat /etc/ssl/certs/ca-certificates.crt /etc/freeipa-ca/ca.crt > /trust/ca-bundle.crt
    volumeMounts:
      - { name: freeipa-ca, mountPath: /etc/freeipa-ca, readOnly: true }
      - { name: trust, mountPath: /trust }
containers:
  - name: app
    image: registry.example.org/my-app:1.0
    env:
      - { name: SSL_CERT_FILE, value: /trust/ca-bundle.crt }
      - { name: REQUESTS_CA_BUNDLE, value: /trust/ca-bundle.crt }
    volumeMounts:
      - { name: trust, mountPath: /trust, readOnly: true }
volumes:
  - name: freeipa-ca
    configMap: { name: freeipa-ca }
  - name: trust
    emptyDir: {}
```

合并后的证书包只在 Pod 启动时生成一次。修改 CA ConfigMap 后，需要重启工作负载，由初始化容器重新生成证书包。

### 8.5 网络要求

Pod 必须能够通过 CoreDNS 及其上游 DNS 解析 FreeIPA 的 FQDN，经 CNI 网络、沿途路由和防火墙访问虚拟机；适用的 NetworkPolicy 也必须允许相应的出站流量。DNS 解析成功只说明找到了目标地址。证书信任需要单独配置，正确的 CA 配置也无法修复 DNS 或路由故障。

**DNS。** 如果节点所用的上游解析器还不能解析 `hpc.example.org`，请为该 DNS 区域显式配置转发。使用 Kubespray 时可以设置 `coredns_external_zones`。若启用了 NodeLocal DNSCache，则使用 `nodelocaldns_external_zones`（见 Kubespray 的 DNS 文档）。从集群内部检查解析结果。

```bash
kubectl -n pki-demo exec ca-test -- nslookup ipa01.hpc.example.org
```

**NetworkPolicy。** 如果命名空间默认拒绝出站流量，请放行 DNS，并只开放工作负载实际需要的 FreeIPA 端口。按部署情况调整下面的 DNS 选择器。Kubespray 的 CoreDNS Pod 带有 `k8s-app: kube-dns` 标签，而 NodeLocal DNSCache 监听 `169.254.25.10` 这类链路本地地址，需要改用 `ipBlock` 规则。

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-freeipa-egress
  namespace: pki-demo
spec:
  podSelector: {}                 # 选中该命名空间的所有 Pod
  policyTypes: ["Egress"]
  egress:
    - to:
        - ipBlock:
            cidr: 192.0.2.10/32   # FreeIPA 虚拟机
      ports:
        - { protocol: TCP, port: 443 }   # HTTPS / JSON-RPC
        - { protocol: TCP, port: 636 }   # LDAPS
        - { protocol: TCP, port: 389 }   # LDAP + StartTLS
        - { protocol: TCP, port: 80 }    # 仅在客户端检查吊销状态时，用于通过 ipa-ca 访问 OCSP/CRL
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - { protocol: UDP, port: 53 }
        - { protocol: TCP, port: 53 }
```

只要一个 Pod 被任一出站策略选中，所有适用策略都没有显式放行的出站流量便会被拒绝。因此，还要补充该工作负载需要访问的其他目的地址。

## 9. LDAP、Keycloak、SSSD 与 JupyterHub

### 9.1 LDAPS 与 StartTLS

FreeIPA 通过 LDAP 提供目录服务。应用需要查询目录时，应验证服务端证书，并选择 LDAPS（636 端口）或强制启用 StartTLS 的 LDAP（389 端口）。不要使用明文 LDAP 发送密码，也不要允许在 TLS 失败时回退到未加密的 LDAP 绑定（bind）。

在安装了 OpenSSL 且持有已核验 CA 文件的主机上，分别测试两种连接方式。

```bash
openssl s_client -connect ipa01.hpc.example.org:636 \
  -servername ipa01.hpc.example.org \
  -verify_hostname ipa01.hpc.example.org \
  -CAfile ./freeipa-ca.crt -verify_return_error </dev/null

openssl s_client -starttls ldap -connect ipa01.hpc.example.org:389 \
  -servername ipa01.hpc.example.org \
  -verify_hostname ipa01.hpc.example.org \
  -CAfile ./freeipa-ca.crt -verify_return_error </dev/null
```

若容器内已安装 OpenLDAP 工具并挂载了 CA 文件，可以使用 `ldapsearch` 匿名查询根 DSE（目录服务根条目），无需提供凭据即可测试 LDAP 协议是否可用。服务器策略可能限制匿名查询。

```bash
LDAPTLS_CACERT=/etc/freeipa-ca/ca.crt LDAPTLS_REQCERT=demand \
  ldapsearch -x -H ldaps://ipa01.hpc.example.org:636 \
  -b '' -s base '(objectClass=*)' namingContexts
```

| 参数 | 作用 |
|---|---|
| `LDAPTLS_CACERT` / `LDAPTLS_REQCERT=demand` | 仅对这次命令生效，分别对应 `ldap.conf` 中的 `TLS_CACERT` 和 `TLS_REQCERT`。设置为 `demand` 后，证书不受信任或主机名不匹配都会导致连接中止。 |
| `-x` | 使用简单认证。本例未提供 `-D`，因此采用匿名身份。 |
| `-H ldaps://host:636` | 指定 LDAP URI。`ldaps://` 表示连接从第一个字节起就使用 TLS。 |
| `-b '' -s base` | 查询根 DSE。搜索基准 DN 为空，范围为 `base`，即只查询基准条目本身。 |
| `'(objectClass=*)' namingContexts` | 前者是匹配所有条目的过滤器，后者是要求返回的唯一属性。 |
| `-ZZ`（使用 StartTLS 时） | 发起 StartTLS，升级失败就**终止连接**。只用 `-Z` 时，升级失败仍会继续，可能以明文通信。 |

若使用 StartTLS，将连接参数改为 `-H ldap://ipa01.hpc.example.org:389 -ZZ`。后续的应用 LDAP 认证或查询，还需要相应的绑定身份或 SASL 身份，以及执行操作的权限。把绑定凭据存入受保护的 Secret 或外部密钥管理系统，勿写入存放 CA 证书的 ConfigMap。

对于 `hpc.example.org`，FreeIPA 的目录结构如下。

| 目录项 | 可分辨名称（DN） |
|---|---|
| 基准 DN | `dc=hpc,dc=example,dc=org` |
| 用户 | `cn=users,cn=accounts,dc=hpc,dc=example,dc=org` |
| 用户组 | `cn=groups,cn=accounts,dc=hpc,dc=example,dc=org` |
| 服务使用的绑定账号 | `uid=<name>,cn=sysaccounts,cn=etc,dc=hpc,dc=example,dc=org` |

应用需要以已认证身份执行 LDAP 绑定时，应使用专用系统账号，避免使用个人账号或 `cn=Directory Manager`。下面演示如何在 IPA 服务器上创建该账号。创建操作由目录管理员执行，LDIF 内容通过标准输入传给 `ldapmodify`。

```bash
ldapmodify -H ldaps://ipa01.hpc.example.org -x -D 'cn=Directory Manager' -W <<'EOF'
dn: uid=keycloak,cn=sysaccounts,cn=etc,dc=hpc,dc=example,dc=org
changetype: add
objectclass: account
objectclass: simplesecurityobject
uid: keycloak
userPassword: REPLACE-WITH-GENERATED-SECRET
passwordExpirationTime: 20380119031407Z
nsIdleTimeout: 0
EOF
```

请用生成的随机密码替换示例占位符，避免将密码保留在 shell 历史记录或脚本中。只把它保存到使用该账号的应用所用的 Secret 中。较新的 FreeIPA 版本可能提供专用的系统账号管理命令，请先查阅相应版本的文档。

### 9.2 按需集成 Keycloak

如果 Keycloak 对外提供 OIDC 服务，并通过 FreeIPA 的 LDAP 获取用户和组信息，那么 Keycloak 必须信任签发 LDAP 端点证书的 CA。请将以下容器配置片段合并到实际使用的 Deployment 或 Helm 配置中。

```yaml
# Pod 模板的 spec 片段。ConfigMap 必须位于同一命名空间。
containers:
  - name: keycloak
    env:
      - name: KC_TRUSTSTORE_PATHS
        value: /etc/freeipa-ca/ca.crt
    volumeMounts:
      - name: freeipa-ca
        mountPath: /etc/freeipa-ca
        readOnly: true
volumes:
  - name: freeipa-ca
    configMap:
      name: freeipa-ca
```

根据所部署版本支持的方式，为 LDAP 联邦配置 `ldaps://ipa01.hpc.example.org:636`，或启用强制 StartTLS。分别验证 LDAP 连接及身份认证。Keycloak 始终对 LDAP TLS 连接执行严格的主机名检查。`tls-hostname-verifier` 选项仅适用于出站 HTTPS 和 SMTP 连接，不应设置为 `ANY` [8]。上面的片段仅用于补充信任配置，完整的 Keycloak 安装或 Helm values 文件还需其他配置。

在 Keycloak 管理控制台中打开 **User federation → LDAP**。与 FreeIPA 对接时，典型的用户联邦设置如下。

| 设置项 | 值 |
|---|---|
| 目录厂商（Vendor） | Red Hat Directory Server |
| 连接地址（Connection URL） | `ldaps://ipa01.hpc.example.org:636` |
| 使用信任库 SPI（Use Truststore SPI） | 开启（On），使用 `KC_TRUSTSTORE_PATHS` |
| 绑定类型 / 绑定 DN（Bind type / Bind DN） | `simple` / `uid=keycloak,cn=sysaccounts,cn=etc,dc=hpc,dc=example,dc=org` |
| 编辑模式（Edit mode） | `READ_ONLY`，由 FreeIPA 继续维护权威用户数据 |
| 用户目录 DN（Users DN） | `cn=users,cn=accounts,dc=hpc,dc=example,dc=org` |
| 用户名 / RDN 的 LDAP 属性（Username / RDN LDAP attribute） | `uid` / `uid` |
| UUID 对应的 LDAP 属性（UUID LDAP attribute） | `ipaUniqueID` |
| 用户对象类（User object classes） | `inetOrgPerson, organizationalPerson` |
| 组映射器（Group mapper） | 使用 `group-ldap-mapper`，组目录 DN（Groups DN）设为 `cn=groups,cn=accounts,dc=hpc,dc=example,dc=org`，成员属性设为 `member`，类型为 `DN` |

Keycloak 自身 OIDC 端点的 HTTPS 证书可以由另一家 CA 签发。JupyterHub 需要信任的是它实际访问的 OIDC 端点所用的 CA。即使 Keycloak 后端对接 FreeIPA，JupyterHub 也并不因此就需要 FreeIPA CA。如果 OIDC 端点使用私有 CA，可以按第 8.4 节的初始化容器示例，为 Hub Pod 生成合并证书包，并用 `SSL_CERT_FILE` 指定其路径。

如果 JupyterHub 使用 `jupyterhub-ldapauthenticator` 2.x 直接通过 FreeIPA LDAP 认证，则必须显式启用证书验证。底层 `ldap3` 库默认使用 `validate=ssl.CERT_NONE`。

```python
# jupyterhub_config.py 配置片段，适用于 ldapauthenticator >= 2.0
import ssl
c.JupyterHub.authenticator_class = "ldapauthenticator.LDAPAuthenticator"
c.LDAPAuthenticator.server_address = "ipa01.hpc.example.org"
c.LDAPAuthenticator.tls_strategy = "on_connect"   # 连接即启用 TLS（LDAPS，636 端口）；"before_bind" 表示在 389 端口绑定前启用 StartTLS
c.LDAPAuthenticator.tls_kwargs = {
    "ca_certs_file": "/etc/freeipa-ca/ca.crt",
    "validate": ssl.CERT_REQUIRED,
}
c.LDAPAuthenticator.bind_dn_template = [
    "uid={username},cn=users,cn=accounts,dc=hpc,dc=example,dc=org",
]
```

切勿使用 `tls_strategy = "insecure"`。1.x 版已弃用的选项 `use_ssl` 对应于 `tls_strategy = "on_connect"`。

如果上游平台已经提供身份认证或 OIDC，而 FreeIPA 仅用于维护 POSIX 身份或项目组，就不一定需要单独部署 Keycloak。应根据用户身份和组信息实际经过的系统来决定是否部署，FreeIPA CA 的存在本身并不决定这一点。

### 9.3 SSSD、Slurm 与 Linux 身份

SSSD 可以从 FreeIPA 获取 POSIX 用户和组信息，并配合执行其身份认证策略。正式加入域的主机通常通过 `ipa-client-install` 获得 IPA CA 配置和主机凭据。如果容器自行集成 IPA 或 SSSD，它需要相应的身份配置、TLS 信任配置，并在需要时提供 Kerberos 凭据或 keytab。仅提供 CA 文件不足以完成这些配置。

如果主机没有加入 IPA 域，而 SSSD 使用通用 `ldap` 提供程序，则需在 `sssd.conf` 中设置 `ldap_tls_cacert = /etc/freeipa-ca/ca.crt` 和 `ldap_tls_reqcert = demand`。

不要把每个短期运行的 Jupyter 或 Slurm Pod 都直接注册为独立的 IPA 主机，也不要把高权限主机的 keytab 复制到所有用户 Pod。应采用可管控的身份集成方案，使用稳定的身份标识，并遵循最小权限原则。还要注意，宿主机名称服务切换（NSS）和 SSSD 的配置不会自动成为每个容器的 NSS 配置。

如果用户主目录存放在共享 CephFS 中，Slurm 与 Jupyter 工作负载必须使用一致的 UID/GID 映射。另外还要分别实施文件系统权限控制和 CephX 授权。FreeIPA CA 不负责挂载文件系统或授予项目成员资格，也不能替代 CephX 或 Slurm 自身的认证机制。

## 10. Kubernetes 工作负载作为 TLS 服务器

第 6 至 9 章讨论的是 Pod 作为客户端，验证 FreeIPA 端点已持有的服务器证书。现在把连接方向反过来：运行在 Kubernetes 中的内部 Web 应用要对客户端提供 HTTPS 服务，因此向 FreeIPA 申请自己的服务器证书。这一步是**可选的**。Pod 只需访问 FreeIPA 时无需申请这种证书。

### 10.1 示例架构

```mermaid
flowchart LR
    W["受保护环境中的证书申请方"] -->|CSR 包含公钥和 DNS 名称| F["FreeIPA CA"]
    F -->|返回已签发的叶证书| W
    W -->|写入叶证书和工作负载私钥| S["Kubernetes TLS Secret"]
    S --> T["Ingress 控制器或启用 TLS 的 Pod"]
    C["信任 FreeIPA CA 的客户端"] -->|通过 HTTPS 访问 app.hpc.example.org| T
```

假定集群中已有支持 HTTPS 的 Ingress 控制器，且 `pki-demo` 命名空间中存在名为 `my-app`、端口为 80 的应用 Service。应用域名 `app.hpc.example.org` 必须解析到 Ingress 入口地址。证书应标识这个稳定的服务名称，Pod 的临时 IP 不适合作为这里的证书身份。

### 10.2 生成工作负载的私钥与 CSR

在受保护的管理环境中执行以下命令。私钥应留在该环境中，直至以安全方式导入 Kubernetes。生产环境中，优先在私钥最终使用的位置生成它，或交由经批准的控制器生成。

```bash
umask 077
openssl req -new -newkey rsa:3072 -nodes \
  -keyout app.key -out app.csr \
  -subj '/CN=app.hpc.example.org' \
  -addext 'subjectAltName=DNS:app.hpc.example.org'
openssl req -in app.csr -noout -verify -text
```

| 参数或命令 | 作用 |
|---|---|
| `umask 077` | 使新建文件（包括私钥）仅对所有者可读，其他用户没有权限。 |
| `req -new -newkey rsa:3072` | 在同一步骤中新建 CSR 和一把 3072 位 RSA 私钥。 |
| `-nodes` | 生成未加密的私钥，以便无人值守的 TLS 服务启动。OpenSSL 3 推荐写作 `-noenc`，两种写法都可用。 |
| `-keyout` / `-out` | 分别指定私钥文件和 CSR 文件。 |
| `-subj '/CN=…'` | 指定证书主体。FreeIPA 的默认证书配置文件会保留 CN 并追加主体基础 DN，签发后的主体为 `CN=app.hpc.example.org,O=HPC.EXAMPLE.ORG`。 |
| `-addext 'subjectAltName=DNS:…'` | 指定申请的 SAN。客户端会将访问的主机名与 SAN 比对。 |
| `req -in app.csr -noout -verify -text` | 验证 CSR 自身的签名，确认申请方持有对应私钥，并打印请求内容。 |

本例用 `-nodes` 生成未加密的私钥，供 TLS 服务无人值守运行。请使用严格的文件权限并安全存储，切勿将私钥提交到 Git 或发送给 CA。

### 10.3 为服务名称授权并申请签发证书

在能够读取 `app.csr` 的 IPA 管理命令行环境中执行以下操作。若使用另一台管理机，只需将 CSR 复制过去。先确认 DNS 名称已经存在，且你有权为该名称创建 IPA 身份。以下是新名称的注册和签发步骤，其中逻辑主机和服务只需注册一次。

```bash
kinit admin
ipa host-add app.hpc.example.org --desc="Kubernetes ingress name (not an enrolled host)"
ipa service-add HTTP/app.hpc.example.org
ipa cert-request app.csr \
  --principal=HTTP/app.hpc.example.org \
  --profile-id=caIPAserviceCert \
  --certificate-out=app.crt
```

| 参数或命令 | 作用 |
|---|---|
| `host-add <fqdn>` | 创建主机身份。使用外部 DNS 时，IPA 会检查该名称是否有 A 或 AAAA 记录。仅在确定有意稍后发布 DNS 时才使用 `--force`。 |
| `service-add HTTP/<fqdn>` | 为服务创建 Kerberos 主体（service principal），证书将签发给这个主体。 |
| `cert-request <csr-file>` | 提交 CSR 文件，其路径作为位置参数传入。 |
| `--principal` | 指定证书所属的主体。CSR 中每个 DNS SAN 都必须与该主体对应的主机名匹配，或与该主体有权管理的主机名匹配。 |
| `--profile-id=caIPAserviceCert` | 显式选择默认的 TLS 服务器证书配置文件（profile）。CA 访问控制列表（ACL）`hosts_services_caIPAserviceCert` 允许为相应主机和服务使用该配置文件。 |
| `--certificate-out` | 将已签发的 PEM 格式证书写入指定文件。 |

IPA 主机和服务条目用来确认相应身份可以申请证书。创建这些条目并不会使 Ingress 控制器或 Pod 自动成为正式加入 IPA 域的主机。如果条目已经存在，使用 `ipa host-show` 或 `ipa service-show` 查看，无需重复添加。默认的证书配置文件和 CA ACL 都必须允许该请求及其 SAN。若请求被拒，请检查 `ipa cert-request --help`、服务主体、证书配置文件和 CA ACL，避免为了强行签发而放宽策略。

在生产环境中，应委派范围明确的证书申请权限，避免日常签发反复使用 `admin` [3, 5]。一种常见做法是选定一台已加入域的证书管理主机，仅授权它管理其负责续期的服务。这样，这台主机就可以使用自己的 keytab，通过 certmonger（`ipa-getcert request`）为这些服务申请并自动续期证书。以下命令为示例主机添加服务管理权限。

```bash
ipa service-add-host HTTP/app.hpc.example.org --hosts=certops.hpc.example.org
```

将签发后的证书带回存放私钥的受保护环境，验证证书链和主机名，再核对证书与私钥是否配对。

```bash
openssl x509 -in app.crt -noout -subject -issuer -dates -ext subjectAltName
openssl verify -purpose sslserver -verify_hostname app.hpc.example.org \
  -CAfile ./freeipa-ca.crt app.crt
# 下面两个公钥的 SHA-256 摘要必须一致
openssl pkey -in app.key -pubout -outform DER | openssl dgst -sha256
openssl x509 -in app.crt -pubkey -noout | \
  openssl pkey -pubin -outform DER | openssl dgst -sha256
```

`-purpose sslserver` 检查证书用途是否允许 TLS 服务器认证（扩展密钥用途 `serverAuth`）。`-verify_hostname` 检查 SAN，主机名不匹配时会出现 `error 62 … hostname mismatch`。两个摘要相同，说明 `app.crt` 中的公钥与 `app.key` 中的私钥配对。

若叶证书由中间 CA 签发，应在验证证书时提供必要的中间证书链，并在服务端配置同一组必需的中间证书。本例的叶证书由自签名的 IPA 根 CA 直接签发，因此服务器发送的证书链只需包含这张叶证书。还要查看最终签发的证书是否含有所需的 SAN，仅在 CSR 中看到 SAN 并不够。

### 10.4 将叶证书和工作负载私钥存入 TLS Secret

```bash
kubectl -n pki-demo create secret tls app-tls \
  --cert=app.crt --key=app.key
# 后续续期时使用相同参数，先生成清单再应用，以更新现有的 Secret
kubectl -n pki-demo create secret tls app-tls \
  --cert=app.crt --key=app.key --dry-run=client -o yaml | kubectl apply -f -
shred -u app.key   # 确认 Secret 已正确创建后，移除工作站上的私钥副本
```

Kubernetes 将证书和私钥分别存入 `kubernetes.io/tls` 类型 Secret 的 `tls.crt` 和 `tls.key` 字段。如果证书链包含中间 CA，传给 `--cert` 的 PEM 文件应先放叶证书，再依次放入所需的中间证书。切勿放入 CA 的签名私钥。Kubernetes API 中的 Secret 数据使用 Base64 编码，创建 Secret 本身不会自动加密这些数据。请按需要启用静态加密，保护 etcd 备份，并限制对 Secret 的访问。

### 10.5 在 Ingress 入口使用证书

下面是 `app-ingress.yaml` 示例。它要求 Service 和 Ingress 控制器已经存在。运行 `kubectl get ingressclass` 查看集群已安装的 Ingress 类，并用实际的类名替换示例中的 `nginx`。

社区维护的 **Ingress NGINX** 控制器已于 2026 年 3 月退役，不再获得安全修复。新部署请使用仍在维护的 Ingress 控制器，或采用 Gateway API（示例位于 Ingress 配置之后）。`Ingress` 资源本身仍是 Kubernetes 的稳定 API。

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: my-app
  namespace: pki-demo
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - app.hpc.example.org
      secretName: app-tls
  rules:
    - host: app.hpc.example.org
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: my-app
                port:
                  number: 80
```

```bash
kubectl apply -f app-ingress.yaml
kubectl -n pki-demo get ingress my-app          # ADDRESS 列显示 Ingress 入口 IP
curl --cacert ./freeipa-ca.crt https://app.hpc.example.org/
# DNS 记录发布前，可在本次测试中将域名指向入口 IP；TLS 仍会验证域名
curl --cacert ./freeipa-ca.crt \
  --resolve app.hpc.example.org:443:198.51.100.20 https://app.hpc.example.org/
```

使用 Gateway API 实现相同功能的配置如下。集群必须已安装 Gateway API 的具体实现，请替换示例中的网关类名。

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: app-gw
  namespace: pki-demo
spec:
  gatewayClassName: example-gateway-class
  listeners:
    - name: https
      protocol: HTTPS
      port: 443
      hostname: app.hpc.example.org
      tls:
        mode: Terminate
        certificateRefs:
          - kind: Secret
            name: app-tls
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: my-app
  namespace: pki-demo
spec:
  parentRefs:
    - name: app-gw
      sectionName: https
  hostnames: ["app.hpc.example.org"]
  rules:
    - backendRefs:
        - name: my-app
          port: 80
```

客户端验证的是 Ingress 控制器出示的证书。本例的 TLS 连接终止于 Ingress，之后由入口通过 HTTP 向后端转发，因此这一段内部流量为明文。如果要求端到端加密，还须单独配置后端 TLS。

另一种方式是让支持 TLS 的应用 Pod 将 `app-tls` 以 Secret 卷挂载（此类卷始终只读），再配置自己的 HTTPS 监听器读取 `tls.crt` 和 `tls.key`。只向需要该私钥的工作负载挂载这个卷。如果收紧文件权限，例如设置 `defaultMode: 0440`，还要设置 Pod 的 `fsGroup`，让非 root 进程仍然能读取私钥。创建 TLS Secret 本身并不会启动 TLS 服务。

### 10.6 自动为工作负载签发证书

手动签发适合学习或管理少量证书。生产环境中，可以评估 cert-manager 与经批准且兼容的证书签发器（issuer）或集成方案，也可以显式配置 FreeIPA 的 ACME 服务，前提是其策略和支持的验证方式适合本环境。单独安装 FreeIPA，并不会自动打通 cert-manager 的 `Issuer`。应先明确证书续期、身份验证、Secret 更新和应用重载流程。切勿为了方便而将 FreeIPA 根 CA 的签名私钥导入 Kubernetes 中的 CA Issuer。

**FreeIPA ACME 配置示例。** FreeIPA 4.9 及以上版本包含 ACME 服务。其支持状态因 RHEL 版本而异，部分版本曾将该功能列为技术预览，请核对所用版本的发行说明。ACME 通过 HTTP-01 或 DNS-01 质询验证申请方是否控制对应名称，不使用 IPA 主机或服务条目进行这项验证。部署前要核对谁能访问 ACME 端点，以及它可以为哪些名称签发证书。

```bash
# 在提供 CA 服务的 FreeIPA 服务器上运行
sudo ipa-acme-manage enable
sudo ipa-acme-manage status
curl --cacert /etc/ipa/ca.crt https://ipa-ca.hpc.example.org/acme/directory
```

```yaml
apiVersion: cert-manager.io/v1
kind: ClusterIssuer
metadata:
  name: freeipa-acme
spec:
  acme:
    server: https://ipa-ca.hpc.example.org/acme/directory
    caBundle: <base64 of the verified freeipa-ca.crt>   # 用于验证 ACME 端点本身的证书；将占位符替换为已核验的 freeipa-ca.crt 的 Base64 编码
    privateKeySecretRef:
      name: freeipa-acme-account-key                    # ACME 账号密钥，由 cert-manager 创建
    solvers:
      - http01:
          ingress:
            ingressClassName: nginx                     # 替换为所用 Ingress 控制器的类名
```

用 `base64 -w0 freeipa-ca.crt` 生成 `caBundle` 的值。创建引用该签发器的 `Certificate` 资源，或为 Ingress 添加引用该签发器的注解后，cert-manager 会自动创建 `app-tls` Secret，并在证书续期时更新它。FreeIPA 的 ACME 服务器必须能够访问 Ingress 上的 HTTP-01 质询 URL。

## 11. 独立的 Kubernetes CA 与其他信任体系

集群已有一套 Kubernetes PKI，为 API 服务器和集群基础设施提供证书，与 FreeIPA CA 相互独立。Kubernetes 明确建议，不要将 `kube-root-ca.crt` 信任包改用于任意工作负载端点 [6]。

```mermaid
flowchart TD
    subgraph IPA["身份服务 PKI"]
        IC["FreeIPA CA"] --> IS["FreeIPA HTTPS / LDAP 叶证书"]
        IC --> WS["内部应用证书（可选）"]
    end
    subgraph KP["Kubernetes 基础设施 PKI"]
        KC["Kubernetes 集群 CA"] --> API["Kubernetes API 服务器证书"]
        KC --> CC["相应的 Kubernetes 客户端证书"]
    end
    subgraph O["其他身份系统"]
        OIDC["OIDC 签发方的签名密钥"] --> JWT["已签名的身份令牌"]
        KRB["Kerberos KDC 密钥"] --> KT["Kerberos 票据"]
        CEPH["CephX 凭据"] --> STORAGE["Ceph 授权"]
    end
    POD["应用 Pod"] -->|使用 FreeIPA CA 验证 HTTPS 或 LDAPS| IS
    POD -->|使用 Kubernetes CA，按需提供 API 凭据| API
```

| 对象或系统 | 用途 | 常见位置 |
|---|---|---|
| FreeIPA CA 信任锚 | 验证 IPA 端点，以及其他经批准、使用 IPA 所签发证书的 TLS 端点 | `/etc/ipa/ca.crt`，或挂载到 Pod 中的受管 CA 证书 |
| Kubernetes 集群 CA 信任锚 | 验证 Kubernetes API 和适用的基础设施端点 | kubeconfig 中的 CA 数据。Pod 内可使用 `kube-root-ca.crt` 证书包验证 API。 |
| Kubernetes 服务账号签名密钥 | 签发和验证服务账号的 JWT | Kubernetes 控制平面，和 TLS CA 密钥用途不同、各自独立 |
| Kubernetes 服务账号令牌 | 工作负载向 Kubernetes API 证明自己的身份 | 启用相应挂载时，位于投射卷中 |
| OIDC 签名公钥集合（JWKS） | 验证 OIDC/JWT 令牌签名 | 身份提供方的 JWKS 端点，与 TLS 证书信任分开配置 |
| Kerberos 密钥表（keytab） | 验证 Kerberos 主体的身份 | 受保护的主机或服务密钥表文件 |
| CephX 密钥 | 认证 Ceph 客户端，并按其权限授权 | 受保护的密钥环（keyring）或 CSI Secret |

使用服务账号的普通 Pod 通常会有 `/var/run/secrets/kubernetes.io/serviceaccount/ca.crt`，同一目录下还有 `token` 和 `namespace` 文件，除非禁用了自动挂载。其中的 CA 文件用于验证 Kubernetes API 的 TLS 证书，令牌用于证明调用方的身份。前面的测试 Pod 无需访问 API，因此禁用了自动挂载。

请让 Kubespray 创建的 Kubernetes PKI 独立运行。要使应用能够连接 LDAP 或 HTTPS，在相应客户端配置 FreeIPA CA 即可，无需替换集群 CA。根据部署方式，etcd 和其他基础设施组件还可能各自使用单独的 CA。面向浏览器的 Ingress 可以沿用机构已受信任的证书链，连接内部 IPA 服务时则使用 IPA CA。

## 12. 证书生命周期与生产运维

### 12.1 证书续期、更换与吊销

| 事件 | 处理方式 | 是否需要更新 Pod 中信任的 CA |
|---|---|---|
| FreeIPA 叶证书续期，签发 CA 未变且仍受信任 | 取得并部署新叶证书，让服务重新加载 | 通常不需要 |
| 工作负载叶证书续期 | 续期证书，更新 TLS Secret，让使用证书的进程重新加载 | 通常不需要 |
| CA 使用原密钥续期 CA 证书 | 按受支持的 CA 续期和信任分发流程操作 | 可能需要，取决于旧证书的有效期及证书链 |
| CA 密钥轮换或启用新根 CA | 在过渡期同时分发新旧信任锚，迁移叶证书，验证完成后移除旧信任锚 | 需要 |
| 叶证书私钥泄露 | 按需吊销证书，更换私钥和叶证书，并调查泄露范围 | 通常不需要 |
| CA 私钥泄露 | 启动事件响应，更换 CA 和受影响的证书链，移除对已失陷 CA 的信任 | 需要，须按事件响应预案紧急处理 |

FreeIPA 使用 certmonger 跟踪并续期许多由其管理的证书。对于手动签发、存放在 Kubernetes 中的应用证书，即使签名来自 FreeIPA，FreeIPA 服务器本地的 certmonger 也不会自动跟踪它们 [3, 5]。需要另行安排续期，并让应用在证书更新后重新加载。

```bash
# 在 FreeIPA 服务器上运行
sudo getcert list
sudo ipactl status
ipa config-show | grep -i 'CA renewal'        # 查看哪台服务器负责 CA 证书续期
# 根 CA 续期后需要留出充足时间重新分发信任锚，此处提前 365 天告警
openssl x509 -in /etc/ipa/ca.crt -noout -checkend 31536000 \
  && echo "CA valid for >1 year" || echo "CA expires within 1 year: plan renewal"
# 工作负载叶证书可采用提前 30 天（2592000 秒）的告警阈值
openssl x509 -in app.crt -noout -checkend 2592000; openssl x509 -in app.crt -noout -dates -serial
```

如果从现在起再过 N 秒证书仍未到期，`-checkend N` 的退出码为 0，否则为 1。监控系统可以据此触发告警。

证书生命周期管理中常用的命令如下。

```bash
sudo ipa-cacert-manage renew              # 使用同一密钥续期自签名的 IPA CA 证书
sudo ipa-certupdate                       # 随后在每台已加入域的服务器和客户端上执行
ipa cert-find --subject=app.hpc.example.org      # 记下要操作的证书序列号
SERIAL=12345                                     # 替换为上一步记下的序列号
ipa cert-revoke "$SERIAL" --revocation-reason=1  # 1 表示私钥泄露（keyCompromise），4 表示证书已被取代（superseded）
```

CA 每次续期后，还须更新所有未由 IPA 入域机制维护的信任副本，包括 Kubernetes 的 ConfigMap（见第 12.2 节）、Java 信任库，以及内置了 CA 证书的容器镜像。

CA 可以通过证书吊销列表（CRL）或在线证书状态协议（OCSP）发布吊销信息。FreeIPA 在 `http://ipa-ca.hpc.example.org/` 下提供这两类服务，因此需要检查吊销状态的客户端必须能解析 `ipa-ca`，并能向 80 端口发起出站连接。是否强制执行吊销检查，取决于客户端使用的库和配置。不能假定每个 HTTPS 客户端都会自动拒绝已被吊销的证书。即使有吊销机制，仍须监控证书到期时间，并处理私钥泄露事件。

### 12.2 更新存放 CA 证书的 ConfigMap

经批准的 CA 证书包发生变化时，先把核验过的新证书包分发到所有需要它的命名空间，再让依赖这些信任锚的服务器切换到新根 CA。在有计划的轮换中，可按需要留出同时信任新旧 CA 的过渡期。

```bash
kubectl -n pki-demo create configmap freeipa-ca \
  --from-file=ca.crt=./freeipa-ca.crt \
  --dry-run=client -o yaml | kubectl apply -f -
```

普通 ConfigMap 卷的更新最终会反映到 Pod 内的文件中，但使用 `subPath` 挂载的文件不会收到这些更新。应用还可能缓存信任库，此时需要重新加载或执行滚动重启。CA 轮换后，既要核验文件内容，也要测试真实的 TLS 连接 [7]。同样，更新 TLS Secret 对象，不保证提供 TLS 服务的进程已经加载了新证书。

```bash
# 检查运行中 Pod 的投射文件，核对更新后的证书指纹
kubectl -n pki-demo exec ca-test -- cat /etc/freeipa-ca/ca.crt | \
  openssl x509 -noout -fingerprint -sha256
# 重启会缓存信任库，或在启动时才生成合并证书包的工作负载
kubectl -n pki-demo rollout restart deployment/my-app     # 将 my-app 替换为每个需要重启的工作负载名称
kubectl -n pki-demo rollout status deployment/my-app
```

有计划地轮换 CA 时，在过渡期内将**新旧两张 CA 证书同时放入** `ca.crt`。确认所有服务器都已换用新 CA 签发的叶证书后，再移除旧 CA 证书。

### 12.3 备份、可用性与访问控制

- 按照 FreeIPA 支持的流程进行备份和还原，并实际测试恢复。`sudo ipa-backup` 会执行完整备份，期间会短暂停止 IPA 服务。`sudo ipa-backup --data --online` 只备份目录数据，服务可以持续运行。备份归档保存在 `/var/lib/ipa/backup/`，可用 `--gpg` 加密。完整备份包含 CA 签名私钥和其他身份凭据，必须妥善保护。仅凭公开的 `ca.crt` 文件无法恢复丢失的签名私钥。
- 生产环境可考虑部署多个启用 CA 的 FreeIPA 副本。新建副本时使用 `ipa-replica-install --setup-ca`，也可在已有副本上运行 `ipa-ca-install`。使用 `ipa-healthcheck` 监控证书续期和复制状态，记录负责 CA 续期的服务器（`ipa config-show`）、负责生成 CRL 的服务器（`ipa-crlgen-manage status`）及恢复步骤。
- 让 Dogtag 负责保护 CA 私钥。切勿将这些密钥存入 Git、普通 ConfigMap 或用户 Pod。
- 按最小权限原则授予证书签发角色，监控证书到期时间，并审计信任锚的变更。
- 使用 Ansible 管理已核验、可公开分发的 CA 证书包，并配置应用信任、检查 DNS、创建 ConfigMap、验证部署结果。凭据应存放在获批准的机密管理系统中，勿以明文写入 Ansible 清单（inventory）。对于实际访问 IPA 的 Slurm 和 JupyterHub 组件，应采用相同的信任策略。

## 13. 故障排查与部署清单

| 现象 | 可能涉及的环节 | 首先检查什么 |
|---|---|---|
| 无法解析主机名（`Could not resolve host`） | DNS | 检查 Pod 的 DNS 配置、上游 DNS 和服务器的 DNS 记录。 |
| 连接被拒绝或超时 | 网络或服务 | 检查路由、防火墙、NetworkPolicy 和服务监听端口。 |
| `unable to get local issuer certificate`（20），curl 退出码 60 | 证书链或信任配置 | 确认根 CA 受信任，检查服务器是否漏发了中间证书。 |
| `self-signed certificate in certificate chain`（19） | CA 信任 | 服务器发送了根证书，但客户端尚未信任它。向客户端提供已核验的 IPA CA 证书。 |
| Go 报 `x509: certificate signed by unknown authority`，Java 报 `PKIX path building failed` | 应用信任库 | 为实际使用的运行时配置信任库，见第 8.4 节。 |
| 主机名不匹配（OpenSSL 错误 62） | 证书中的服务身份 | 确认使用了正确的 FQDN，并检查最终证书的 SAN。 |
| Pod 出现 `CreateContainerConfigError`，提示 `image has non-numeric user` | Pod 安全上下文 | 将 `runAsUser` 设为数字 UID，见第 8.2 节。 |
| `ipa cert-request` 被拒绝，或 SAN 不被接受 | IPA 签发策略 | 检查主体、主机条目、CA ACL 和证书配置文件。SAN 必须匹配该主体对应的主机。 |
| `ipa host-add` 提示没有 A/AAAA 记录 | 创建 IPA 身份前的 DNS 准备 | 先发布 DNS 记录。 |
| 证书已到期或尚未生效 | 证书生命周期或时间 | 检查系统时钟，以及叶证书、中间证书和根证书各自的有效期。 |
| TLS 成功，但 HTTP 返回 401/403，或 LDAP 绑定失败 | 身份认证或授权 | 检查应用凭据和权限。 |
| 宿主机能通过 TLS 验证，但 Pod 不能 | 容器内的信任配置 | 检查应用实际使用的信任库和挂载的 CA 证书。 |
| ConfigMap 已更新，应用仍使用旧配置 | 卷文件更新或应用缓存 | 检查是否通过 `subPath` 挂载，等待卷更新，按需重新加载应用。 |
| Kubernetes API 连接成功，FreeIPA 连接失败 | 两套独立的信任体系 | 为应用配置 FreeIPA CA。Kubernetes API 的 CA 用于验证集群 API。 |

实际部署时，可按以下顺序逐项核对。

- [ ] 确认机构的 CA 策略，选择 FreeIPA CA 架构。
- [ ] 准备 Rocky Linux 虚拟机、FQDN、正反向 DNS、时间同步和网络访问。
- [ ] 安装 FreeIPA，发布所需 DNS 记录，检查 CA 和各项服务的健康状况。
- [ ] 通过安全渠道导出 `/etc/ipa/ca.crt`，并核验其真实性。
- [ ] 在管理工作站上显式指定受信任的 CA，测试 HTTPS 和 LDAPS。
- [ ] 将已核验的 CA 证书分发到需要它的 Kubernetes 命名空间。
- [ ] 分别测试 Pod 使用默认信任配置和显式指定 CA 时的结果。两次测试都保持证书验证开启。
- [ ] 配置实际使用的应用（Keycloak、LDAP 客户端、SSSD 或其他客户端），并单独测试应用身份认证。
- [ ] 如有需要，为工作负载单独签发 TLS 证书，安全部署其叶证书和对应私钥。
- [ ] 记录 CA 生命周期管理、证书续期、备份、复制和信任锚轮换的流程。

测试完成后，只清理用于演示的资源。

```bash
kubectl -n pki-demo delete pod ca-test --ignore-not-found
# 如有其他工作负载在使用这个 ConfigMap，请保留它。
# 只有当此命名空间专供此次演示且已不再需要时，才执行下一行的删除命令。
# kubectl delete namespace pki-demo
```

## 14. 总结与参考资料

从签发证书到建立连接，完整流程可以分为三个各自独立的操作。

```text
签发    申请方生成密钥对 → 提交 CSR → CA 签发 → 获得叶证书
信任    核验可公开分发的 CA 证书 → 加入客户端信任库
连接    服务器出示叶证书并证明持有私钥 → 客户端验证 → 建立 TLS 连接
```

对于本文的 FreeIPA 与 Kubernetes 部署方案，可归纳为以下几点。

1. Rocky Linux 默认的 CA 软件包提供受信任的证书集合，本身不具备签发证书的能力。
2. FreeIPA 安装程序默认会创建自己的集成 CA。
3. 该 CA 为 FreeIPA 服务器签发证书，供客户端验证服务器身份。
4. Pod 建立这项信任，只需获取经过核验、可公开分发的 CA 证书，并显式配置应用使用它。
5. TLS 验证服务器身份并保护通信。用户身份和权限还需分别通过 LDAP、Kerberos、OIDC、POSIX 组及应用策略来确定。
6. 如果 Kubernetes 工作负载本身需要 FreeIPA 签发的 HTTPS 证书，就为该工作负载生成私钥和 CSR，并将签发的叶证书及对应私钥存入受保护的 TLS Secret。这与客户端信任哪些 CA 是两个独立的配置事项。
7. Kubernetes 原有的基础设施 CA 与 FreeIPA 相互独立。

### 参考文档

本文的 FreeIPA 操作以 RHEL 9 的 IdM 文档为参考，其内容适用于与之兼容的 Rocky Linux 9。请在实际使用的 Rocky 版本上核实软件包和命令是否可用。文中选择的应用版本和示例拓扑尚未在你的实际集群中测试。

1. Red Hat 的安装指南涵盖 CA 架构、服务器前提条件、安装步骤及外部 DNS 配置。[《安装身份管理服务（RHEL 9）》](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html-single/installing_identity_management/index)
2. Red Hat 的规划指南介绍了 CA 部署模式及拓扑选择。[《规划身份管理服务（RHEL 9）》](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html-single/planning_identity_management/index)
3. Red Hat 的证书管理指南涵盖内部证书、签发、证书配置文件、CA 续期与 ACME。[《在 IdM 中管理证书（RHEL 9）》](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html-single/managing_certificates_in_idm/index)
4. OpenSSL 的命令手册说明了证书验证、主机名检查和证书链。要了解本机所装版本的行为，请查阅本地 man 手册。[`s_client` 手册](https://docs.openssl.org/master/man1/openssl-s_client/)、[`verify` 手册](https://docs.openssl.org/master/man1/openssl-verify/)
5. FreeIPA 的 Certmonger 文档介绍证书的申请与跟踪。Red Hat 另有证书格式转换命令说明。[Certmonger](https://www.freeipa.org/page/Certmonger)、[证书格式转换命令](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/managing_certificates_in_idm/convert-cert-formats-idm_managing-certificates-in-idm)
6. Kubernetes 文档介绍自定义 CA 信任、集群根 CA 和服务账号凭据。[管理集群中的 TLS 证书](https://kubernetes.io/docs/tasks/tls/managing-tls-in-a-cluster/)、[管理服务账号](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/)
7. Kubernetes 文档说明如何挂载信任包和 TLS 密钥、变更如何生效，以及相关安全要求。[ConfigMap](https://kubernetes.io/docs/concepts/configuration/configmap/)、[配置 Pod 使用 ConfigMap](https://kubernetes.io/docs/tasks/configure-pod-container/configure-pod-configmap/)、[Secret](https://kubernetes.io/docs/concepts/configuration/secret/)
8. Keycloak 文档说明应用信任库的路径及主机名检查规则。[配置受信任的证书](https://www.keycloak.org/server/keycloak-truststore)
9. Python Requests 文档说明如何为应用指定 CA 证书包。[高级用法：SSL 证书验证](https://requests.readthedocs.io/en/latest/user/advanced/)
10. Kubernetes 的命令参考说明如何创建 TLS Secret。[`kubectl create secret tls`](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_secret_tls/)
11. IETF 的三份 RFC 分别规定了 TLS 协议、证书与 CRL 的规范，以及 TLS 中的服务身份和主机名验证。[RFC 8446：TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446)、[RFC 5280：PKIX 证书与 CRL 规范](https://www.rfc-editor.org/rfc/rfc5280)、[RFC 9525：TLS 中的服务身份](https://www.rfc-editor.org/rfc/rfc9525)
12. Red Hat 文档介绍了 `ipa-backup` 的备份模式和还原流程。[《为 IdM 灾难恢复做准备（RHEL 9）》](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/preparing_for_disaster_recovery_with_identity_management/index)
13. Kubernetes 文档提供了选择入口控制器的背景资料。[Ingress NGINX 退役说明](https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/)、[Gateway API](https://gateway-api.sigs.k8s.io/)
14. FreeIPA 与 cert-manager 的文档分别介绍 ACME、自动签发，以及如何跨命名空间分发信任包。[FreeIPA ACME 设计](https://www.freeipa.org/page/V4/ACME)、[cert-manager ACME 签发器](https://cert-manager.io/docs/configuration/acme/)、[trust-manager](https://cert-manager.io/docs/trust/trust-manager/)
15. JupyterHub 的 LDAP 认证器文档说明了 `tls_strategy` 和 `tls_kwargs` 的用法。[ldapauthenticator](https://github.com/jupyterhub/ldapauthenticator)

