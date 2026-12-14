---
title: "VI.F.01 Kubernetes：在 Pod 中信任 FreeIPA CA"
unlisted: true
permalink: infra/ssh_freeipa_and_kubernetes/kubernetes_trust_freeipa_ca_zh
---

[[kubernetes-trust-freeipa-ca_en|VI.F.01 English]] · [[security/access/kubernetes-certificates/index|VI.F.00 Kubernetes 证书]] · [[identity-and-pki-overview_zh|VI.A.01 身份与 PKI 总览]]

这是我们集群中最常见的需求：Pod 连接 Kubernetes 之外的 FreeIPA（HTTPS API、LDAPS），并且必须验证它的证书。Pod 只需要 FreeIPA 的一样东西：通过已认证渠道获得的**公开 CA 证书**（见[[freeipa-certificate-authority_zh#5. 建立对 IdM CA 的初始信任|VI.E.08 建立初始信任]]）。本篇通过 ConfigMap 分发它，用测试 Pod 证明它有效，让真实的应用使用它，打通网络路径，并在之后轮换它。需要*自己*的 IdM 证书的 Kubernetes 工作负载是相反的情况：见 [[kubernetes-workload-certificates_zh|VI.F.02 Kubernetes 工作负载证书]]。

![VI.E.09 FreeIPA CA 到 Kubernetes 的工作流程（A3，英文）。阶段 5–6（分发信任、Pod 作为 TLS 客户端）以及 C1–C4 区（应用设置、客户端检查、信任域、按层排障）是本篇的主题](freeipa_ca_kubernetes_workflow_a3.svg)

示例：FreeIPA 服务器 `ipa01/02/03.idm.example.com`（`192.168.1.50–52`），Kubernetes 节点位于 `192.168.1.0/24`，演示命名空间 `pki-demo`，已验证的 CA 文件 `./freeipa-ca.crt`。

## 1. Pod 得到什么，永远得不到什么

| Pod 得到 | Pod 永远得不到 |
|---|---|
| 公开的 FreeIPA CA 证书（ConfigMap） | CA 私钥、FreeIPA 服务器的密钥 |
| 一个让其应用指向该文件的设置 | 主机 keytab；IdM 主机注册 |
| | `curl -k` 或其他任何“关闭验证”的开关 |

```mermaid
flowchart LR
    subgraph VM[FreeIPA 服务器]
      CA[Dogtag CA 签名密钥，受保护]
      IPA[FreeIPA HTTPS / LDAPS]
      CAC[公开的 CA 证书]
      CA -->|签发叶证书| IPA
    end
    CAC -->|经认证的管理员副本| CM
    subgraph K8S[Kubernetes]
      CM[ConfigMap freeipa-ca] -->|只读卷| POD[Pod：应用的信任设置]
    end
    POD -->|TLS 连接| IPA
    IPA -->|叶证书 + 持有密钥的证明| POD
```

挂载文件不等于信任它：必须告诉应用使用 `/etc/freeipa-ca/ca.crt`（见第 4 节）。之后客户端在每次连接时检查什么，见 [[tls-handshake-and-verification_zh#3. 客户端在每次连接时检查什么|VI.B.01 TLS 第 3 节]]。

## 2. 把 CA 证书放进 ConfigMap

在管理工作站上，使用正确的 Kubernetes 上下文和已验证的 `freeipa-ca.crt`：

```bash
kubectl config current-context
kubectl create namespace pki-demo --dry-run=client -o yaml | kubectl apply -f -
kubectl label namespace pki-demo pod-security.kubernetes.io/enforce=restricted --overwrite
kubectl -n pki-demo create configmap freeipa-ca \
  --from-file=ca.crt=./freeipa-ca.crt \
  --dry-run=client -o yaml | kubectl apply -f -
# 存储的副本必须与建立初始信任时核对过的指纹一致
kubectl -n pki-demo get configmap freeipa-ca -o jsonpath='{.data.ca\.crt}' | \
  openssl x509 -noout -fingerprint -sha256
```

| 参数 | 用途 |
|---|---|
| `--from-file=ca.crt=./freeipa-ca.crt` | ConfigMap 中的键名 `ca.crt`（它会成为 Pod 中的文件名），然后是 `=`，再是本地文件 |
| `--dry-run=client -o yaml \| kubectl apply -f -` | 先在本地渲染对象再应用：同一条命令现在用于创建，轮换时用于更新 |
| `pod-security.kubernetes.io/enforce=restricted` | Pod 安全准入拒绝不符合 restricted 配置的 Pod；下面的测试 Pod 符合要求 |
| `jsonpath='{.data.ca\.crt}'` | 读回存储的键；键名中的点必须转义 |

- 证书是公开的，所以用 ConfigMap 没问题。需要保护的是**写权限**（RBAC）：能编辑这个 ConfigMap 的人，就能让 Pod 信任攻击者的 CA。
- ConfigMap 属于某个命名空间。每个需要信任的命名空间都要重复这一步，或者让 cert-manager 的 **trust-manager** 把一个经过验证的证书包（`Bundle` 资源）发布到选定的命名空间。

## 3. 用测试 Pod 证明

`ca-test-pod.yaml`（curl 镜像标签只是示例；生产中使用经过批准、按摘要固定的镜像）：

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
        runAsUser: 100        # 必须是数字 UID：镜像的 USER 是名字 "curl_user"
        runAsGroup: 101
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
        seccompProfile:
          type: RuntimeDefault
      resources:
        requests: { cpu: 10m, memory: 16Mi }
        limits: { memory: 64Mi }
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

- **为什么要 `runAsUser`：** 只有 `runAsNonRoot: true` 时，kubelet 会检查镜像的 `USER`。`curlimages/curl` 用名字声明它（`curl_user`，UID 100），kubelet 无法证明一个名字不是 root，于是 Pod 以 `CreateContainerConfigError: container has runAsNonRoot and image has non-numeric user` 失败。任何非零的数字 UID 都可以，因为 CA 文件对所有人可读。
- `ls -lL` 会跟随 ConfigMap 卷使用的 `..data` 符号链接。使用普通的目录挂载，**不要用 `subPath`**，这样之后的更新才能到达 Pod。

**前后对比。** 先用镜像默认的信任：

```bash
kubectl -n pki-demo exec ca-test -- \
  curl -v --connect-timeout 5 --max-time 15 https://ipa01.idm.example.com/ipa/ui/ -o /dev/null
```

私有的 IdM 根不在镜像中，所以这会以 curl 退出码 60 失败：服务器只发送叶证书时是 OpenSSL 错误 20（`unable to get local issuer certificate`），同时发送根证书时是 19（`self-signed certificate in certificate chain`）。如果它已经成功了，要查明原因（镜像已经信任该根，或端点使用了别的证书）。DNS 失败或超时不是证书失败（见第 6 节）。

然后使用 FreeIPA CA：

```bash
kubectl -n pki-demo exec ca-test -- \
  curl -v --connect-timeout 5 --max-time 15 --cacert /etc/freeipa-ca/ca.crt \
  https://ipa01.idm.example.com/ipa/ui/ -o /dev/null
```

验证成功，HTTP 服务器作出响应。**同时**看到没有 CA 时的失败和有 CA 时的成功，才能证明是这个 CA 文件、而不是别的东西造成了差别。绝不要用 `-k` 来“修复”第一个结果。

## 4. 让应用使用这个 CA

| 应用 | 信任设置 | 替换还是追加到默认根证书？ |
|---|---|---|
| curl | `--cacert /etc/freeipa-ca/ca.crt`，环境变量 `CURL_CA_BUNDLE` | 替换 |
| Python Requests | `verify="/etc/freeipa-ca/ca.crt"`，环境变量 `REQUESTS_CA_BUNDLE` | 替换 certifi 的根证书 |
| Python `ssl` | `create_default_context()` + `load_verify_locations(cafile=…)` | **追加**（在 `create_default_context` 中用 `cafile=` 则是替换） |
| 基于 OpenSSL 的程序、Linux 上的 Go | 环境变量 `SSL_CERT_FILE=<证书包>`（Go 还读取 `SSL_CERT_DIR`） | 替换：让它指向合并后的证书包 |
| Node.js | 环境变量 `NODE_EXTRA_CA_CERTS=/etc/freeipa-ca/ca.crt` | **追加** |
| Keycloak（24+） | `KC_TRUSTSTORE_PATHS=/etc/freeipa-ca/ca.crt` | **追加**到 JVM 默认信任库 |
| OpenLDAP 客户端 | `TLS_CACERT /etc/freeipa-ca/ca.crt` + `TLS_REQCERT demand`（环境变量 `LDAPTLS_CACERT`、`LDAPTLS_REQCERT`） | 替换 |
| 使用普通 `ldap` 提供者的 SSSD（未注册） | `ldap_tls_cacert = /etc/freeipa-ca/ca.crt`、`ldap_tls_reqcert = demand` | 替换 |
| 一般的 Java 应用 | 用 `keytool` 构建的 PKCS#12 信任库，`-Djavax.net.ssl.trustStore=…` | 替换，除非从 `cacerts` 的副本构建 |

如果一个进程既需要访问公共 HTTPS **又**需要访问 FreeIPA，就保留它的公共根证书并追加 IdM CA，或者只为 FreeIPA 连接指定 CA 文件。绝不要用单个 IdM CA 覆盖整个系统证书包。

**Java：** 从 JDK `cacerts` 的副本开始，这样公共根证书依然可用。密码来自环境变量，而不是命令行：

```bash
cp "$JAVA_HOME/lib/security/cacerts" ./truststore.p12
keytool -importcert -noprompt -alias freeipa-ca \
  -file ./freeipa-ca.crt -keystore ./truststore.p12 \
  -storetype PKCS12 -storepass:env TRUSTSTORE_PASS
# JVM 选项：-Djavax.net.ssl.trustStore=/path/truststore.p12 -Djavax.net.ssl.trustStoreType=PKCS12
```

`cacerts` 的默认密码是众所周知的 `changeit`；如果保留它，信任库就只受文件权限以及谁能写它的 ConfigMap 或 Secret 的保护。

**Python，追加方式：**

```python
import ssl
import urllib.request

context = ssl.create_default_context()
context.load_verify_locations(cafile="/etc/freeipa-ca/ca.crt")
with urllib.request.urlopen("https://ipa01.idm.example.com/ipa/ui/", context=context, timeout=10) as r:
    print(r.status)
```

**用 init 容器构建合并证书包**，适用于会替换默认值的设置。使用与应用**相同的基础镜像**，这样系统证书包的路径才对（Debian、Ubuntu 和 Alpine 上是 `/etc/ssl/certs/ca-certificates.crt`；RHEL、UBI 和 Rocky 上是 `/etc/pki/tls/certs/ca-bundle.crt`）：

```yaml
initContainers:
  - name: build-trust-bundle
    image: registry.example.com/my-app:1.0      # 与应用相同的基础镜像
    command: ["/bin/sh", "-c"]
    args:
      - cat /etc/ssl/certs/ca-certificates.crt /etc/freeipa-ca/ca.crt > /trust/ca-bundle.crt
    volumeMounts:
      - { name: freeipa-ca, mountPath: /etc/freeipa-ca, readOnly: true }
      - { name: trust, mountPath: /trust }
containers:
  - name: app
    image: registry.example.com/my-app:1.0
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

证书包只在 Pod 启动时构建一次：CA 变更后要重启工作负载。另一种做法是构建托管镜像，把 CA 加入它的常规信任库。更新节点的信任库**不会**改变任何容器镜像或正在运行的应用。

## 5. 与 FreeIPA 通信的应用

TLS 只认证**服务器**并保护通道；用户是谁、能做什么是另外决定的。

- **LDAP 客户端：** `ldaps://ipa01.idm.example.com:636`，或使用**强制** StartTLS 的 `ldap://…:389`；绝不允许回退到明文绑定。用专门的系统账户绑定，其密码放在 Secret 中，绝不放在 CA ConfigMap 中。设置以及 `s_client`/`ldapsearch` 测试见 [[freeipa-ldap-and-kerberos_zh#5. 应用绑定账户|VI.E.07 LDAP 第 5 节]]。
- **Keycloak** 通过 LDAP 联合连接 FreeIPA：挂载 ConfigMap 并设置信任库（合并到真实的 Deployment 或 Helm values 中）。联合设置本身见 [[sso-and-keycloak_zh|VI.H.02 SSO 与 Keycloak]]。

```yaml
containers:
  - name: keycloak
    env:
      - name: KC_TRUSTSTORE_PATHS
        value: /etc/freeipa-ca/ca.crt
    volumeMounts:
      - { name: freeipa-ca, mountPath: /etc/freeipa-ca, readOnly: true }
volumes:
  - name: freeipa-ca
    configMap: { name: freeipa-ca }
```

  Keycloak 在 LDAP 的 TLS 连接上总是严格检查主机名；`tls-hostname-verifier` 选项只作用于出站的 HTTPS 和 SMTP，绝不能设为 `ANY`。

- **使用 OIDC 的 JupyterHub** 必须信任它所访问的 **OIDC 签发者**的 CA（Keycloak 的 HTTPS 证书），这不一定是 IdM CA。如果该签发者使用私有 CA，就给 Hub 一个合并证书包（见第 4 节）。
- **直接对接 FreeIPA LDAP 的 JupyterHub**（`ldapauthenticator` 2.x）：要显式开启证书验证，因为底层的 `ldap3` 库默认 `validate=ssl.CERT_NONE`：

```python
# jupyterhub_config.py 片段（ldapauthenticator >= 2.0）
import ssl
c.JupyterHub.authenticator_class = "ldapauthenticator.LDAPAuthenticator"
c.LDAPAuthenticator.server_address = "ipa01.idm.example.com"
c.LDAPAuthenticator.tls_strategy = "on_connect"   # LDAPS 636；"before_bind" = 389 上的 StartTLS
c.LDAPAuthenticator.tls_kwargs = {
    "ca_certs_file": "/etc/freeipa-ca/ca.crt",
    "validate": ssl.CERT_REQUIRED,
}
c.LDAPAuthenticator.bind_dn_template = [
    "uid={username},cn=users,cn=accounts,dc=idm,dc=example,dc=com",
]
```

  绝不要使用 `tls_strategy = "insecure"`。已弃用的 1.x 选项 `use_ssl` 对应 `"on_connect"`。

- **SSSD、Slurm、Linux 身份：** 身份来自已注册的**主机**；绝不要注册短生命周期的 Pod，也不要把主机 keytab 复制进用户 Pod，并且要记住，主机的 NSS/SSSD 配置不会成为其容器的配置（见[[freeipa-client-enrollment_zh#3.7 需要 IdM 的 Pod|VI.E.05 需要 IdM 的 Pod]]）。Jupyter、Slurm 和 CephFS 之间的 UID/GID 对齐见[[identity-across-kubernetes-hpc-cephfs_zh|VI.I.03 跨 Kubernetes、HPC 和 CephFS 的身份]]。

## 6. 从 Pod 到 FreeIPA 的网络路径

Pod 必须能解析 FreeIPA 的 FQDN、到达服务器，并被 NetworkPolicy 允许出站。DNS 解析不会带来证书信任，正确的信任也修复不了路由。

| 端点 | 端口 | 用途 |
|---|---|---|
| `https://ipa01.idm.example.com` | 443/tcp | Web UI、JSON-RPC API |
| `ldaps://ipa01.idm.example.com` | 636/tcp | 基于 TLS 的 LDAP |
| `ldap://ipa01.idm.example.com` + `-ZZ` | 389/tcp | 强制 StartTLS 的 LDAP |
| `http://ipa-ca.idm.example.com` | 80/tcp | OCSP/CRL，仅当客户端检查吊销时 |
| Kerberos | 88、464 | 不是 TLS；Pod 中很少需要 |

**DNS。** 如果节点的上游解析器还不能解析 `idm.example.com`，就显式转发该区域。使用 Kubespray 时：`coredns_external_zones`，启用 NodeLocal DNSCache 时用 `nodelocaldns_external_zones`。在集群内检查：

```bash
kubectl -n pki-demo exec ca-test -- nslookup ipa01.idm.example.com
```

**NetworkPolicy。** 出站默认拒绝时，只放行 DNS 和工作负载需要的 FreeIPA 端口。Kubespray 的 CoreDNS Pod 带有 `k8s-app: kube-dns` 标签；NodeLocal DNSCache 监听 `169.254.25.10` 之类的链路本地地址，需要改用 `ipBlock` 规则。

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-freeipa-egress
  namespace: pki-demo
spec:
  podSelector: {}                 # 命名空间中的所有 Pod
  policyTypes: ["Egress"]
  egress:
    - to:
        - ipBlock: { cidr: 192.168.1.50/32 }    # ipa01
        - ipBlock: { cidr: 192.168.1.51/32 }    # ipa02
        - ipBlock: { cidr: 192.168.1.52/32 }    # ipa03
      ports:
        - { protocol: TCP, port: 443 }   # HTTPS / JSON-RPC
        - { protocol: TCP, port: 636 }   # LDAPS
        - { protocol: TCP, port: 389 }   # LDAP + StartTLS
        - { protocol: TCP, port: 80 }    # 经由 ipa-ca 的 OCSP/CRL，仅当客户端检查吊销时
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

一旦有任何出站策略选中了某个 Pod，策略中没有列出的所有出站流量都会被拒绝：还要加上工作负载的其他目的地。

**FreeIPA 防火墙。** Pod 流量离开集群时通常被源地址转换为节点 IP（取决于 CNI），所以 FreeIPA 服务器必须放行**节点**网络，我们的 `idm` 防火墙区域正是这样做的（见[[freeipa-server-installation_zh#2.2 只向已知网络开放端口（每台 IdM 服务器）|VI.E.03 防火墙]]）。

## 7. 保持信任域分离

集群已经有自己的 PKI，用于 API 服务器和基础设施。它**不是** FreeIPA CA，Kubernetes 也不建议把 `kube-root-ca.crt` 证书包用于任意的工作负载端点。

```mermaid
flowchart TD
    subgraph IPA[身份 PKI]
        IC[FreeIPA CA] --> IS[FreeIPA HTTPS / LDAP 叶证书]
        IC --> WS[可选的应用证书]
    end
    subgraph KP[Kubernetes 基础设施 PKI]
        KC[Kubernetes 集群 CA] --> API[API 服务器证书]
        KC --> CC[Kubernetes 客户端证书]
    end
    subgraph O[其他身份系统]
        OIDC[OIDC 签发者签名密钥] --> JWT[签名的身份令牌]
        KRB[Kerberos KDC 密钥] --> KT[Kerberos 票据]
        CEPH[CephX 凭据] --> STORAGE[Ceph 授权]
    end
    POD[应用 Pod] -->|用于 HTTPS / LDAPS 的 FreeIPA CA 信任| IS
    POD -->|kube-root-ca.crt + 服务账户令牌| API
```

| 对象或系统 | 用途 | 典型位置 |
|---|---|---|
| FreeIPA CA 信任 | 验证 FreeIPA 以及其他由 IdM 签发的 TLS 端点 | `/etc/ipa/ca.crt`；Pod 中的 `freeipa-ca` ConfigMap |
| Kubernetes 集群 CA 信任 | 验证 Kubernetes API（以及部分基础设施端点） | kubeconfig 中的 CA 数据；Pod 中的 `kube-root-ca.crt`，仅用于 API |
| 服务账户签名密钥 | 签发和验证服务账户 JWT | 控制平面；与 TLS CA 密钥不同 |
| 服务账户令牌 | 让工作负载向 Kubernetes API 认证 | 开启自动挂载时的投射卷（`/var/run/secrets/kubernetes.io/serviceaccount/`） |
| OIDC 签名密钥（JWKS） | 验证 OIDC/JWT 签名 | 身份提供者的 JWKS 端点；与 TLS 信任无关（见 [[oauth2-oidc-and-jwt_zh\|VI.H.01 JWT]]） |
| Kerberos keytab | 认证一个 Kerberos 主体 | 受保护的主机或服务文件 |
| CephX 密钥 | 认证并授权 Ceph 客户端 | 受保护的 keyring 或 CSI Secret |

- 保持 Kubespray 创建的 Kubernetes PKI 不变；绝不要为了让 LDAP 或 HTTPS 工作而把它的 CA 换成 FreeIPA CA。etcd 可能还有另一个 CA。
- 面向浏览器的 ingress 可以使用组织的公共或企业证书链，而内部的 FreeIPA 连接使用 IdM CA。

## 8. 轮换 CA 证书包

当 IdM CA 证书变更时（见[[freeipa-certificate-authority_zh#11. CA 证书自身的生命周期|VI.E.08 CA 生命周期]]），要在任何服务器出示新 CA 签发的叶证书**之前**，把经过验证的新证书包分发到每个命名空间。计划内的轮换，在过渡期内把新旧**两个** CA 证书都放进 `ca.crt`，等每台服务器都出示新 CA 签发的叶证书后再删除旧的。

```bash
kubectl -n pki-demo create configmap freeipa-ca \
  --from-file=ca.crt=./freeipa-ca.crt \
  --dry-run=client -o yaml | kubectl apply -f -

# 运行中 Pod 里投射的文件必须显示新的指纹
kubectl -n pki-demo exec ca-test -- cat /etc/freeipa-ca/ca.crt | openssl x509 -noout -fingerprint -sha256

# 重启缓存了信任或在启动时构建了合并证书包的使用者
kubectl -n pki-demo rollout restart deployment/my-app
kubectl -n pki-demo rollout status deployment/my-app
```

- ConfigMap 卷的更新会在短暂延迟后到达运行中的 Pod，但 **`subPath` 挂载永远不会更新**。
- 缓存了信任库的应用、Java 信任库和 init 容器构建的证书包需要重启；内嵌 CA 的镜像需要重新构建。
- 之后同时验证文件内容和真实的 TLS 连接。

## 9. 故障排查

从最底层往上读故障（DNS → 网络 → 信任 → 名称 → 时间 → 认证），方法见 [[tls-handshake-and-verification_zh#6. 按层次分析故障|VI.B.01 TLS 第 6 节]]。Kubernetes 额外带来这些情况：

| 症状 | 可能的层次 | 首先要做的 |
|---|---|---|
| Pod 内 `Could not resolve host` | DNS | 在 Pod 中 `nslookup`；CoreDNS 对 `idm.example.com` 的转发（见第 6 节） |
| 连接被拒绝或超时 | 网络 | NetworkPolicy 出站规则、FreeIPA 防火墙是否放行节点网络、路由 |
| curl 退出码 60，OpenSSL 错误 20 或 19 | 信任 | CA 文件是否已挂载**并且**被应用使用？（见第 4 节） |
| Go `x509: certificate signed by unknown authority`；Java `PKIX path building failed` | 应用信任库 | 配置该运行时的信任（见第 4 节） |
| OpenSSL 错误 62 hostname mismatch | 证书身份 | 使用 FQDN；检查签发证书中的 SAN |
| TLS 成功但 HTTP 401/403 或 LDAP 绑定失败 | 认证 / 授权 | 检查应用的凭据和权限，而不是 TLS |
| 主机能验证 TLS，Pod 却不能 | 容器特有的信任 | 节点的信任库不是镜像的信任库；检查挂载的 CA 和设置 |
| 更新了 ConfigMap，旧行为依旧 | 投射 / 缓存 | 是否用了 `subPath` 挂载？等待更新，然后重启工作负载 |
| Pod `CreateContainerConfigError: … image has non-numeric user` | Pod 安全上下文 | 设置数字的 `runAsUser`（见第 3 节） |
| Kubernetes API 正常，FreeIPA 不行 | 信任域不同 | 提供 FreeIPA CA，而不是 `kube-root-ca.crt`（见第 7 节） |

**为新命名空间或新应用的工作顺序：**

- [ ] 建立并验证 `freeipa-ca.crt` 的初始信任（见 [[freeipa-certificate-authority_zh#5. 建立对 IdM CA 的初始信任|VI.E.08 CA 第 5 节]]）。
- [ ] 创建 ConfigMap；比对其指纹；限制写权限。
- [ ] 从测试 Pod 检查 DNS 和 NetworkPolicy。
- [ ] 分别在有无 CA 的情况下测试；始终保持验证开启。
- [ ] 配置真实应用的信任设置；然后单独测试它的认证。
- [ ] 记录哪些命名空间和镜像带有该 CA，供下次轮换使用。

完成后只删除演示资源：

```bash
kubectl -n pki-demo delete pod ca-test --ignore-not-found
# 如果其他工作负载在使用 ConfigMap，就保留它。如果该命名空间只是演示用：
# kubectl delete namespace pki-demo
```

## 10. 参考资料

- Kubernetes：[ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/)、[配置 Pod 使用 ConfigMap](https://kubernetes.io/docs/tasks/configure-pod-container/configure-pod-configmap/)、[管理集群中的 TLS 证书](https://kubernetes.io/docs/tasks/tls/managing-tls-in-a-cluster/)、[管理服务账户](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/)。
- cert-manager [trust-manager](https://cert-manager.io/docs/trust/trust-manager/)，用于向多个命名空间分发证书包。
- Keycloak：[配置受信任的证书](https://www.keycloak.org/server/keycloak-truststore)。Python Requests：[SSL 证书验证](https://requests.readthedocs.io/en/latest/user/advanced/)。JupyterHub [ldapauthenticator](https://github.com/jupyterhub/ldapauthenticator)。
- OpenSSL [s_client](https://docs.openssl.org/master/man1/openssl-s_client/) 与 [verify](https://docs.openssl.org/master/man1/openssl-verify/)；IETF [RFC 9525](https://www.rfc-editor.org/rfc/rfc9525)（TLS 中的服务身份）。
