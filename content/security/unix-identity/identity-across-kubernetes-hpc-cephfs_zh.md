---
title: "VI-I-03 跨系统身份"
unlisted: true
permalink: infra/web_and_cross_system_identity/identity_across_kubernetes_hpc_cephfs_zh
---

[[identity-across-kubernetes-hpc-cephfs_en|VI-I-03 English]] · [[security/unix-identity/index|VI-I Unix 身份]] · [[identity-and-pki-overview_zh|VI-A-01 身份与 PKI 总览]]

同一个人 alice，会以多种身份出现：在网页上是一个 OIDC 主体，在 Linux 上是一个 Kerberos 主体和一个 UID 号码，在 Kubernetes 里是一个用户名，在 Slurm 里是作业的属主，在 CephFS 上是文件的属主。这就像一个人同时有护照、工牌和借书证。

这一篇讲这些身份怎样对应起来、谁有权把一种转换成另一种，以及每个系统的权限范围到哪里为止。它建立在 [[oauth2-oidc-and-jwt_zh|VI-H-01 OAuth 2.0 与 OIDC]]、[[sso-and-keycloak_zh|VI-H-02 SSO 与 Keycloak]] 和 [[linux-identity-sssd-nss-pam_zh|VI-I-01 Linux 身份]]之上。

![VI-I-02 统一身份工作流程（A3，英文）。F 区（工作负载与共享存储，F1–F7）和 P 区（开通，P1–P7）是本篇的主题；“令牌、票据与缓存”表是第 9 节的基础](identity_workflow_a3.svg)

示例：alice，`alice@EXAMPLE.ORG`，UID/GID 10001（用户私有组），属于 `researchers`（GID 10020）；Keycloak 领域 `hpc` 位于 `auth.example.org`。

## 1. 两条路径，一个身份来源

```mermaid
flowchart TD
    subgraph F[FreeIPA：身份权威]
        D[LDAP：用户和组]
        T[Kerberos KDC：认证]
        P[UID/GID、HBAC、sudo、SSH 密钥]
    end
    U[用户]
    U --> W[Web：Portal / JupyterHub / Grafana]
    U --> L[Linux：SSH / 登录节点 / 登录 Pod]
    W -->|OIDC| K[Keycloak]
    L -->|NSS / PAM| S[SSSD]
    K -->|LDAP 联合：查找和绑定| D
    S -->|LDAP：身份和策略| D
    S -->|Kerberos：认证| T
    S --> P
```

| 方面 | Keycloak | SSSD |
|---|---|---|
| 为谁服务 | 网页应用和 API | Linux 机器和登录服务 |
| 怎样部署 | 一个中央服务 | 在每台需要它的 Linux 机器上运行一个后台服务 |
| 提供什么 | OIDC、OAuth 2.0、SAML | NSS、PAM、SSH 密钥查询、sudo、autofs、D-Bus InfoPipe |
| 怎样连到 FreeIPA | 从 LDAP 读用户（查找和绑定），可选 Kerberos/SPNEGO | IPA 提供者：用 LDAP 获取账户和规则，用 Kerberos 登录，使用机器 keytab |
| 登录方式 | 密码（+ 一次性验证码或通行密钥）、通过 SPNEGO 的 Kerberos、外部登录提供方 | 密码（+ 一次性验证码）、SSH 密钥（配合 sshd）、Kerberos 票据（配合 sshd GSSAPI）、智能卡 |
| 结果 | 签了名的令牌和网页会话 | 查用户、检查登录、检查访问，以及一张 Kerberos TGT |
| 缓存 | Infinispan；会话存进数据库（Keycloak 26+） | 属性、组、规则，可选地保存登录信息 |

两条路径共用一个来源，**除此之外什么都不共用**：Keycloak 登录不会给你 Kerberos 票据、SSH 登录或 Linux 会话，Linux 登录也不会创建 Keycloak 会话。

## 2. 连接 Web 与 Linux 两条路径

从网页进入 Linux 而不用再输一次密码，需要专门搭建一座可信的桥梁：

| 机制 | 怎样工作 | 说明 |
|---|---|---|
| FreeIPA 外部 IdP | KDC 通过设备授权把登录委托给 Keycloak，然后签发 TGT（[[sso-and-keycloak_zh#8.5 反方向：FreeIPA 委托给 Keycloak\|VI-H-02 反向委托]]） | 真正的 Kerberos 票据；Rocky 10 上的 FreeIPA 4.13 支持 |
| SSSD `idp` 提供者（SSSD 2.11+） | Linux 从 Keycloak 的 REST API 读用户和组，并用设备授权登录 | 不需要 FreeIPA；比较新，要确认它在你的版本上是否足够成熟 |
| 基于 OIDC 的 SSH CA | OIDC 登录之后，一个 CA 服务签发短期的 SSH 用户证书；sshd 通过 `TrustedUserCAKeys` 信任这个 CA（见 [[ssh-host-and-user-keys_zh#9. SSH 证书\|VI-D-01 SSH 证书]]） | 证书里的主体必须通过一条受保护的规则映射到 Linux 用户名 |
| 受信任的启动器（Open OnDemand、JupyterHub spawner、网页终端） | 网页应用通过 OIDC 让用户登录，把 `(iss, sub)` 映射到一个 Linux 账户，并以这个 UID 启动程序或 Pod | 启动器的权力很大，要相应地加强保护 |
| Kerberos SPNEGO（反方向） | 有 TGT 的用户不用密码就能登录 Keycloak | Linux → Web |

## 3. SSSD 应该部署在哪里

只在 Linux 确实需要查询集中账户或检查登录的地方部署 SSSD，而不是习惯性地到处安装。

| 组件 | 需要 SSSD 吗？ |
|---|---|
| FreeIPA 服务器 | 服务器安装时已经配置好 |
| Keycloak 服务器 | 从 LDAP 读用户不需要；只有用 Keycloak 的 SSSD 提供者时才需要 |
| Kubernetes 控制平面 | API 登录不需要（API 服务器自己检查 OIDC 令牌）；只在需要集中 SSH 登录这些机器时才需要（[[freeipa-client-enrollment_zh#3. Kubernetes 节点\|VI-E-05 注册节点]]） |
| Kubernetes 工作节点 | 要看机器登录的需要，以及应用是否依赖这台机器上的用户查询 |
| Slurm 登录节点 | 如果 Linux 登录由 FreeIPA 管理，就需要 |
| Slurm 计算节点 | 通常需要，见下文 |
| 一个人专用的登录 Pod | 要看 SSH、PAM 和实时查询的需要（第 4 节） |
| JupyterHub | OIDC 登录本身不需要；其他情况要看用哪种 spawner，见下文 |
| Ceph 服务器 | 不需要：CephX 检查客户端，MDS 只认 UID/GID 号码 |

**Slurm 计算节点**上，每个节点都需要同样的 UID/GID 和组查询，因为 `slurmd` 以用户身份启动作业步骤。通常的办法是用 SSSD；也可以用 Slurm 的 `nss_slurm` 模块，或者让各节点上的文件保持同步。大集群上要避免每个作业都引发大量查询（Slurm 可以随作业把用户的组列表一起发过去）。

**JupyterHub** 只有在以 Linux 用户身份启动本地程序时（LocalProcessSpawner、SystemdSpawner、batchspawner），才需要 SSSD 或别的 NSS 来源。KubeSpawner 则是在 Pod 规格里设置 UID/GID。

## 4. Pod 内的身份

**机器上的 SSSD 不会让 Pod 像这台机器一样查用户。**容器里的 NSS、PAM、用户文件和 SSSD 套接字是分开的。可选的办法：

1. **写入条目：**一个受信任的控制器把用户的 `passwd`/`group` 行写进容器（init 容器或生成的文件）。对只需要 `whoami`、`$HOME` 和 `ls -l` 的大多数工具，这就够了。
2. **共用机器的 SSSD：**挂载机器的 `/var/lib/sss/pipes`，并在镜像里装 `libnss_sss`。这会把 Pod 和这台机器的设置以及 SSSD 版本绑在一起。
3. **在 Pod 里运行 SSSD：**只有在 Pod 里需要 SSH 密码登录、PAM 访问检查或实时查询组时才这样做；它需要自己的设置，Kerberos 还需要一个 keytab（绝不能是机器的）。

对一个不需要 SSH 密码登录的个人 Pod，由一个受信任的 Pod 管理服务在 FreeIPA 里查出 alice 的 UID/GID 并设置好：

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: jupyter-alice
  namespace: user-alice
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    supplementalGroups: [10020]          # researchers
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: notebook
      image: registry.example.org/hpc/jupyter:2026.11
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: home
          mountPath: /home/alice
  volumes:
    - name: home
      persistentVolumeClaim:
        claimName: home-alice
```

- `runAsUser` **只有在用户不能自己选择时**才能起到保护作用。用准入控制强制执行这种映射：Pod 安全准入 `restricted`，再加一个把每个命名空间或用户绑到它的 UID/GID 的规则引擎（ValidatingAdmissionPolicy、Kyverno 或 Gatekeeper）。禁止特权容器、`hostPath` 卷和机器的命名空间。
- 共享家目录卷上不要用 `fsGroup`：对支持它的卷类型，kubelet 可能会把里面每个文件的组属主和权限都改掉。
- `supplementalGroupsPolicy: Strict`（较新的 Kubernetes）阻止镜像 `/etc/group` 里的组被悄悄加上。
- 用户命名空间（`hostUsers: false`）会改变机器和共享文件系统看到的 UID；和 CephFS 一起用时要仔细想清楚。

## 5. 从 (iss, sub) 到 UID 和 GID

网页用 `(iss, sub)` 识别 alice；Linux 用号码识别程序和文件属主。两者不是一回事，必须有一个环节来转换：

| 属性 | alice | bob |
|---|---|---|
| OIDC 用户 | `(https://auth.example.org/realms/hpc, 8f92d317-…-3c5e7d2b1f04)` | bob 的 `(iss, sub)` |
| FreeIPA 用户名 | alice | bob |
| Kerberos 主体 | `alice@EXAMPLE.ORG` | `bob@EXAMPLE.ORG` |
| UID | 10001 | 10002 |
| 主 GID（用户私有组） | 10001 | 10002 |
| 附加组 | 10020（researchers） | 10020（researchers） |
| 家目录 | `/home/alice` | `/home/bob` |

- 网页应用或资源管理器必须保存一份**清楚的、受保护的对照表**，把两者对应起来。绝不要信任用户自己发来的 UID/GID，也不要随意信任令牌里的任意声明。
- 最好的做法：用一个永远不变的 ID，在 FreeIPA 里查 UID/GID（为什么单靠 `sub` 不稳定，见 [[sso-and-keycloak_zh#7. 应用自己的用户记录|VI-H-02 单点登录与 Keycloak §7]]）。
- 如果 UID/GID 作为令牌里的声明传过来（Keycloak 给 `uidNumber` 用的 LDAP 属性映射器），这个属性在整条链路上都必须是只读的：只读的 LDAP 映射器、在 Keycloak 用户资料里只有管理员能改、关掉非托管属性。不然用户可能在账户页面里改掉自己的 UID。

## 6. 用 Keycloak 访问 Kubernetes API

API 服务器可以自己检查 Keycloak 的令牌，用 `--oidc-*` 参数，或者用结构化的 `AuthenticationConfiguration`（Kubernetes 1.30 起为 beta，1.34 起稳定），后者支持多个签发者，以及用 CEL 规则映射声明：

```yaml
apiVersion: apiserver.config.k8s.io/v1beta1   # 使用你的集群支持的版本
kind: AuthenticationConfiguration
jwt:
  - issuer:
      url: https://auth.example.org/realms/hpc
      audiences: ["kubernetes"]
    claimMappings:
      username:
        claim: preferred_username
        prefix: "oidc:"
      groups:
        claim: groups
        prefix: "oidc:"
```

- `kubectl` 通过一个登录插件（比如 kubelogin）获取令牌，插件负责执行浏览器或设备流程。
- Kubernetes 按惯例把 **ID 令牌**当作持有者令牌，并用一个集群专用的受众：这是“ID 令牌不是给 API 用的”这条规则有文档写明的例外（[[oauth2-oidc-and-jwt_zh#3.1 三种令牌，不可互换|VI-H-01 三种令牌]]）。
- 登录只给出一个用户名和一些组；绑定到 `oidc:alice` 或 `oidc:researchers` 的 **RBAC** 决定这些用户和组能做什么。
- `preferred_username` 可能会变；用 `sub`（加前缀）更可靠，代价是 RBAC 绑定更难读懂。
- API 服务器必须信任 Keycloak HTTPS 证书的 CA，这和信任 Keycloak 的 JWKS 签名密钥、信任集群自己的 CA 是不同的事（[[kubernetes-trust-freeipa-ca_zh#7. 保持信任域分离|VI-F-01 信任域]]）。

## 7. CephFS 与共享家目录

CephFS 用 UID/GID 号码记录文件归谁。两个互相独立的层次决定一件事是否允许：

1. **CephX** 检查 Ceph 客户端（一个节点，或 ceph-csi 插件），它的 **caps** 写明这个客户端能访问什么：哪个文件系统、哪个路径、读还是写、是否 `root_squash`。
2. **POSIX** 权限位和 ACL，由 MDS 和客户端按发出请求的程序的 UID/GID 来检查。

```bash
# 只能访问文件系统 "cephfs" 中 /home/alice 的客户端密钥
ceph fs authorize cephfs client.home-alice /home/alice rw
# 给该目录设置 100 GiB 配额
setfattr -n ceph.quota.max_bytes -v 107374182400 /mnt/cephfs/home/alice
```

```mermaid
flowchart TD
    F[FreeIPA：alice 10001/10001，researchers 10020]
    F --> M[受信任的映射和准入策略]
    M --> A[登录 Pod：以 10001:10001 运行]
    M --> B[Jupyter Pod：以 10001:10001 运行]
    F --> C[计算节点上的 Slurm 作业：经 NSS/SSSD 以 10001:10001 运行]
    A --> X[节点内核客户端或 ceph-csi，带路径 caps 的 CephX 密钥]
    B --> X
    C --> X
    X --> H[CephFS /home/alice，属主 10001:10001，权限 0700]
```

- 各处 UID/GID 都一样时，alice 在登录节点、Jupyter Pod 和 Slurm 作业里用的是同一个家目录。
- **MDS 信任客户端机器报告的 UID/GID。**在持有 CephX 密钥的机器上拥有 root 权限的人，或者拿到密钥本身的人，都能在这把密钥的路径 caps 范围内冒充任何 UID。所以 CephX 密钥只能留在受信任的部分（节点或 ceph-csi，绝不在用户容器里），caps 尽可能窄，并且禁止特权容器和 `hostPath`。
- SSSD 不挂载 CephFS、不创建家目录、不签发 CephX 密钥，也不隔离容器。开通账户时，要用正确的属主和权限创建家目录（第 10 节）。

怎样用受限的 CephX 密钥挂载 CephFS，以及 POSIX 权限在挂载后的文件系统上怎样生效，见 [[cephfs-mounting-and-permissions_zh|III-E-11 CephFS 挂载与权限]]。

## 8. 谁授权什么

| 操作 | 由谁决定 |
|---|---|
| 用户账户的全生命周期管理 | FreeIPA |
| 网页登录 | Keycloak / OIDC |
| 网页 API 访问 | 检查访问令牌，以及 API 自己的规则 |
| Linux 登录 | SSH / PAM / SSSD / FreeIPA HBAC |
| UID/GID 和组查询 | NSS / SSSD / FreeIPA |
| sudo | 通过 SSSD 下发的 FreeIPA sudo 规则，密码由 PAM 检查 |
| Kerberos 服务 | 用服务的 keytab 检查服务票据 |
| Kubernetes API | Kubernetes 登录（OIDC、服务账户令牌、客户端证书）和 RBAC |
| Pod 以谁的身份运行、Pod 之间怎样隔离 | `securityContext`、Pod 安全准入、准入策略 |
| Slurm 自己各个服务之间的信任 | MUNGE（或 Slurm 的 `auth/slurm` 插件） |
| Slurm 作业和资源 | 关联（association）、账户、分区、QoS、限制 |
| SSH 到计算节点 | `pam_slurm_adopt`（只放行在这个节点上有作业的用户）加上 HBAC |
| Ceph 客户端能访问什么 | CephX 和 caps |
| CephFS 文件访问 | POSIX UID/GID、权限和 ACL |

**“你是谁”可以集中存在一个地方；“你能做什么”永远做不到。**仅仅登录门户，不会让你在 Kubernetes、Slurm、SSH 或 CephFS 里得到任何权限。

## 9. 撤销访问与吊销延迟

在 FreeIPA 里停用 alice，会立即阻止新的密码登录。已经签发的凭证则按各自的时间表过期，就像一张门禁卡在到期日之前一直能用：

| 凭证 | 有效期到 | 立即停用的办法 |
|---|---|---|
| Keycloak SSO 会话 | SSO Session Idle / Max | 在 Keycloak 里注销这个用户的会话 |
| 访问令牌（JWT） | `exp`（默认 5 分钟） | 把有效期设短，或者让 API 每次都向 Keycloak 查询（内省） |
| 刷新 / 离线令牌 | SSO 会话结束 / Offline Session Idle | 注销会话；撤销离线令牌 |
| 应用会话 | 由应用决定 | 后端通道登出，或在应用里由管理员操作 |
| Kerberos TGT | 票据寿命（默认 1 天） | 无法收回；服务可以再次检查账户 |
| SSSD 缓存 / 保存的登录信息 | `entry_cache_timeout` / 离线规则 | 在客户端上执行 `sss_cache -E` |
| 正在运行的 SSH 会话、Pod、Slurm 作业 | 直到结束 | 结束会话、删除 Pod、`scancel` 作业 |
| 用户能接触到的服务持有的 CephX 密钥 | 直到被移除 | `ceph auth rm` 或更换密钥 |

持有者凭证（令牌、Kerberos 缓存、CephX 密钥）谁拿着谁就能用，就像现金：别让它们出现在网址、日志和用户能控制的容器里。

## 10. 端到端开通一个用户

下表按顺序列出图中 P 区的各个步骤，并注明每一步在哪里讲解：

| 步骤 | 做什么 | 在哪里 |
|---|---|---|
| P1 | `ipa user-add alice`：从 ID 范围分配 UID/GID、用户私有组、加入 `researchers`、初始密码或一次性验证码令牌、SSH 公钥 | [[freeipa-users-groups-and-policy_zh#2. 用户\|VI-E-06 用户]] |
| P2 | HBAC 规则 researchers → login-nodes → sshd；sudo 规则；票据和密码规则 | [[freeipa-users-groups-and-policy_zh#6. 基于主机的访问控制（HBAC）\|VI-E-06 HBAC]]、[[freeipa-users-groups-and-policy_zh#7. sudo 规则\|VI-E-06 sudo]] |
| P3 | 让机器加入域：keytab、`sssd.conf`、authselect、sshd | [[freeipa-client-enrollment_zh\|VI-E-05 客户端注册]] |
| P4 | Keycloak 领域 `hpc`：从 FreeIPA 的 LDAP 读用户，浏览器登录时用一次性验证码或通行密钥 | [[sso-and-keycloak_zh#8.1 LDAP 用户联合（通常的方式）\|VI-H-02 LDAP 联合]] |
| P5 | OIDC 客户端：`portal`、`jupyterhub`、`kubernetes`；为 `hpc-api` 配置受众映射器 | [[oauth2-oidc-and-jwt_zh#4. 带 PKCE 的授权码流程，逐步说明\|VI-H-01 授权码流程]]、第 6 节 |
| P6 | 在 CephFS 上创建 `/home/alice`，属主 10001:10001，权限 0700，带空间上限（配额）；CephX 密钥只给节点和 ceph-csi | 第 7 节 |
| P7 | 把 Keycloak 事件、KDC 和 LDAP 日志、SSSD、sshd 和 sudo 日志、Kubernetes 审计和 Slurm 记账收集到一个地方 | [[sso-and-keycloak_zh#4. 一张图看懂 Keycloak\|VI-H-02 Keycloak 事件]]、[[freeipa-operations_zh\|VI-E-10 运维]] |

有人离开时，顺序反过来：先在 FreeIPA 里停用这个人，再逐项处理第 9 节的表。

## 11. 参考资料

- Kubernetes：[认证（OIDC 与结构化配置）](https://kubernetes.io/docs/reference/access-authn-authz/authentication/)、[安全上下文](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/)。
- [CephFS 客户端授权](https://docs.ceph.com/en/latest/cephfs/client-auth/)。
- [Slurm 文档](https://slurm.schedmd.com/documentation.html)。
- [SSSD 2.11.0 发行说明](https://sssd.io/release-notes/sssd-2.11.0.html)（`idp` 提供者）；FreeIPA [外部 IdP 设计](https://freeipa.readthedocs.io/en/latest/designs/external-idp/external-idp.html)。
