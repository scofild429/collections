---
title: "VI.I.03 跨 Kubernetes、HPC 与 CephFS 的身份"
unlisted: true
permalink: infra/web_and_cross_system_identity/identity_across_kubernetes_hpc_cephfs_zh
---

[[identity-across-kubernetes-hpc-cephfs_en|VI.I.03 English]] · [[security/identity/unix-identity/index|VI.I.00 跨系统 Unix 身份]] · [[identity-and-pki-overview_zh|VI.A.01 身份与 PKI 总览]]

同一个人 alice，在 Web 中是一个 OIDC 主体，在 Linux 上是 Kerberos 主体和 UID，在 Kubernetes 中是一个用户名，在 Slurm 中是作业的属主，在 CephFS 上是文件的属主。本篇说明这些身份如何对应、谁有权把一种身份转换成另一种，以及每个系统的权限边界在哪里。它建立在 [[oauth2-oidc-and-jwt_zh|VI.H.01 OAuth 2.0 与 OIDC]]、[[sso-and-keycloak_zh|VI.H.02 SSO 与 Keycloak]] 和 [[linux-identity-sssd-nss-pam_zh|VI.I.01 Linux 身份]]之上。

![VI.I.02 统一身份工作流程（A3，英文）。F 区（工作负载与共享存储，F1–F7）和 P 区（开通，P1–P7）是本篇的主题；“令牌、票据与缓存”表是第 9 节的基础](identity_workflow_a3.svg)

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
| 服务对象 | Web 应用和 API | Linux 主机和登录服务 |
| 部署方式 | 一个中央服务 | 每台需要它的 Linux 客户端上的守护进程 |
| 提供的接口 | OIDC、OAuth 2.0、SAML | NSS、PAM、SSH 密钥查询、sudo、autofs、D-Bus InfoPipe |
| 与 FreeIPA 的连接 | LDAP 联合（查找和绑定），可选 Kerberos/SPNEGO | IPA 提供者：LDAP 获取身份和策略，Kerberos 认证，主机 keytab |
| 接受的凭据 | 密码（+OTP 或通行密钥）、通过 SPNEGO 的 Kerberos、外部 IdP | 密码（+OTP）、SSH 密钥（配合 sshd）、Kerberos 票据（配合 sshd GSSAPI）、智能卡 |
| 结果 | 签名的令牌和 Web 会话 | 名称解析、认证、访问检查以及 Kerberos TGT |
| 缓存 | Infinispan；会话持久化在数据库中（Keycloak 26+） | 属性、组、策略，可选的凭据缓存 |

两条路径共享同一个来源，**除此之外什么都不共享**：Keycloak 登录不会带来 Kerberos 票据、SSH 凭据或 Linux 会话，Linux 登录也不会创建 Keycloak 会话。

## 2. 连接 Web 与 Linux 两条路径

从 Web 无密码访问 Linux，需要一个明确、受信任的机制：

| 机制 | 工作方式 | 说明 |
|---|---|---|
| FreeIPA 外部 IdP | KDC 通过设备授权把登录委托给 Keycloak，并签发 TGT（见[[sso-and-keycloak_zh#8.5 反方向：FreeIPA 委托给 Keycloak\|VI.H.02 反向委托]]） | 真正的 Kerberos 凭据；Rocky 10 上的 FreeIPA 4.13 支持 |
| SSSD `idp` 提供者（SSSD 2.11+） | Linux 从 Keycloak 的 REST API 读取用户和组，用设备授权认证 | 不需要 FreeIPA；较新，需确认在你的版本上是否成熟 |
| 基于 OIDC 的 SSH CA | OIDC 登录后，CA 服务签发短期的 SSH 用户证书；sshd 通过 `TrustedUserCAKeys` 信任该 CA（见 [[ssh-host-and-user-keys_zh#9. SSH 证书\|VI.D.01 SSH 证书]]） | 证书主体必须按受保护的规则映射到 Linux 用户名 |
| 受信任的启动器（Open OnDemand、JupyterHub spawner、Web 终端） | Web 应用通过 OIDC 认证，把 `(iss, sub)` 映射到 Linux 账户，并以该 UID 启动进程或 Pod | 启动器权限极高，必须相应地加以保护 |
| Kerberos SPNEGO（反方向） | 持有 TGT 的用户无需密码登录 Keycloak | Linux → Web |

## 3. SSSD 应该部署在哪里

只在 Linux 确实需要集中身份解析或认证的地方部署 SSSD，而不是条件反射地到处安装。

| 组件 | 需要 SSSD 吗？ |
|---|---|
| FreeIPA 服务器 | 服务器安装时已经配置好 |
| Keycloak 服务器 | LDAP 联合不需要；只有使用 Keycloak 的 SSSD 联合提供者时才需要 |
| Kubernetes 控制平面 | API 认证不需要（API 服务器自己验证 OIDC 令牌）；只在需要集中 SSH 登录主机时才需要（见[[freeipa-client-enrollment_zh#3. Kubernetes 节点\|VI.E.05 注册节点]]） |
| Kubernetes 工作节点 | 取决于主机登录需求，以及工作负载是否依赖主机的名称解析 |
| Slurm 登录节点 | 如果由 FreeIPA 管理 Linux 登录，就需要 |
| Slurm 计算节点 | 每个节点都必须有一致的 UID/GID 和组解析，因为 `slurmd` 以用户身份启动作业步骤。通常用 SSSD；替代方案有 Slurm 的 `nss_slurm` 模块或同步的文件。规模很大时要避免每个作业都触发查询风暴（Slurm 可以随作业发送用户的组列表） |
| 单独的登录 Pod | 取决于 SSH、PAM 和动态查询的需求（第 4 节） |
| JupyterHub | OIDC 登录本身不需要；如果它以 Linux 用户身份启动本地进程（LocalProcessSpawner、SystemdSpawner、batchspawner），就需要（或其他 NSS 来源）。KubeSpawner 则在 Pod 规格中设置 UID/GID |
| Ceph 服务器 | 不需要：CephX 认证客户端，MDS 只使用数字 UID/GID |

## 4. Pod 内的身份

**主机上的 SSSD 不会让 Pod 拥有主机的身份解析能力。** 容器内的 NSS、PAM、用户文件和 SSSD 套接字是另一回事。可选做法：

1. **静态注入：** 受信任的控制器把用户的 `passwd`/`group` 条目写进容器（init 容器或生成的文件）。对于只需要 `whoami`、`$HOME` 和 `ls -l` 正常工作的大多数工具，这就够了。
2. **共享主机的 SSSD：** 挂载主机的 `/var/lib/sss/pipes`，并在镜像中安装 `libnss_sss`。这会把 Pod 与主机的配置和 SSSD 版本绑在一起。
3. **Pod 内运行 SSSD：** 只有在 Pod 内需要 SSH 密码登录、PAM 访问检查或动态组解析时才需要；它需要自己的配置，Kerberos 还需要 keytab（绝不是主机的）。

对于不需要 SSH 密码登录的单用户 Pod，由受信任的 Pod 管理服务在 FreeIPA 中查出 alice 的 UID/GID 并设置：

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

- **只有在用户无法自己选择时**，`runAsUser` 才是安全边界。用准入控制强制映射：Pod 安全准入 `restricted`，再加上把每个命名空间或用户绑定到其 UID/GID 的策略引擎（ValidatingAdmissionPolicy、Kyverno 或 Gatekeeper）。禁止特权容器、`hostPath` 卷和主机命名空间。
- 共享家目录卷上避免使用 `fsGroup`：对于支持它的卷类型，kubelet 可能递归地修改组属主和权限。
- `supplementalGroupsPolicy: Strict`（较新的 Kubernetes）阻止镜像 `/etc/group` 中定义的组被悄悄加上。
- 用户命名空间（`hostUsers: false`）会改变主机和共享文件系统看到的 UID；与 CephFS 一起使用时要仔细评估。

## 5. 从 (iss, sub) 到 UID 和 GID

Web 用 `(iss, sub)` 标识 alice；Linux 用数字标识进程和文件属主。两者不是一回事，必须有东西做转换：

| 属性 | alice | bob |
|---|---|---|
| OIDC 用户 | `(https://auth.example.org/realms/hpc, 8f92d317-…-3c5e7d2b1f04)` | bob 的 `(iss, sub)` |
| FreeIPA 用户名 | alice | bob |
| Kerberos 主体 | `alice@EXAMPLE.ORG` | `bob@EXAMPLE.ORG` |
| UID | 10001 | 10002 |
| 主 GID（用户私有组） | 10001 | 10002 |
| 附加组 | 10020（researchers） | 10020（researchers） |
| 家目录 | `/home/alice` | `/home/bob` |

- Web 应用或资源管理器必须维护一个**明确、受保护的映射**。绝不信任用户提交的 UID/GID，也不信任任意的令牌声明。
- 首选做法：以稳定标识为键，在 FreeIPA 中查找 UID/GID（为什么单靠 `sub` 不稳定，见[[sso-and-keycloak_zh#7. 应用自己的用户记录|VI.H.02 这里]]）。
- 如果 UID/GID 以令牌声明的形式传递（Keycloak 对 `uidNumber` 的 LDAP 属性映射器），该属性必须端到端只读：只读的 LDAP 映射器、在 Keycloak 用户资料中仅管理员可改、禁用非托管属性。否则用户可能在账户控制台里修改自己的 UID。

## 6. 用 Keycloak 访问 Kubernetes API

API 服务器可以自己验证 Keycloak 的令牌，使用 `--oidc-*` 参数或结构化的 `AuthenticationConfiguration`（Kubernetes 1.30 起为 beta，1.34 起稳定），后者支持多个签发者和 CEL 声明映射：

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

- `kubectl` 通过凭据插件（例如 kubelogin）获得令牌，插件执行浏览器或设备流程。
- Kubernetes 习惯上把 **ID 令牌**用作持有者令牌，并使用集群专用的受众：这是“ID 令牌不用于 API”这条规则有文档说明的例外（见[[oauth2-oidc-and-jwt_zh#3.1 三种令牌，不可互换|VI.H.01 三种令牌]]）。
- 认证只得到用户名和组；它们能做什么由绑定到 `oidc:alice` 或 `oidc:researchers` 的 **RBAC** 决定。
- `preferred_username` 可能改变；映射 `sub`（加前缀）更可靠，代价是 RBAC 绑定不那么易读。
- API 服务器必须信任 Keycloak HTTPS 证书的 CA，它与 Keycloak 的 JWKS 签名密钥以及集群自己的 CA 都是不同的信任锚（见[[kubernetes-trust-freeipa-ca_zh#7. 保持信任域分离|VI.F.01 信任域]]）。

## 7. CephFS 与共享家目录

CephFS 以数字 UID/GID 记录属主。两个相互独立的层次决定一个操作是否允许：

1. **CephX** 认证 Ceph 客户端（一个节点，或 ceph-csi 插件），它的 **caps** 说明这个客户端能访问什么：哪个文件系统、哪个路径、读还是写、是否 `root_squash`。
2. **POSIX** 权限位和 ACL，由 MDS 和客户端针对调用进程的 UID/GID 求值。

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

- UID/GID 一致时，alice 在登录节点、Jupyter Pod 和 Slurm 作业中使用同一个家目录。
- **MDS 信任客户端主机报告的 UID/GID。** 谁在持有 CephX 密钥的主机上有 root 权限、或拿到了密钥本身，谁就能在该密钥的路径 caps 范围内冒充任何 UID。所以 CephX 密钥只能留在受信任的组件中（节点或 ceph-csi，绝不在用户容器里），caps 尽可能窄，并且禁止特权容器和 `hostPath`。
- SSSD 不挂载 CephFS、不创建家目录、不签发 CephX 密钥，也不隔离容器。开通用户时要以正确的属主和权限创建家目录（第 10 节）。

怎样用受限的 CephX 密钥挂载 CephFS，以及 POSIX 权限在挂载后的文件系统上怎样生效，见 [[cephfs-mounting-and-permissions_zh|III.E.11 CephFS 挂载与权限]]。

## 8. 谁授权什么

| 操作 | 由谁决定 |
|---|---|
| 用户身份生命周期 | FreeIPA |
| Web 登录 | Keycloak / OIDC |
| Web API 访问 | 访问令牌验证和 API 自己的策略 |
| Linux 登录 | SSH / PAM / SSSD / FreeIPA HBAC |
| UID/GID 和组解析 | NSS / SSSD / FreeIPA |
| sudo | 通过 SSSD 下发的 FreeIPA sudo 规则，由 PAM 认证 |
| Kerberos 服务 | 用服务的 keytab 检查服务票据 |
| Kubernetes API | Kubernetes 认证（OIDC、服务账户令牌、客户端证书）和 RBAC |
| Pod 运行时身份与隔离 | `securityContext`、Pod 安全准入、准入策略 |
| Slurm 守护进程之间的信任 | MUNGE（或 Slurm 的 `auth/slurm` 插件） |
| Slurm 作业与资源 | 关联（association）、账户、分区、QoS、限制 |
| SSH 到计算节点 | `pam_slurm_adopt`（只允许在该节点上有作业的用户）加上 HBAC |
| Ceph 客户端的访问范围 | CephX 和 caps |
| CephFS 文件访问 | POSIX UID/GID、权限和 ACL |

**身份可以集中；授权永远不会集中。** 登录门户本身不会在 Kubernetes、Slurm、SSH 或 CephFS 中授予任何权限。

## 9. 撤销访问与吊销延迟

在 FreeIPA 中停用 alice 会立即阻止新的密码登录。但已经签发的东西按各自的时间表过期：

| 产物 | 有效到 | 要立即生效 |
|---|---|---|
| Keycloak SSO 会话 | SSO Session Idle / Max | 在 Keycloak 中注销该用户的会话 |
| 访问令牌（JWT） | `exp`（默认 5 分钟） | 短寿命，或在 API 端使用内省 |
| 刷新 / 离线令牌 | SSO 会话结束 / Offline Session Idle | 注销会话；吊销离线令牌 |
| 应用会话 | 由应用决定 | 后端通道登出或应用的管理操作 |
| Kerberos TGT | 票据寿命（默认 1 天） | 无法召回；服务可以重新检查账户 |
| SSSD 缓存 / 缓存的凭据 | `entry_cache_timeout` / 离线策略 | 在客户端上执行 `sss_cache -E` |
| 正在运行的 SSH 会话、Pod、Slurm 作业 | 直到结束 | 杀掉会话、删除 Pod、`scancel` 作业 |
| 面向用户的服务持有的 CephX 密钥 | 直到被移除 | `ceph auth rm` 或轮换密钥 |

持有者凭证（令牌、Kerberos 缓存、CephX 密钥）谁持有谁就能用：不要让它们出现在 URL、日志和用户可控的容器中。

## 10. 端到端开通一个用户

图中的 P 区，按顺序，并注明每一步在哪里讲：

| 步骤 | 内容 | 位置 |
|---|---|---|
| P1 | `ipa user-add alice`：从 ID 范围分配 UID/GID、用户私有组、加入 `researchers`、初始密码或 OTP 令牌、SSH 公钥 | [[freeipa-users-groups-and-policy_zh#2. 用户\|VI.E.06 用户]] |
| P2 | HBAC 规则 researchers → login-nodes → sshd；sudo 规则；票据和密码策略 | [[freeipa-users-groups-and-policy_zh#6. 基于主机的访问控制（HBAC）\|VI.E.06 HBAC]]、[[freeipa-users-groups-and-policy_zh#7. sudo 规则\|VI.E.06 sudo]] |
| P3 | 注册主机：keytab、`sssd.conf`、authselect、sshd | [[freeipa-client-enrollment_zh\|VI.E.05 客户端注册]] |
| P4 | Keycloak 领域 `hpc`：到 FreeIPA 的 LDAP 联合，带 OTP 或通行密钥的 browser 流程 | [[sso-and-keycloak_zh#8.1 LDAP 用户联合（通常的方式）\|VI.H.02 LDAP 联合]] |
| P5 | OIDC 客户端：`portal`、`jupyterhub`、`kubernetes`；为 `hpc-api` 配置受众映射器 | [[oauth2-oidc-and-jwt_zh#4. 带 PKCE 的授权码流程，逐步说明\|VI.H.01 授权码流程]]、第 6 节 |
| P6 | 在 CephFS 上创建 `/home/alice`，属主 10001:10001，权限 0700，带配额；CephX 密钥只给节点和 ceph-csi | 第 7 节 |
| P7 | 把 Keycloak 事件、KDC 和 LDAP 日志、SSSD、sshd 和 sudo 日志、Kubernetes 审计和 Slurm 记账集中收集 | [[sso-and-keycloak_zh#4. 一张图看懂 Keycloak\|VI.H.02 Keycloak 事件]]、[[freeipa-operations_zh\|VI.E.10 运维]] |

注销用户则反过来：先在 FreeIPA 中停用，再逐项处理第 9 节的表。

## 11. 参考资料

- Kubernetes：[认证（OIDC 与结构化配置）](https://kubernetes.io/docs/reference/access-authn-authz/authentication/)、[安全上下文](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/)。
- [CephFS 客户端授权](https://docs.ceph.com/en/latest/cephfs/client-auth/)。
- [Slurm 文档](https://slurm.schedmd.com/documentation.html)。
- [SSSD 2.11.0 发行说明](https://sssd.io/release-notes/sssd-2.11.0.html)（`idp` 提供者）；FreeIPA [外部 IdP 设计](https://freeipa.readthedocs.io/en/latest/designs/external-idp/external-idp.html)。
