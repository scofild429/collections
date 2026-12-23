---
title: "VI-A-01 身份与 PKI 总览"
unlisted: true
permalink: infra/cryptography_and_certificates/identity_and_pki_overview_zh
---

[[identity-and-pki-overview_en|VI-A-01 English]] · [[security/pki/index|VI-A 密码学与 PKI]]

这组笔记讲在我们的系统里，电脑和人怎样证明自己是谁。内容包括：底层的密码学；证书和 TLS（浏览器里那把小锁）；SSH 密钥；在 **Rocky Linux 10** 上运行的 FreeIPA，它既是集中账号系统，也是证书签发者；信任 FreeIPA 或从它获取证书的 Kubernetes 应用；以及通过 OIDC 和 Keycloak 的网页登录。

请从这里开始：这一篇给出地图、阅读顺序，以及把一切串起来的几个核心思想。其他每篇笔记只讲一个主题，需要时链接到别的笔记，而不是重复内容。

## 1. 心智模型

有三件事容易搞混：

```text
签发（ISSUE）：  申请方密钥对 -> CSR -> CA 检查身份和策略 -> CA 签名 -> 叶证书
信任（TRUST）：  通过已认证的渠道获得 CA 证书 -> 客户端信任库
连接（CONNECT）：服务器发送叶证书 + 证明持有私钥 -> 客户端验证证书链、名称、时间 -> 加密会话
```

几乎每个设置错误都是把它们搞混了：Pod 只需要信任 CA，却给了它一张服务器证书；把 CA 私钥复制到只该放 CA 证书的地方；或者指望 TLS 替用户登录。

还有五个问题，需要分别解决：

| 问题 | 问的是什么 | 比如由谁解决 |
|---|---|---|
| 机密性（保密） | 别人能读到吗？ | TLS、SSH、S/MIME 里的 AEAD 加密 |
| 完整性（不被篡改） | 被改过吗？ | MAC、签名 |
| 认证（是谁） | 另一端是谁？ | 用绑在名字上的密钥签名（证书、`known_hosts`）、Kerberos、OIDC |
| 信任 | 凭什么相信密钥和名字之间的这种绑定？ | 通过你能核实的渠道拿到的受信任根 |
| 授权（权限） | 对方可以做什么？ | 每个系统自己的规则：HBAC、sudo、RBAC、Slurm、POSIX、CephX |

**“你是谁”可以集中存在一个地方；“你能做什么”永远做不到。**一本护照到哪儿都能用，但每栋楼仍然自己决定让谁进。

## 2. 笔记地图

阅读指南涵盖 [[security/index|VI 安全]]下的各个主题：

- **先打基础：**[[security/pki/index|VI-A 密码学与 PKI]]、[[security/tls/index|VI-B TLS]] 和 [[security/file-encryption/index|VI-C 文件加密]]。
- **再看它们怎样应用：**[[security/ssh/index|VI-D SSH]]、[[security/freeipa/index|VI-E FreeIPA]] 和 [[security/kubernetes-certificates/index|VI-F Kubernetes 证书]]。
- **然后跟随一个用户**走过 [[security/web-sso/index|VI-H Web 单点登录]]和 [[security/unix-identity/index|VI-I Unix 身份]]。

不依赖 FreeIPA、以 Active Directory 为主要例子的 LDAP 协议本身，见 [[ldap-overview_zh|VI-G-01 LDAP 总览]]。

```mermaid
flowchart LR
    subgraph F[基础]
        C[密码学] --> P[PKI 与 X.509] --> T[TLS]
        P --> S[S/MIME]
        C --> H[SSH 密钥] --> M[SSH 密钥网格]
    end
    subgraph I[Rocky 10 上的 FreeIPA]
        O[概述与规划] --> SI[服务器安装] --> D[DNS 记录]
        SI --> R[副本]
        SI --> CE[客户端注册]
        SI --> U[用户、组与策略]
        SI --> L[LDAP 与 Kerberos]
        SI --> CA[证书颁发机构]
        SI --> OP[运维]
    end
    subgraph K[Kubernetes]
        KT[信任 FreeIPA CA]
        KW[工作负载证书]
    end
    subgraph W[Web 与跨系统身份]
        OI[OAuth 2.0、OIDC、JWT] --> SK[SSO 与 Keycloak]
        LX[Linux 身份：SSSD、NSS、PAM]
        X[跨 Kubernetes、HPC、CephFS 的身份]
    end
    T --> CA
    CA --> KT
    CA --> KW
    L --> LX
    SK --> X
    LX --> X
```

| 分组 | 笔记 | 内容 |
|---|---|---|
| 基础 | [[cryptography-fundamentals_zh\|VI-A-02 密码学基础]] | 共享密钥加密（AEAD）、MAC、公钥、密钥协商、哈希、签名、怎样选算法 |
| | [[pki-and-x509-certificates_zh\|VI-A-04 PKI 与 X.509 证书]] | 证书、怎样签发、CSR、证书链、信任名单和 CA 的区别、吊销、文件格式、OpenSSL |
| | [[tls-handshake-and-verification_zh\|VI-B-01 TLS 握手与验证]] | TLS 1.3、客户端检查什么、mTLS、测试服务器、逐层分析故障 |
| | [[smime-email-encryption_zh\|VI-A-06 S/MIME 邮件加密]] | 用 CMS 签名和加密邮件 |
| SSH | [[ssh-host-and-user-keys_zh\|VI-D-01 SSH 主机密钥与用户密钥]] | 服务器身份和用户身份、`known_hosts`、`authorized_keys`、SSH 证书、FreeIPA 域里的 SSH、SSH 与 TLS 对照 |
| | [[ssh-key-mesh-for-ansible-and-hpc_zh\|VI-D-03 面向 Ansible 与 HPC 的 SSH 密钥网格]] | 为 Ansible 控制机和一个集群规划密钥 |
| FreeIPA | [[freeipa-overview-and-planning_zh\|VI-E-01 概述与规划]] | 组成部分、Rocky 10 的版本、没法撤回的决定、我们的部署、设置表 |
| | [[freeipa-dns-records_zh\|VI-E-02 DNS 记录]] | A/PTR、外部 DNS（PowerDNS）上的 SRV/TXT/`ipa-ca`、集成 DNS |
| | [[freeipa-server-installation_zh\|VI-E-03 服务器安装]] | 准备虚拟机、防火墙、第一台服务器、检查、第一天的设置 |
| | [[freeipa-replicas-and-topology_zh\|VI-E-04 副本与拓扑]] | 在服务器之间复制数据、添加和移除服务器 |
| | [[freeipa-client-enrollment_zh\|VI-E-05 客户端注册]] | Rocky 客户端、Kubernetes 节点、Ubuntu 工作站、自动挂载 |
| | [[freeipa-users-groups-and-policy_zh\|VI-E-06 用户、组与策略]] | 用户、组、HBAC、sudo、RBAC、OTP/通行密钥/外部 IdP、ID 范围 |
| | [[freeipa-ldap-and-kerberos_zh\|VI-E-07 LDAP 与 Kerberos]] | 目录怎样布局、给应用用的登录账户、Kerberos、两者在每种登录里怎样工作 |
| | [[freeipa-certificate-authority_zh\|VI-E-08 证书颁发机构]] | Dogtag CA：建立第一份信任、签发、配置文件、子 CA、ACME、续期、恢复 |
| | [[freeipa-operations_zh\|VI-E-10 运维]] | 服务、备份与恢复、监控、更新、Ansible、故障排查 |
| Kubernetes | [[kubernetes-trust-freeipa-ca_zh\|VI-F-01 在 Pod 中信任 FreeIPA CA]] | CA ConfigMap、测试 Pod、应用的信任设置、网络路径、更换 CA |
| | [[kubernetes-workload-certificates_zh\|VI-F-02 工作负载证书]] | 给 Ingress/Gateway 的 IdM 证书、TLS Secret、用 certmonger 和 ACME 自动化 |
| Web 与身份 | [[oauth2-oidc-and-jwt_zh\|VI-H-01 OAuth 2.0、OIDC 与 JWT]] | 带 PKCE 的授权码流程、令牌、检查 JWT |
| | [[sso-and-keycloak_zh\|VI-H-02 SSO 与 Keycloak]] | 单点登录、登录能维持多久、Keycloak 基础、把 Keycloak 接到 FreeIPA 的 LDAP |
| | [[linux-identity-sssd-nss-pam_zh\|VI-I-01 Linux 身份：SSSD、NSS 与 PAM]] | FreeIPA 域的客户端这一边、一次 SSH 登录经过本地各部分、缓存 |
| | [[identity-across-kubernetes-hpc-cephfs_zh\|VI-I-03 跨 Kubernetes、HPC 与 CephFS 的身份]] | 统一用户和组的号码（UID/GID）、Pod、通过 OIDC 访问 Kubernetes API、CephFS、权限的边界、移除人员 |

## 3. 阅读路线

| 目标 | 按这个顺序读 |
|---|---|
| 从零理解证书 | 密码学 → PKI 与 X.509 → TLS |
| 搭建 FreeIPA 域 | FreeIPA 概述 → 服务器安装 → DNS 记录 → 副本 → 客户端注册 → 用户、组与策略 → 运维 |
| 让 Pod 通过 TLS 和 FreeIPA 通信 | PKI 与 X.509 → 证书颁发机构第 5 节（第一份信任）→ 在 Pod 中信任 FreeIPA CA |
| 给内部网页应用一张 IdM 证书 | 证书颁发机构第 6 节 → 工作负载证书 |
| 理解网页登录 | OAuth 2.0、OIDC 与 JWT → SSO 与 Keycloak |
| 理解 Linux 登录 | Linux 身份 → LDAP 与 Kerberos 第 11 节 → 用户、组与策略（HBAC） |
| 集群的 SSH | SSH 主机密钥与用户密钥 → SSH 密钥网格 |
| 让 JupyterHub、Slurm 和 CephFS 共用一套身份 | SSO 与 Keycloak → Linux 身份 → 跨 Kubernetes、HPC 与 CephFS 的身份 |

## 4. 各项技术的位置

| 技术 | 类型 | 负责什么 |
|---|---|---|
| X.509 / PKI | 证书体系 | 把公钥和名字绑在一起；由 CA 为这种绑定担保，就像护照办公室 |
| TLS | 安全连接 | 证明服务器（也可以包括客户端）是真的，并加密流量 |
| SSH | 安全的远程登录 | 主机密钥证明服务器是真的；用户密钥或 Kerberos 证明用户是谁 |
| OAuth 2.0 | 授权框架 | 让一个程序带着有限的、具体的权限去用一个 API |
| OpenID Connect | OAuth 之上的登录层 | ID 令牌：一份标准的、签了名的“这个人已经登录”的凭证 |
| SAML 2.0 | 用于共享登录的 XML 协议 | 签了名的声明，主要用于企业和大学的浏览器单点登录 |
| SSO | 系统能做到的一件事 | 好几个应用重复用一次登录 |
| JWT | 令牌格式 | 签了名（或加了密）的声明（claims） |
| Keycloak | 登录和访问服务器（IAM） | OIDC/SAML 端点、登录步骤、令牌、SSO 会话、连接其他目录和登录提供方 |
| FreeIPA | 集中的账号系统 | 用户、组、机器、服务、UID/GID、Kerberos、HBAC、sudo、SSH 密钥、内置 CA、可选的 DNS |
| LDAP | 目录协议 | 查找和管理条目；一次绑定可以检查密码 |
| Kerberos | 票据协议 | 双方用会过期的票据证明自己是谁，密码不在网络上传 |
| SSSD | Linux 后台服务 | 把 Linux 接到 FreeIPA、AD 或 LDAP，并在本地留一份副本 |
| NSS | glibc 的名字查询 | 从设置好的来源查用户、组、UID/GID（以及主机、netgroup） |
| PAM | Linux 登录框架 | 检查密码、检查账户、修改密码、准备会话 |

它们处在不同层次，不能互相替代：Keycloak *实现了* OIDC 和 SAML；OIDC *建立在* OAuth 2.0 之上；SSO 是*它们让你能做到的事*。

## 5. 每种访问走哪条路径

```text
Web 登录：        浏览器 → 应用 → OIDC 授权码流程 + PKCE → Keycloak → FreeIPA（LDAP 联合）
Web API 访问：    客户端 → 访问令牌 → API（检查签名、iss、aud、exp，然后授权）
服务之间：        服务 → 客户端凭据模式 → 访问令牌 → API
登录节点上的 CLI：CLI → 设备授权 → Keycloak → 令牌
Web SSO：         浏览器 → Keycloak SSO 会话 → 每个应用各自的令牌和会话
到 FreeIPA 的 TLS：信任库中有 IdM CA 的客户端 → HTTPS / LDAPS → 经过验证的服务器
Linux 身份：      Linux → NSS → SSSD → FreeIPA（LDAP）
Linux 密码登录：  SSH → PAM → SSSD → FreeIPA（Kerberos）→ KCM 中的 TGT → HBAC 检查
Kerberos SSO：    TGT → 服务票据 → GSSAPI SSH / Kerberos 服务
Kubernetes API：  kubectl + OIDC 插件 → kube-apiserver（验证 JWT）→ RBAC
工作负载身份：    (iss, sub) → 受信任的映射 → UID/GID → Pod securityContext / Slurm 作业
共享文件系统：    UID/GID → POSIX 权限 / ACL → CephFS；Ceph 客户端 → CephX caps → 访问范围
```

## 6. 处处适用的原则

- **私钥从不移动**：不经过 Git、邮件、聊天、ConfigMap 或用户 Pod。包含密钥的 `.p12` 文件同样是机密。别人替你生成的密钥，那个人已经见过了。（[[pki-and-x509-certificates_zh|VI-A-04 PKI]]）
- **先核实公钥和 CA 证书，再信任它们。**“公开”不等于可信；`ssh-keyscan`、“accept new”和没核实过的下载只是找到了一把密钥，并不证明它是对的那把。（[[freeipa-certificate-authority_zh#5. 建立对 IdM CA 的初始信任|VI-E-08 建立初始信任]]、[[ssh-host-and-user-keys_zh|VI-D-01 SSH]]）
- **绝不要为了让程序能运行就关掉检查**：不用 `curl -k`、`StrictHostKeyChecking=no`、`ANSIBLE_HOST_KEY_CHECKING=False` 或 `tls_strategy = "insecure"`。去把信任修好。
- **每个人或每项任务一把密钥**；按计划更换；一旦泄露马上吊销。
- **签名证明的是哪把密钥签的，不是哪个人。**证书、规则和密钥怎样保管，才是把两者联系起来的东西。
- **前向保密**来自一次性的密钥交换（TLS 1.3、SSH）；对存起来的消息的加密，比如 S/MIME，没有前向保密。（[[smime-email-encryption_zh|VI-A-06 S/MIME]]）
- **把各自的信任世界分开**：IdM CA、Kubernetes 集群 CA、OIDC 签名密钥、Kerberos 密钥和 CephX 密钥，各自回答不同的问题。（[[kubernetes-trust-freeipa-ca_zh#7. 保持信任域分离|VI-F-01 信任域]]）
- **一切都会过期，但没有什么能被立即吊销**：用告警安排续期，并有意识地规划怎样把人移除。（[[freeipa-certificate-authority_zh#14. 监控到期时间|VI-E-08 监控到期]]、[[identity-across-kubernetes-hpc-cephfs_zh#9. 撤销访问与吊销延迟|VI-I-03 吊销延迟]]）
- **持有者凭证**（令牌、Kerberos 缓存、CephX 密钥）谁拿着谁就能用，就像现金或演唱会门票；别让它们出现在网址、日志和用户能控制的容器里。
- **两端的电脑是保护的边界**：被入侵的客户端或服务器能看到明文数据，也能使用它加载的任何密钥。怎样选算法、怎样转向抗量子算法，见[[cryptography-fundamentals_zh#11. 算法选择与后量子迁移|VI-A-02 算法]]。

## 7. 图

这些目录里有四张图；笔记嵌入了这些图，并引用其中的面板和步骤编号。

| 图 | 在哪里讲 |
|---|---|
| [VI-A-05 一张图看懂 PKI、TLS 与 SSH](pki_keys_signatures_certificates.svg)，A–C 部分 | [[pki-and-x509-certificates_zh\|VI-A-04 PKI 与 X.509]]（A）、[[tls-handshake-and-verification_zh\|VI-B-01 TLS 握手]]（B）、[[ssh-host-and-user-keys_zh\|VI-D-01 主机密钥与用户密钥]]（C） |
| [VI-A-03 密码学、S/MIME 与 SSH 密钥](cryptography_ssh_workflow_a3.svg)，面板 ①–⑥ | [[cryptography-fundamentals_zh\|VI-A-02 密码学基础]]（①②）、[[smime-email-encryption_zh\|VI-A-06 用 S/MIME 保护电子邮件]]（③）、[[ssh-key-mesh-for-ansible-and-hpc_zh\|VI-D-03 SSH 密钥网格]]（④⑤）、[[ssh-host-and-user-keys_zh\|VI-D-01 主机密钥与用户密钥]]（⑥） |
| [VI-E-09 FreeIPA CA → Kubernetes 工作流程](freeipa_ca_kubernetes_workflow_a3.svg) | FreeIPA 服务器安装与证书颁发机构（阶段 0–4）、Kubernetes 信任（5–7、C1–C4）、应用证书（8–9） |
| [VI-I-02 统一身份工作流程](identity_workflow_a3.svg)，A、B、F、P 区 | OAuth/OIDC（A）、SSO 与 Keycloak（A19–A24、P4–P5）、Linux 身份（B）、跨系统身份（F、P） |

## 8. 约定

- **只针对 Rocky Linux 10。**Rocky 10.3 自带的版本：FreeIPA 4.13、389 Directory Server 3.x（LMDB）、SSSD 2.13（完整列表见 [[freeipa-overview-and-planning_zh#2. Rocky Linux 10 提供的版本|VI-E-01 FreeIPA 总览 §2]]）。密码学、TLS 和 SSH 笔记讲的是 OpenSSL 3.5 和 OpenSSH 10 的行为；在你的机器上用 `openssl version` 和 `ssh -V` 核对一下。Keycloak 的例子按 Keycloak 26 来写。
- **两套示例名字。**FreeIPA 和 Kubernetes 笔记用我们的部署：域 `idm.example.com`，领域 `IDM.EXAMPLE.COM`，服务器 `ipa01/02/03` 在 `192.168.1.50–52`（[[freeipa-overview-and-planning_zh#4. 我们的部署一览|VI-E-01 部署]]）。网页身份笔记沿用身份工作流程图里画的名字：Keycloak `auth.example.org`，领域 `hpc`，IdM `ipa.example.org`，Kerberos 领域 `EXAMPLE.ORG`，用户 alice，UID 10001。
- **只用占位值。**不出现真实的名字、地址或机密；只写下机密放在哪里，绝不写机密本身。
- **每篇笔记都有英文版和中文版**，在开头互相链接。笔记之间的链接指向写着细节的那一节；每个主题只在一篇笔记里讲。
