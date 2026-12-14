---
title: "VI-A-01 身份与 PKI 总览"
unlisted: true
permalink: infra/cryptography_and_certificates/identity_and_pki_overview_zh
---

[[identity-and-pki-overview_en|VI-A-01 English]] · [[security/pki/index|VI-A 密码学与 PKI]]

这组笔记讲解在我们的基础设施中，机器和人如何证明自己是谁：底层的密码学、证书与 TLS、SSH 密钥、作为身份权威和证书颁发机构的 **Rocky Linux 10** 上的 FreeIPA、信任它或从它获取证书的 Kubernetes 工作负载，以及通过 OIDC 和 Keycloak 的 Web 登录。从这里开始：本篇给出地图、阅读顺序，以及把一切串起来的几个核心思想。其他每篇笔记只讲一个主题，需要时链接到别的笔记，而不是重复内容。

## 1. 心智模型

三个容易混淆的操作：

```text
签发（ISSUE）：  申请方密钥对 -> CSR -> CA 检查身份和策略 -> CA 签名 -> 叶证书
信任（TRUST）：  通过已认证的渠道获得 CA 证书 -> 客户端信任库
连接（CONNECT）：服务器发送叶证书 + 证明持有私钥 -> 客户端验证证书链、名称、时间 -> 加密会话
```

几乎所有的错误配置都源于把它们混在一起：Pod 只需要信任，却给了它服务器证书；把 CA 私钥复制到只该放 CA 证书的地方；指望 TLS 让用户登录。

以及五个分别解决的问题：

| 问题 | 要回答的 | 例如由谁解决 |
|---|---|---|
| 机密性 | 别人能读到吗？ | TLS、SSH、S/MIME 中的 AEAD 加密 |
| 完整性 | 被改过吗？ | MAC、签名 |
| 认证 | 对端是谁？ | 用与名称绑定的密钥签名（证书、`known_hosts`）、Kerberos、OIDC |
| 信任 | 凭什么相信这个绑定？ | 通过已认证渠道获得的信任锚 |
| 授权 | 他能做什么？ | 每个资源系统自己的策略：HBAC、sudo、RBAC、Slurm、POSIX、CephX |

**身份可以集中；授权永远不会集中。**

## 2. 笔记地图

这份阅读指南涵盖[[security/index|VI 安全]]下的各个主题：基础部分是 [[security/pki/index|VI-A 密码学与 PKI]]（含本篇总览）、[[security/tls/index|VI-B TLS]] 和 [[security/file-encryption/index|VI-C 文件加密]]；随后应用到 [[security/ssh/index|VI-D SSH]]、[[security/freeipa/index|VI-E FreeIPA]] 和 [[security/kubernetes-certificates/index|VI-F Kubernetes 证书]]；最后跟随一个用户经过 [[security/web-sso/index|VI-H Web 单点登录]] 和 [[security/unix-identity/index|VI-I Unix 身份]]。各主题索引按阅读顺序列出英文笔记，每篇笔记顶部都可切换到中文。不依赖 FreeIPA、以 Active Directory 为主要例子的 LDAP 协议本身，见 [[ldap-overview_zh|VI-G-01 LDAP 总览]]。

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
| 基础 | [[cryptography-fundamentals_zh\|VI-A-02 密码学基础]] | 对称加密/AEAD、MAC、公钥、密钥协商、哈希、签名、算法选择 |
| | [[pki-and-x509-certificates_zh\|VI-A-04 PKI 与 X.509 证书]] | 证书、签发、CSR、证书链、信任库与 CA 的区别、吊销、文件格式、OpenSSL |
| | [[tls-handshake-and-verification_zh\|VI-B-01 TLS 握手与验证]] | TLS 1.3、客户端检查什么、mTLS、测试端点、按层次分析故障 |
| | [[smime-email-encryption_zh\|VI-A-06 S/MIME 邮件加密]] | 用 CMS 签名和加密邮件 |
| SSH | [[ssh-host-and-user-keys_zh\|VI-D-01 SSH 主机密钥与用户密钥]] | 主机身份与用户身份、`known_hosts`、`authorized_keys`、SSH 证书、FreeIPA 域中的 SSH |
| | [[ssh-key-mesh-for-ansible-and-hpc_zh\|VI-D-03 面向 Ansible 与 HPC 的 SSH 密钥网格]] | Ansible 控制机与集群的密钥架构 |
| FreeIPA | [[freeipa-overview-and-planning_zh\|VI-E-01 概述与规划]] | 组件、Rocky 10 的版本、不可逆的决定、我们的部署、参数表 |
| | [[freeipa-server-installation_zh\|VI-E-03 服务器安装]] | 准备虚拟机、防火墙、第一台服务器、验证、第一天的设置 |
| | [[freeipa-dns-records_zh\|VI-E-02 DNS 记录]] | A/PTR、外部 DNS（PowerDNS）上的 SRV/TXT/`ipa-ca`、集成 DNS |
| | [[freeipa-replicas-and-topology_zh\|VI-E-04 副本与拓扑]] | 复制、添加和移除服务器 |
| | [[freeipa-client-enrollment_zh\|VI-E-05 客户端注册]] | Rocky 客户端、Kubernetes 节点、Ubuntu 工作站、automount |
| | [[freeipa-users-groups-and-policy_zh\|VI-E-06 用户、组与策略]] | 用户、组、HBAC、sudo、RBAC、OTP/通行密钥/外部 IdP、ID 范围 |
| | [[freeipa-ldap-and-kerberos_zh\|VI-E-07 LDAP 与 Kerberos]] | 目录结构、绑定账户、Kerberos、两者在各种登录流程中如何协作 |
| | [[freeipa-certificate-authority_zh\|VI-E-08 证书颁发机构]] | Dogtag CA：建立初始信任、签发、配置文件、子 CA、ACME、续期、恢复 |
| | [[freeipa-operations_zh\|VI-E-10 运维]] | 服务、备份与恢复、监控、更新、Ansible、故障排查 |
| Kubernetes | [[kubernetes-trust-freeipa-ca_zh\|VI-F-01 在 Pod 中信任 FreeIPA CA]] | CA ConfigMap、测试 Pod、应用的信任设置、网络路径、轮换 |
| | [[kubernetes-workload-certificates_zh\|VI-F-02 工作负载证书]] | 为 Ingress/Gateway 签发 IdM 证书、TLS Secret、certmonger 与 ACME 自动化 |
| Web 与身份 | [[oauth2-oidc-and-jwt_zh\|VI-H-01 OAuth 2.0、OIDC 与 JWT]] | 带 PKCE 的授权码流程、令牌、JWT 验证 |
| | [[sso-and-keycloak_zh\|VI-H-02 SSO 与 Keycloak]] | 单点登录、生命周期、Keycloak 概念、到 FreeIPA 的 LDAP 联合 |
| | [[linux-identity-sssd-nss-pam_zh\|VI-I-01 Linux 身份：SSSD、NSS 与 PAM]] | FreeIPA 域的客户端一侧、一次 SSH 登录经过本地各层、缓存 |
| | [[identity-across-kubernetes-hpc-cephfs_zh\|VI-I-03 跨 Kubernetes、HPC 与 CephFS 的身份]] | UID/GID 映射、Pod、通过 OIDC 访问 Kubernetes API、CephFS、授权边界、撤销访问 |

## 3. 阅读路线

| 目标 | 按此顺序阅读 |
|---|---|
| 从零理解证书 | 密码学 → PKI 与 X.509 → TLS |
| 搭建 FreeIPA 域 | FreeIPA 概述 → 服务器安装 → DNS 记录 → 副本 → 客户端注册 → 用户、组与策略 → 运维 |
| 让 Pod 通过 TLS 访问 FreeIPA | PKI 与 X.509 → 证书颁发机构第 5 节（建立初始信任）→ 在 Pod 中信任 FreeIPA CA |
| 给内部 Web 应用签发 IdM 证书 | 证书颁发机构第 6 节 → 工作负载证书 |
| 理解 Web 登录 | OAuth 2.0、OIDC 与 JWT → SSO 与 Keycloak |
| 理解 Linux 登录 | Linux 身份 → LDAP 与 Kerberos 第 11 节 → 用户、组与策略（HBAC） |
| 集群的 SSH | SSH 主机密钥与用户密钥 → SSH 密钥网格 |
| 让 JupyterHub、Slurm 和 CephFS 共用一套身份 | SSO 与 Keycloak → Linux 身份 → 跨 Kubernetes、HPC 与 CephFS 的身份 |

## 4. 各项技术的位置

| 技术 | 类型 | 职责 |
|---|---|---|
| X.509 / PKI | 证书框架 | 把公钥绑定到名称；由 CA 为这个绑定担保 |
| TLS | 安全通道 | 认证服务器（可选认证客户端）并加密流量 |
| SSH | 安全远程 shell | 主机密钥认证服务器，用户密钥或 Kerberos 认证用户 |
| OAuth 2.0 | 授权框架 | 让客户端对 API 获得有限、有范围的访问 |
| OpenID Connect | OAuth 之上的认证层 | ID 令牌：标准的、签名的登录结果 |
| SAML 2.0 | 基于 XML 的联合协议 | 签名的断言，主要用于企业和学术界的浏览器 SSO |
| SSO | 能力 | 多个应用复用一次认证 |
| JWT | 令牌格式 | 签名（或加密）的声明 |
| Keycloak | IAM 服务器 | OIDC/SAML 端点、登录流程、令牌、SSO 会话、联合、身份代理 |
| FreeIPA | 身份管理系统 | 用户、组、主机、服务、UID/GID、Kerberos、HBAC、sudo、SSH 密钥、集成 CA、可选 DNS |
| LDAP | 目录协议 | 查找和管理条目；绑定可以检查密码 |
| Kerberos | 票据协议 | 用有时限的票据双向认证，密码不在网络上传输 |
| SSSD | Linux 客户端守护进程 | 把 Linux 连接到 FreeIPA、AD 或 LDAP，并提供缓存 |
| NSS | glibc 名称服务 | 从配置的来源获取用户、组、UID/GID（以及主机、netgroup） |
| PAM | Linux 认证框架 | 认证、账户检查、修改密码、建立会话 |

它们处于不同层次，不是可以互相替代的产品：Keycloak *实现了* OIDC 和 SAML；OIDC *建立在* OAuth 2.0 之上；SSO 是它们提供的一种*能力*。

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

- **私钥从不移动**：不经过 Git、邮件、聊天、ConfigMap 或用户 Pod。含私钥的 `.p12` 同样是机密。别人替你生成的密钥已经暴露给了他。（见 [[pki-and-x509-certificates_zh|VI-A-04 PKI]]）
- **先认证公钥和 CA 证书，再信任它们。** “公开”不等于可信；`ssh-keyscan`、“accept new”和未经验证的下载只是发现，不是验证。（见[[freeipa-certificate-authority_zh#5. 建立对 IdM CA 的初始信任|VI-E-08 建立初始信任]]、[[ssh-host-and-user-keys_zh|VI-D-01 SSH]]）
- **绝不为了让东西跑起来而关闭验证**：不用 `curl -k`、`StrictHostKeyChecking=no`、`ANSIBLE_HOST_KEY_CHECKING=False` 或 `tls_strategy = "insecure"`。应当修好信任。
- **每个身份和角色一把密钥**；按计划轮换；一旦泄露立即吊销。
- **签名认证的是密钥，不是人。** 证书、策略和密钥保管把两者联系起来。
- **前向保密**来自临时密钥交换（TLS 1.3、SSH）；S/MIME 这类存储消息的加密没有前向保密。（见 [[smime-email-encryption_zh|VI-A-06 S/MIME]]）
- **保持信任域分离**：IdM CA、Kubernetes 集群 CA、OIDC 签名密钥、Kerberos 密钥和 CephX 密钥各自回答不同的问题。（见[[kubernetes-trust-freeipa-ca_zh#7. 保持信任域分离|VI-F-01 信任域]]）
- **一切都会过期，没有什么能被即时吊销**：用告警规划续期，并明确设计撤销访问的流程。（见[[freeipa-certificate-authority_zh#14. 监控到期时间|VI-E-08 监控到期]]、[[identity-across-kubernetes-hpc-cephfs_zh#9. 撤销访问与吊销延迟|VI-I-03 吊销延迟]]）
- **持有者凭证**（令牌、Kerberos 缓存、CephX 密钥）谁持有谁就能用；不要让它们出现在 URL、日志和用户可控的容器中。
- **端点是极限**：被攻破的客户端或服务器能看到明文，也能使用已加载的密钥。算法选择与后量子迁移见[[cryptography-fundamentals_zh#11. 算法选择与后量子迁移|VI-A-02 算法]]。

## 7. 图

这些目录中共有四张图；笔记中嵌入了它们，并引用其中的面板和步骤编号。

| 图 | 讲解它的笔记 |
|---|---|
| [VI-A-05 一张图看懂 PKI](pki_keys_signatures_certificates.svg)：密钥 → 签名 → CSR → 证书 → TLS | [[pki-and-x509-certificates_zh\|VI-A-04 PKI 与 X.509]] |
| [VI-A-03 密码学、证书、S/MIME 与 SSH](cryptography_ssh_workflow_a3.svg)，面板 ①–⑨ | 密码学（①②）、PKI（③）、TLS（④）、S/MIME（⑤）、SSH 密钥（⑥⑨）、SSH 密钥网格（⑦⑧） |
| [VI-E-09 FreeIPA CA → Kubernetes 工作流程](freeipa_ca_kubernetes_workflow_a3.svg) | FreeIPA 服务器安装与证书颁发机构（阶段 0–4）、Kubernetes 信任（5–7、C1–C4）、工作负载证书（8–9） |
| [VI-I-02 统一身份工作流程](identity_workflow_a3.svg)，A、B、F、P 区 | OAuth/OIDC（A）、SSO 与 Keycloak（A19–A24、P4–P5）、Linux 身份（B）、跨系统身份（F、P） |

## 8. 约定

- **只针对 Rocky Linux 10。** Rocky 10.3 提供的版本：FreeIPA 4.13、389 Directory Server 3.x（LMDB）、SSSD 2.13（完整列表见[[freeipa-overview-and-planning_zh#2. Rocky Linux 10 提供的版本|VI-E-01 这里]]）。密码学、TLS 和 SSH 笔记描述的是 OpenSSL 3.5 和 OpenSSH 10 的行为；请在主机上用 `openssl version` 和 `ssh -V` 核对。Keycloak 示例假定为 Keycloak 26。
- **两套示例。** FreeIPA 和 Kubernetes 笔记使用我们的部署：域 `idm.example.com`，领域 `IDM.EXAMPLE.COM`，服务器 `ipa01/02/03` 位于 `192.168.1.50–52`（见[[freeipa-overview-and-planning_zh#4. 我们的部署一览|VI-E-01 部署]]）。Web 身份笔记沿用身份工作流程图中的名称：Keycloak `auth.example.org`，领域 `hpc`，IdM `ipa.example.org`，Kerberos 领域 `EXAMPLE.ORG`，用户 alice，UID 10001。
- **只用占位值。** 不出现真实的名称、地址或机密；只记录机密存放在哪里，绝不记录机密本身。
- **每篇笔记都有英文版和中文版**，在开头互相链接。笔记之间的链接指向保存细节的那一节；一个主题只存在于一篇笔记中。
