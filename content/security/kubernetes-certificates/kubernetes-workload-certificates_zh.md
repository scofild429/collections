---
title: "VI-F-02 Pod 证书"
unlisted: true
permalink: infra/ssh_freeipa_and_kubernetes/kubernetes_workload_certificates_zh
---

[[kubernetes-workload-certificates_en|VI-F-02 English]] · [[security/kubernetes-certificates/index|VI-F Kubernetes 证书]] · [[identity-and-pki-overview_zh|VI-A-01 身份与 PKI 总览]]

[[kubernetes-trust-freeipa-ca_zh|VI-F-01 在 Pod 中信任 FreeIPA CA]] 讲的是一个 Pod *去连接* FreeIPA，充当 TLS **客户端**。这一篇的角色正好相反：一个*在* Kubernetes 里运行的服务是 TLS **服务器**，也就是浏览器地址栏里显示那把小锁的一方，它需要 IdM CA 给它签发自己的证书。这一步是可选的；Pod 连接 FreeIPA 并不需要它。

![VI-E-09 FreeIPA CA 到 Kubernetes 的工作流程（A3，英文）。阶段 8（工作负载获得自己的证书）以及 B 区右侧的生命周期循环是本篇的主题](freeipa_ca_kubernetes_workflow_a3.svg)

示例中的应用是 `app.idm.example.com`。它由位于 `192.168.1.80` 的 Ingress 控制器（集群面向网页流量的前门）对外提供，后端是命名空间 `pki-demo` 里的 Service `my-app`（端口 80）。检查过的 CA 文件是 `./freeipa-ca.crt`。

## 1. 全貌

```mermaid
flowchart LR
    W[受保护的申请方：密钥 + CSR] -->|CSR：公钥和 DNS 名称| F[FreeIPA CA]
    F -->|签发的叶证书| W
    W -->|叶证书 + 工作负载私钥| S[Kubernetes TLS Secret app-tls]
    S --> T[Ingress / Gateway 或启用 TLS 的 Pod]
    C[信任 FreeIPA CA 的客户端] -->|HTTPS 访问 app.idm.example.com| T
```

| 步骤 | 在哪里 | 做什么 | 要保护的 |
|---|---|---|---|
| 1. 密钥 + CSR | 严格把守的管理机器（或要用它的地方） | `openssl req` | 私钥不离开这台机器；只有 CSR 被送出去 |
| 2. 允许这个名字 | IdM | `ipa host-add`、`ipa service-add` | 要先有 DNS 记录 |
| 3. 签发 | IdM | `ipa cert-request` | SAN 必须和主体匹配 |
| 4. 检查 | 管理机器 | `openssl verify`、比对密钥指纹 | |
| 5. 保存 | Kubernetes | `kubectl create secret tls` | 谁能读 Secret（RBAC）、磁盘上的加密 |
| 6. 提供服务 | Kubernetes | Ingress `tls.secretName` 或 Gateway `certificateRefs` | |

证书上写的是保持不变的**服务名**（`app.idm.example.com`），它指向 ingress 地址，绝不是经常变化的 Pod IP。手工做第 1–5 步，用来学习或处理少数几张证书没问题；凡是要反复做的，都要自动化（第 6 节）。

## 2. 密钥与 CSR

在一台严格把守的管理机器上操作；在导入 Kubernetes 之前，密钥一直留在那里。更好的做法是在要用它的地方生成，或者交给控制器来做（第 6 节）。

```bash
umask 077
openssl req -new -newkey rsa:3072 -noenc \
  -keyout app.key -out app.csr \
  -subj '/CN=app.idm.example.com' \
  -addext 'subjectAltName=DNS:app.idm.example.com'
openssl req -in app.csr -noout -verify -text
```

| 参数 | 用途 |
|---|---|
| `umask 077` | 新建的文件（密钥）只有属主能读 |
| `req -new -newkey rsa:3072` | 新建 CSR，并在同一步生成一把新的 3072 位 RSA 密钥 |
| `-noenc` | 不用密码锁住密钥（服务器要能自动启动，就得这样）；旧写法 `-nodes` 仍然可用 |
| `-keyout` / `-out` | 私钥文件 / CSR 文件 |
| `-subj '/CN=…'` | 主题（subject）。IdM 保留 CN，并加上它的主题基准：签发后的主题是 `CN=app.idm.example.com,O=IDM.EXAMPLE.COM` |
| `-addext 'subjectAltName=DNS:…'` | 你申请的 SAN；客户端会拿主机名和 SAN 比对 |
| `req -verify -text` | 检查 CSR 自己的签名（证明你持有密钥），并打印出来 |

密钥没有用密码锁住，所以文件权限和存放位置就是它唯一的保护。绝不要把它提交到 Git，也绝不要发给 CA。CSR 是什么，见 [[pki-and-x509-certificates_zh|VI-A-04 PKI 与 X.509]]。

## 3. 授权名称并签发

ingress 的名字必须先在 DNS 里存在（一条指向 `192.168.1.80` 的 A 记录，按[[freeipa-dns-records_zh#3. 主机记录：A 与 PTR|VI-E-02 DNS 记录]]发布）。然后持有 IdM 票据，把主机名和服务登记一次，再申请证书。这就是 [[freeipa-certificate-authority_zh#6.2 通过 CSR 签发|VI-E-08 CA 第 6.2 节]]的 CSR 方式，用在 ingress 名称上：

```bash
kinit alice-adm
ipa host-add app.idm.example.com --desc="Kubernetes ingress name (not an enrolled host)"
ipa service-add HTTP/app.idm.example.com
ipa cert-request app.csr \
  --principal=HTTP/app.idm.example.com \
  --profile-id=caIPAserviceCert \
  --certificate-out=app.crt
```

| 参数 | 用途 |
|---|---|
| `host-add FQDN` | 建立主机身份。用外部 DNS 时，IdM 会检查有没有 A/AAAA 记录；只有你有意稍后才发布 DNS 时，才用 `--force` |
| `service-add HTTP/FQDN` | 证书要签发给的那个服务主体 |
| `cert-request CSR_FILE` | 提交 CSR 文件 |
| `--principal` | CSR 里的每个 DNS SAN 都必须属于这个主体的主机（或它管理的主机） |
| `--profile-id=caIPAserviceCert` | 默认的 TLS 服务器配置文件，这里明确写出来；CA ACL `hosts_services_caIPAserviceCert` 允许用它 |
| `--certificate-out` | 把签发的 PEM 证书写出来 |

- 主机和服务条目是用来**允许这个名字**的；它们不会把 ingress 控制器或 Pod 变成加入了 IdM 的机器。
- 条目已经存在时，用 `ipa host-show` / `ipa service-show`，不要再加一次。
- 如果 CA 拒绝签发，检查主体、主机条目、配置文件和 CA ACL（[[freeipa-certificate-authority_zh#7. 证书配置文件与 CA ACL|VI-E-08 配置文件与 CA ACL]]）；绝不要为了强行签发而放宽规则。
- 要反复签发的证书，用一个只有这些权限的角色，而不是管理员账户（第 6.1 节）。

在存放密钥的地方**检查**两件事：信任和名字。

```bash
openssl x509 -in app.crt -noout -subject -issuer -dates -ext subjectAltName
openssl verify -purpose sslserver -verify_hostname app.idm.example.com \
  -CAfile ./freeipa-ca.crt app.crt
# 这两个公钥哈希必须一致：
openssl pkey -in app.key -pubout -outform DER | openssl dgst -sha256
openssl x509 -in app.crt -pubkey -noout | openssl pkey -pubin -outform DER | openssl dgst -sha256
```

- `-purpose sslserver` 要求证书带有 serverAuth 扩展密钥用途。
- `-verify_hostname` 检查 SAN；名字不对时报 `error 62 … hostname mismatch`。
- 指纹一致，证明 `app.crt` 和 `app.key` 是一对。
- 要检查**签发后的**证书里的 SAN，而不只是 CSR 里的。我们的 IdM CA 是给自己签名的根，所以服务器证书链只有服务器证书本身；如果用子 CA，就先给出服务器证书，后面跟上它的中间证书。

## 4. 存为 TLS Secret

```bash
kubectl -n pki-demo create secret tls app-tls --cert=app.crt --key=app.key
# 以后续期时：用相同参数渲染后 apply，即可更新已有的 Secret
kubectl -n pki-demo create secret tls app-tls --cert=app.crt --key=app.key \
  --dry-run=client -o yaml | kubectl apply -f -
shred -u app.key      # 确认 Secret 无误后，删除工作站上的副本
```

- Secret 的类型是 `kubernetes.io/tls`，键是 `tls.crt` 和 `tls.key`。有证书链时，`tls.crt` 先放服务器证书，再放中间证书。它绝不包含 CA 私钥。
- **Base64 不是加密**，只是把同样的字节换一种写法。需要时给 Secret 打开静态加密（磁盘上的加密），保护好 etcd 备份，并限制谁能在这个命名空间里 `get` Secret。

## 5. 对外提供服务

### 5.1 Ingress

把 `nginx` 换成你的控制器的类（`kubectl get ingressclass`）。社区版 **Ingress NGINX** 控制器已在 2026 年 3 月退役，不再有安全修复。请用一个仍有人维护的控制器，或者 Gateway API（5.2）。`Ingress` API 本身保持稳定。

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: my-app
  namespace: pki-demo
spec:
  ingressClassName: nginx
  tls:
    - hosts: ["app.idm.example.com"]
      secretName: app-tls
  rules:
    - host: app.idm.example.com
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
kubectl -n pki-demo get ingress my-app              # ADDRESS 一栏显示 ingress IP
curl --cacert ./freeipa-ca.crt https://app.idm.example.com/
# DNS 发布之前，把名称固定到 ingress IP 进行测试（名称检查依然有效）：
curl --cacert ./freeipa-ca.crt \
  --resolve app.idm.example.com:443:192.168.1.80 https://app.idm.example.com/
```

### 5.2 Gateway API

需要先装好一个 Gateway API 实现，并把类名换成你的。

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
      hostname: app.idm.example.com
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
  hostnames: ["app.idm.example.com"]
  rules:
    - backendRefs:
        - name: my-app
          port: 80
```

两个示例都**在前门终止 TLS**，再用没加密的 HTTP 转给后端；如果里面这一步也必须加密，要另外设置后端 TLS。

### 5.3 自己提供 TLS 的 Pod

把 `app-tls` 作为只读的 Secret 卷，挂进唯一需要这把密钥的那个应用，并让应用的 HTTPS 监听器用 `tls.crt` 和 `tls.key`。如果你收紧了文件权限（比如 `defaultMode: 0440`），就设置 Pod 的 `fsGroup`，让非 root 进程仍然读得到密钥。光有 Secret，不会启动任何 TLS 服务器。

## 6. 自动签发与续期

从 CSR 签发的证书**没有任何程序在跟踪**：IdM 的 certmonger 只续期它被要求跟踪的证书。在第一张证书过期之前，从下面选一种方式。

| 方式 | 谁握着密钥 | 续期 | 什么时候合适 |
|---|---|---|---|
| certops 机器 + certmonger | 一台加入了域的虚拟机；再复制进 Secret | certmonger + 保存后运行的脚本 | 名字不多，没有 ACME |
| FreeIPA ACME + cert-manager | 集群里的 cert-manager | cert-manager，自动 | 名字很多，HTTP-01 或 DNS-01 质询能通过 |
| 手工（第 2–4 节） | 管理机器 | 日历 + `checkend` 告警（第 7 节） | 学习、一次性的证书 |

绝不要为了省事，把 IdM 根签名密钥导入 cert-manager 的 `CA` 签发者：那会把你整个领域的密钥放进一个 Kubernetes Secret。

### 6.1 使用 certmonger 的 certops 主机

给一台加入了域的机器授权，让它只管理它负责续期的那些服务，然后让 certmonger 用这台机器自己的 keytab 申请和续期：

```bash
ipa service-add-host HTTP/app.idm.example.com --hosts=certops.idm.example.com
# 在 certops 上以 root 执行：
ipa-getcert request -K HTTP/app.idm.example.com -D app.idm.example.com \
  -k /etc/pki/tls/private/app.key -f /etc/pki/tls/certs/app.crt \
  -C "/usr/local/sbin/push-app-tls"      # 你的脚本：kubectl apply 这个 Secret
```

`ipa-getcert` 的选项说明见 [[freeipa-certificate-authority_zh#6.1 已注册主机上的服务（certmonger）|VI-E-08 CA 第 6.1 节]]。保存后运行的脚本需要一个权限非常窄的 kubeconfig：它只能更新这一个 Secret。

### 6.2 FreeIPA ACME 与 cert-manager

在 IdM 上打开 ACME（见 [[freeipa-certificate-authority_zh#9. ACME|VI-E-08 CA 第 9 节]]），然后从管理主机检查目录：

```bash
curl --cacert ./freeipa-ca.crt https://ipa-ca.idm.example.com/acme/directory
```

然后创建一个 `ClusterIssuer`：

```yaml
apiVersion: cert-manager.io/v1
kind: ClusterIssuer
metadata:
  name: freeipa-acme
spec:
  acme:
    server: https://ipa-ca.idm.example.com/acme/directory
    caBundle: <已验证的 freeipa-ca.crt 经 base64 -w0 编码后的内容>   # 对 ACME 端点本身的信任
    privateKeySecretRef:
      name: freeipa-acme-account-key                        # ACME 账户密钥，由 cert-manager 生成
    solvers:
      - http01:
          ingress:
            ingressClassName: nginx                         # 你的控制器的类
```

再创建一个 `Certificate`，让 cert-manager 创建并续期 `app-tls` Secret（带注解的 Ingress 也可以）：

```yaml
apiVersion: cert-manager.io/v1
kind: Certificate
metadata:
  name: app
  namespace: pki-demo
spec:
  secretName: app-tls
  dnsNames: ["app.idm.example.com"]
  issuerRef:
    kind: ClusterIssuer
    name: freeipa-acme
```

- ACME 靠一次测试（质询，challenge）证明你控制着这个 **DNS 名字**，而不是靠 Kerberos 身份；第 3 节的主机和服务条目在这里用不上。你要决定谁能连到 ACME 服务，以及它该为哪些名字签发证书。
- 用 HTTP-01 时，IdM CA 服务器必须能访问 ingress 上的 `http://app.idm.example.com/.well-known/acme-challenge/…`。如果访问不到，就对一个你能更新的区域用 DNS-01。
- ACME 证书有效 90 天；cert-manager 会在过期前很早就续期。

## 7. 续期、吊销与监控

| 事件 | 怎么做 | Pod 的 CA 信任要变吗？ |
|---|---|---|
| 应用证书快过期了 | 重新签发（或让 certmonger/cert-manager 来做），`kubectl apply` Secret，重新加载服务器 | 不需要 |
| 应用密钥泄露 | 吊销证书，换新密钥和证书，调查原因 | 不需要 |
| IdM CA 证书续期或更换 | 按 [[freeipa-certificate-authority_zh#11. CA 证书自身的生命周期\|VI-E-08 CA 生命周期]]做 | 需要，每一份信任副本都要更新（[[kubernetes-trust-freeipa-ca_zh#8. 轮换 CA 证书包\|VI-F-01 轮换]]） |

```bash
# 自己跟踪的叶证书，提前 30 天告警
openssl x509 -in app.crt -noout -checkend 2592000 || echo "app.crt expires within 30 days"
# 或者从集群中读取
kubectl -n pki-demo get secret app-tls -o jsonpath='{.data.tls\.crt}' | base64 -d | \
  openssl x509 -noout -enddate -serial
# 吊销（序列号来自上一行或 ipa cert-find）
ipa cert-find --subject=app.idm.example.com
ipa cert-revoke 0x1F4A9C3D --revocation-reason=1     # 1 = 密钥泄露，4 = 已被取代
```

吊销原因代码，以及吊销信息怎样发布出去，见 [[freeipa-certificate-authority_zh#6.3 查找、导出、吊销|VI-E-08 CA 第 6.3 节]]。大多数 ingress 控制器会自己发现 Secret 变了；在启动时读 `tls.crt` 的 Pod 需要 `kubectl rollout restart`。

## 8. 故障排查

| 症状 | 可能原因 | 先做什么 |
|---|---|---|
| `ipa host-add`：没有 A/AAAA 记录 | 要先有 DNS 记录，才能建立身份 | 先发布记录（或有意地用 `--force`） |
| `ipa cert-request` 被拒绝 / SAN 被拒 | CA 的规则 | SAN 必须属于这个主体的主机；检查 CA ACL 和配置文件 |
| `openssl verify` 错误 62 | 证书上的名字不对 | 把签发证书的 SAN 和客户端用的名字对比一下 |
| 两个密钥指纹不一致 | 证书和密钥不是一对 | 用这把密钥生成的 CSR 重新签发 |
| 浏览器显示 ingress 的默认证书 | Ingress 的 `tls.hosts`/`secretName` 或 Gateway 主机名不匹配 | 检查 Ingress/Gateway 的事件，以及 Secret 名称和命名空间 |
| cert-manager `Order` 一直在等 | ACME 质询连不上 | 从一台 IdM 服务器访问质询 URL；检查 DNS、防火墙和 solver 的类 |
| cert-manager 访问目录时报 `x509: certificate signed by unknown authority` | 缺少 `caBundle` | 把检查过的 CA 的 base64 放进 `ClusterIssuer` |
| 客户端报错误 20 / 19 | 客户端不信任 IdM CA | 把 CA 提供给客户端（见[[kubernetes-trust-freeipa-ca_zh#9. 故障排查\|VI-F-01 信任的故障排查]]） |

## 9. 参考资料

- Red Hat，[RHEL 10 文档](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10)：*Managing certificates in IdM*（签发、配置文件、ACME）。
- FreeIPA，[Certmonger](https://www.freeipa.org/page/Certmonger) 与 [ACME 设计](https://www.freeipa.org/page/V4/ACME)。
- Kubernetes：[Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)、[kubectl create secret tls](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_secret_tls/)、[Ingress NGINX 退役](https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/)、[Gateway API](https://gateway-api.sigs.k8s.io/)。
- cert-manager，[ACME 签发者](https://cert-manager.io/docs/configuration/acme/)。
- OpenSSL [verify](https://docs.openssl.org/master/man1/openssl-verify/)；IETF [RFC 8555](https://www.rfc-editor.org/rfc/rfc8555)（ACME）、[RFC 9525](https://www.rfc-editor.org/rfc/rfc9525)（服务身份）。
