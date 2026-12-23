---
title: "VI-F-01 在 Pod 中信任 CA"
unlisted: true
permalink: infra/ssh_freeipa_and_kubernetes/kubernetes_trust_freeipa_ca_zh
---

[[kubernetes-trust-freeipa-ca_en|VI-F-01 English]] · [[security/kubernetes-certificates/index|VI-F Kubernetes 证书]] · [[identity-and-pki-overview_zh|VI-A-01 身份与 PKI 总览]]

这是我们集群里最常见的需求：一个 Pod（一个正在运行的应用容器）要连接 Kubernetes 之外的 FreeIPA（HTTPS API、LDAPS），并且必须检查 FreeIPA 的证书。Pod 只需要 FreeIPA 的一样东西：通过你能信任的渠道拿到的**公开 CA 证书**（[[freeipa-certificate-authority_zh#5. 建立对 IdM CA 的初始信任|VI-E-08 建立初始信任]]）。

这一篇讲怎样通过 ConfigMap 把它分发出去，用一个测试 Pod 证明它有效，让真实的应用用上它，打通网络路径，以及以后怎样更换它。需要*自己*的 IdM 证书的 Kubernetes 应用是相反的情况：见 [[kubernetes-workload-certificates_zh|VI-F-02 Kubernetes 工作负载证书]]。

![VI-E-09 FreeIPA CA 到 Kubernetes 的工作流程（A3，英文）。阶段 5–6（分发信任、Pod 作为 TLS 客户端）以及 C1–C4 区（应用设置、客户端检查、信任域、按层排障）是本篇的主题](freeipa_ca_kubernetes_workflow_a3.svg)

示例中，FreeIPA 服务器是 `ipa01/02/03.idm.example.com`（`192.168.1.50–52`），Kubernetes 节点在 `192.168.1.0/24`，演示命名空间是 `pki-demo`，核实过的 CA 文件是 `./freeipa-ca.crt`。

## 1. Pod 得到什么，永远得不到什么

| Pod 得到 | Pod 永远得不到 |
|---|---|
| 公开的 FreeIPA CA 证书（ConfigMap） | CA 私钥、FreeIPA 服务器的密钥 |
| 一个让它的应用指向这个文件的设置 | 机器 keytab；作为一台机器加入 IdM |
| | `curl -k` 或其他任何“关掉检查”的开关 |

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

把文件放进 Pod 不等于信任它：必须告诉应用去用 `/etc/freeipa-ca/ca.crt`（第 4 节）。之后客户端每次连接时检查什么，见 [[tls-handshake-and-verification_zh#3. 客户端在每次连接时检查什么|VI-B-01 TLS 第 3 节]]。

## 2. 把 CA 证书放进 ConfigMap

在管理工作站上运行。先确认用的是正确的 Kubernetes 上下文，并且手里有核实过的 `freeipa-ca.crt`：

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
| `--from-file=ca.crt=./freeipa-ca.crt` | ConfigMap 里的键名 `ca.crt`（它会成为 Pod 里的文件名），然后是 `=`，再是本地文件 |
| `--dry-run=client -o yaml \| kubectl apply -f -` | 在本地生成对象再应用：同一条命令现在用来创建，以后更换 CA 时也用它来更新 |
| `pod-security.kubernetes.io/enforce=restricted` | Pod 安全准入会拒绝不符合 restricted 要求的 Pod；下面的测试 Pod 符合要求 |
| `jsonpath='{.data.ca\.crt}'` | 把存进去的键读回来；键名里的点必须转义 |

- 证书是公开的，所以用 ConfigMap 没问题。要保护的是**谁能改它**（RBAC）：能编辑这个 ConfigMap 的人，就能让 Pod 信任攻击者的 CA。
- ConfigMap 只属于一个命名空间。每个需要信任的命名空间都要重复这一步，或者让 cert-manager 的 **trust-manager** 把一个核实过的证书包（`Bundle` 资源）发布到选定的命名空间。

## 3. 用测试 Pod 证明

`ca-test-pod.yaml`（curl 镜像标签只是示例；实际使用时，选一个经过批准、固定到确切摘要的镜像）：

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

- **为什么要 `runAsUser`：**只设 `runAsNonRoot: true` 时，kubelet 会检查镜像的 `USER`。`curlimages/curl` 给的是一个名字（`curl_user`，UID 100），kubelet 没法证明一个名字不是 root，于是 Pod 启动失败，报出 `CreateContainerConfigError: container has runAsNonRoot and image has non-numeric user`。任何非零的 UID 号码都行，因为 CA 文件谁都能读。
- `ls -lL` 会跟随 ConfigMap 卷用的 `..data` 快捷方式（符号链接）。把它当作普通目录挂载，**不要用 `subPath`**，这样以后的更新才能到达 Pod。

**前后对比。**先用镜像默认的信任：

```bash
kubectl -n pki-demo exec ca-test -- \
  curl -v --connect-timeout 5 --max-time 15 https://ipa01.idm.example.com/ipa/ui/ -o /dev/null
```

私有的 IdM 根不在镜像里，所以这会失败，curl 退出码为 60：服务器只发自己的证书时是 OpenSSL 错误 20（`unable to get local issuer certificate`），连根一起发时是 19（`self-signed certificate in certificate chain`）。如果它竟然成功了，要查清原因（镜像已经信任这个根，或者服务器用的是别的证书）。DNS 失败或超时不是证书失败（第 6 节）。

然后用 FreeIPA CA：

```bash
kubectl -n pki-demo exec ca-test -- \
  curl -v --connect-timeout 5 --max-time 15 --cacert /etc/freeipa-ca/ca.crt \
  https://ipa01.idm.example.com/ipa/ui/ -o /dev/null
```

这次检查通过，HTTP 服务器也有了回应。**两种结果都**看到（没有 CA 时失败、有 CA 时成功），才能证明是这个 CA 文件、而不是别的东西造成了差别。绝不要用 `-k` 去“修好”第一个结果。

## 4. 让应用使用这个 CA

| 应用 | 信任设置 | 替换默认根证书，还是在它们之外追加？ |
|---|---|---|
| curl | `--cacert /etc/freeipa-ca/ca.crt`，环境变量 `CURL_CA_BUNDLE` | 替换 |
| Python Requests | `verify="/etc/freeipa-ca/ca.crt"`，环境变量 `REQUESTS_CA_BUNDLE` | 替换 certifi 的根证书 |
| Python `ssl` | `create_default_context()` + `load_verify_locations(cafile=…)` | **追加**（在 `create_default_context` 中用 `cafile=` 则是替换） |
| 基于 OpenSSL 的程序、Linux 上的 Go | 环境变量 `SSL_CERT_FILE=<证书包>`（Go 还会读 `SSL_CERT_DIR`） | 替换：让它指向合并后的证书包 |
| Node.js | 环境变量 `NODE_EXTRA_CA_CERTS=/etc/freeipa-ca/ca.crt` | **追加** |
| Keycloak（24+） | `KC_TRUSTSTORE_PATHS=/etc/freeipa-ca/ca.crt` | **追加**到 JVM 默认信任库 |
| OpenLDAP 客户端 | `TLS_CACERT /etc/freeipa-ca/ca.crt` + `TLS_REQCERT demand`（环境变量 `LDAPTLS_CACERT`、`LDAPTLS_REQCERT`） | 替换 |
| 用普通 `ldap` 提供者的 SSSD（没加入域） | `ldap_tls_cacert = /etc/freeipa-ca/ca.crt`、`ldap_tls_reqcert = demand` | 替换 |
| 一般的 Java 应用 | 用 `keytool` 做的 PKCS#12 信任库，`-Djavax.net.ssl.trustStore=…` | 替换，除非是从 `cacerts` 的副本做出来的 |

如果一个程序既要访问公共 HTTPS **又**要访问 FreeIPA，就保留它的公共根证书再加上 IdM CA，或者只给 FreeIPA 那条连接指定 CA 文件。绝不要只用 IdM CA 把整个系统证书包覆盖掉。

### 4.1 Java

从 JDK `cacerts` 的一份副本开始，这样公共根证书仍然可用。密码来自环境变量，而不是命令行：

```bash
cp "$JAVA_HOME/lib/security/cacerts" ./truststore.p12
keytool -importcert -noprompt -alias freeipa-ca \
  -file ./freeipa-ca.crt -keystore ./truststore.p12 \
  -storetype PKCS12 -storepass:env TRUSTSTORE_PASS
# JVM 选项：-Djavax.net.ssl.trustStore=/path/truststore.p12 -Djavax.net.ssl.trustStoreType=PKCS12
```

`cacerts` 的默认密码是人人都知道的 `changeit`。如果不改，保护这个信任库的就只剩文件权限，以及对它的 ConfigMap 或 Secret 的修改权限。

### 4.2 Python：在默认值之外追加

```python
import ssl
import urllib.request

context = ssl.create_default_context()
context.load_verify_locations(cafile="/etc/freeipa-ca/ca.crt")
with urllib.request.urlopen("https://ipa01.idm.example.com/ipa/ui/", context=context, timeout=10) as r:
    print(r.status)
```

### 4.3 用 init 容器做一个合并证书包

有些设置会替换默认的根证书。这时可以让一个 **init 容器**（在应用启动前先运行的辅助容器）把两者合成一个证书包。用和应用**相同的基础镜像**，这样系统证书包的路径才对（Debian、Ubuntu 和 Alpine 上是 `/etc/ssl/certs/ca-certificates.crt`；RHEL、UBI 和 Rocky 上是 `/etc/pki/tls/certs/ca-bundle.crt`）：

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

证书包只在 Pod 启动时生成一次，所以 CA 变了之后要重启应用。另一种做法是用一个受管理的镜像，把 CA 加进它平常的信任名单。更新节点的信任名单**不会**改变任何容器镜像或正在运行的应用。

## 5. 与 FreeIPA 通信的应用

TLS 只证明**服务器**是真的，并保护这条连接；用户是谁、能做什么，由别的机制决定。

- **LDAP 客户端：**`ldaps://ipa01.idm.example.com:636`，或者**必须** StartTLS 的 `ldap://…:389`；绝不退回到不加密的登录。用它自己的系统账户登录，密码放在 Secret 里，绝不放在 CA ConfigMap 里。设置以及 `s_client`/`ldapsearch` 测试见 [[freeipa-ldap-and-kerberos_zh#5. 应用绑定账户|VI-E-07 LDAP 第 5 节]]。
- **Keycloak** 从 FreeIPA 的 LDAP 读用户：挂载 ConfigMap 并设置信任库（合并到真实的 Deployment 或 Helm values 里）。LDAP 连接设置本身见 [[sso-and-keycloak_zh|VI-H-02 SSO 与 Keycloak]]。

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

- **用 OIDC 的 JupyterHub** 必须信任**它所连接的那个 OIDC 签发者**的 CA（Keycloak 的 HTTPS 证书），这不一定是 IdM CA。如果这个签发者用私有 CA，就给 Hub 一个合并证书包（第 4 节）。
- **直接连 FreeIPA LDAP 的 JupyterHub**（`ldapauthenticator` 2.x）：要自己打开证书检查，因为底层的 `ldap3` 库默认是 `validate=ssl.CERT_NONE`：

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

  绝不要用 `tls_strategy = "insecure"`。过时的 1.x 选项 `use_ssl` 等同于 `"on_connect"`。

- **SSSD、Slurm、Linux 账户：**账户来自加入域的**机器**；绝不要让短期运行的 Pod 加入域，也不要把机器 keytab 复制进用户 Pod。还要记住，机器的 NSS/SSSD 设置不会带进它的容器里（[[freeipa-client-enrollment_zh#3.7 需要 IdM 的 Pod|VI-E-05 需要 IdM 的 Pod]]）。怎样让 Jupyter、Slurm 和 CephFS 之间的 UID/GID 号码一致，见[[identity-across-kubernetes-hpc-cephfs_zh|VI-I-03 跨 Kubernetes、HPC 和 CephFS 的身份]]。

## 6. 从 Pod 到 FreeIPA 的网络路径

Pod 必须能解析 FreeIPA 的完整名字、连得上服务器，并且 NetworkPolicy 允许它出站。DNS 解析成功不等于证书受信任，信任设置正确也修不好路由。

| 端点 | 端口 | 用途 |
|---|---|---|
| `https://ipa01.idm.example.com` | 443/tcp | 网页界面、JSON-RPC API |
| `ldaps://ipa01.idm.example.com` | 636/tcp | 走 TLS 的 LDAP |
| `ldap://ipa01.idm.example.com` + `-ZZ` | 389/tcp | 必须 StartTLS 的 LDAP |
| `http://ipa-ca.idm.example.com` | 80/tcp | OCSP/CRL，只在客户端检查证书是否已吊销时需要 |
| Kerberos | 88、464 | 不是 TLS；Pod 里很少需要 |

### 6.1 DNS

如果节点的 DNS 服务器还不认识 `idm.example.com`，就自己把这个区域转发过去。用 Kubespray 时设置 `coredns_external_zones`；打开了 NodeLocal DNSCache 时，设置 `nodelocaldns_external_zones`。在集群里面检查：

```bash
kubectl -n pki-demo exec ca-test -- nslookup ipa01.idm.example.com
```

### 6.2 NetworkPolicy

如果出站流量默认被挡，只放行 DNS 和应用需要的那几个 FreeIPA 端口。Kubespray 的 CoreDNS Pod 带有 `k8s-app: kube-dns` 标签；NodeLocal DNSCache 监听 `169.254.25.10` 这样的链路本地地址，需要改用 `ipBlock` 规则。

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

一旦有任何出站策略选中了一个 Pod，策略里没列出的所有目的地都会被挡住，所以要把应用的其他目的地也加上。

### 6.3 FreeIPA 防火墙

Pod 的流量离开集群时，发送方地址通常是节点的 IP（这取决于 CNI），所以 FreeIPA 服务器必须放行**节点**网络，我们的 `idm` 防火墙区域就是这样做的（[[freeipa-server-installation_zh#2.2 只向已知网络开放端口（每台 IdM 服务器）|VI-E-03 防火墙]]）。

## 7. 保持信任域分离

集群已经有自己的 PKI，供 API 服务器和集群自己的各个组件使用。它**不是** FreeIPA CA，Kubernetes 也不建议把 `kube-root-ca.crt` 证书包用于任何其他应用连接。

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
| FreeIPA CA 信任 | 检查 FreeIPA 以及其他用 IdM 证书的 TLS 服务器 | `/etc/ipa/ca.crt`；Pod 里的 `freeipa-ca` ConfigMap |
| Kubernetes 集群 CA 信任 | 检查 Kubernetes API（以及集群自己的部分组件） | kubeconfig 里的 CA 数据；Pod 里的 `kube-root-ca.crt`，只用于 API |
| 服务账户签名密钥 | 签发和检查服务账户 JWT | 控制平面；和 TLS CA 密钥是分开的 |
| 服务账户令牌 | 向 Kubernetes API 证明一个应用的身份 | 打开自动挂载时的投射卷（`/var/run/secrets/kubernetes.io/serviceaccount/`） |
| OIDC 签名密钥（JWKS） | 检查 OIDC/JWT 签名 | 登录提供方的 JWKS 地址；和 TLS 信任是分开的（[[oauth2-oidc-and-jwt_zh\|VI-H-01 JWT]]） |
| Kerberos keytab | 证明一个 Kerberos 主体的身份 | 受保护的机器文件或服务文件 |
| CephX 密钥 | 证明 Ceph 客户端是谁、能做什么 | 受保护的 keyring 或 CSI Secret |

- Kubespray 创建的 Kubernetes PKI 保持原样；绝不要为了让 LDAP 或 HTTPS 能用，就把它的 CA 换成 FreeIPA CA。etcd 可能还有另一个 CA。
- 浏览器看到的 ingress 可以用组织的公共证书链或公司证书链，而内部的 FreeIPA 连接用 IdM CA。

## 8. 轮换 CA 证书包

当 IdM CA 证书变了（[[freeipa-certificate-authority_zh#11. CA 证书自身的生命周期|VI-E-08 CA 生命周期]]），要在任何服务器出示新 CA 签发的证书**之前**，把核实过的新证书包分发到每个命名空间。如果是计划内的更换，在新旧重叠期间把新旧**两个** CA 证书都放进 `ca.crt`；等每台服务器都出示新 CA 签发的证书之后，再删掉旧的。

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

- ConfigMap 卷的更新会在一小段时间后到达正在运行的 Pod，但 **`subPath` 挂载永远收不到更新**。
- 把信任名单放在内存里的应用、Java 信任库和 init 容器做的证书包需要重启；内置了 CA 的镜像需要重新构建。
- 事后既要检查文件内容，也要检查真实的 TLS 连接。

## 9. 故障排查

排查故障时从最底下一层往上查，依次是 DNS、网络、信任、名字、时间和登录，方法见 [[tls-handshake-and-verification_zh#6. 按层次分析故障|VI-B-01 TLS 第 6 节]]。Kubernetes 还会带来下面这些情况：

| 症状 | 可能的层次 | 首先要做的 |
|---|---|---|
| Pod 里出现 `Could not resolve host` | DNS | 在 Pod 里 `nslookup`；CoreDNS 对 `idm.example.com` 的转发（第 6 节） |
| 连接被拒绝或超时 | 网络 | NetworkPolicy 出站规则、FreeIPA 防火墙是否放行节点网络、路由 |
| curl 退出码 60，OpenSSL 错误 20 或 19 | 信任 | 确认 CA 文件已经挂载，**并且**应用真的在用它（第 4 节） |
| Go `x509: certificate signed by unknown authority`；Java `PKIX path building failed` | 应用的信任名单 | 设置那种语言的信任（第 4 节） |
| OpenSSL 错误 62 hostname mismatch | 证书里的名字 | 用完整名字；看一下签发的 SAN |
| TLS 正常，但 HTTP 401/403 或 LDAP 登录失败 | 登录 / 权限 | 检查应用的密码和权限，而不是 TLS |
| 机器上 TLS 检查能过，Pod 里却不行 | 容器里的信任 | 节点的信任名单不是镜像的；检查挂载的 CA 和设置 |
| 更新了 ConfigMap，还是老样子 | 挂载 / 缓存的副本 | 检查是否用了 `subPath` 挂载；等更新到达，然后重启应用 |
| Pod `CreateContainerConfigError: … image has non-numeric user` | Pod 安全上下文 | 设置一个数字的 `runAsUser`（第 3 节） |
| Kubernetes API 正常，FreeIPA 不行 | 各自的信任世界 | 给它 FreeIPA CA，而不是 `kube-root-ca.crt`（第 7 节） |

### 9.1 新命名空间或新应用的检查清单

- [ ] 建立并核实 `freeipa-ca.crt` 的初始信任（见 [[freeipa-certificate-authority_zh#5. 建立对 IdM CA 的初始信任|VI-E-08 CA 第 5 节]]）。
- [ ] 创建 ConfigMap；比对它的指纹；限制谁能改它。
- [ ] 从测试 Pod 检查 DNS 和 NetworkPolicy。
- [ ] 在有 CA 和没有 CA 的情况下各测一次；证书检查始终开着。
- [ ] 设置真实应用的信任；然后单独测试它的登录。
- [ ] 记下哪些命名空间和镜像带着这个 CA，留给下次更换 CA 时用。

做完后只删除演示资源：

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
