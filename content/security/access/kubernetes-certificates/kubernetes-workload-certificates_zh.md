---
title: "VI.F.02 Kubernetes：来自 FreeIPA CA 的工作负载证书"
unlisted: true
permalink: infra/ssh_freeipa_and_kubernetes/kubernetes_workload_certificates_zh
---

[[kubernetes-workload-certificates_en|VI.F.02 English]] · [[security/access/kubernetes-certificates/index|VI.F.00 Kubernetes 证书]] · [[identity-and-pki-overview_zh|VI.A.01 身份与 PKI 总览]]

[[kubernetes-trust-freeipa-ca_zh|VI.F.01 在 Pod 中信任 FreeIPA CA]] 讲的是 Pod 作为 FreeIPA 的 TLS **客户端**。本篇角色相反：运行在 Kubernetes *内部*的服务是 TLS **服务器**，需要 IdM CA 为它签发自己的证书。这是可选的；Pod 访问 FreeIPA 并不需要它。

![VI.E.09 FreeIPA CA 到 Kubernetes 的工作流程（A3，英文）。阶段 8（工作负载获得自己的证书）以及 B 区右侧的生命周期循环是本篇的主题](freeipa_ca_kubernetes_workflow_a3.svg)

示例：应用 `app.idm.example.com`，由位于 `192.168.1.80` 的 Ingress 控制器对外提供，后端是命名空间 `pki-demo` 中的 Service `my-app`（端口 80）；已验证的 CA 文件是 `./freeipa-ca.crt`。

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
| 1. 密钥 + CSR | 受保护的管理主机（或目标位置） | `openssl req` | 私钥不离开；只有 CSR 被传送 |
| 2. 授权名称 | IdM | `ipa host-add`、`ipa service-add` | 需要先有 DNS 记录 |
| 3. 签发 | IdM | `ipa cert-request` | SAN 必须与主体匹配 |
| 4. 验证 | 管理主机 | `openssl verify`、密钥哈希比对 | |
| 5. 存储 | Kubernetes | `kubectl create secret tls` | Secret 的 RBAC、静态加密 |
| 6. 提供服务 | Kubernetes | Ingress `tls.secretName` 或 Gateway `certificateRefs` | |

证书中写的是稳定的**服务名称**（`app.idm.example.com`），它解析到 ingress 地址，绝不是短暂的 Pod IP。手工执行第 1–5 步适合学习和少量证书；任何需要反复进行的工作都应该自动化（见第 6 节）。

## 2. 密钥与 CSR

在受保护的管理主机上执行；在导入 Kubernetes 之前密钥一直留在那里。更好的做法是在使用它的地方生成，或者交给控制器生成（见第 6 节）。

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
| `umask 077` | 新建的文件（密钥）只有属主可读 |
| `req -new -newkey rsa:3072` | 新建 CSR，并在同一步生成新的 3072 位 RSA 密钥 |
| `-noenc` | 不加密密钥（无人值守的 TLS 需要这样）；旧写法 `-nodes` 仍然可用 |
| `-keyout` / `-out` | 私钥文件 / CSR 文件 |
| `-subj '/CN=…'` | 主题。IdM 保留 CN 并追加它的主题基准：签发后的主题是 `CN=app.idm.example.com,O=IDM.EXAMPLE.COM` |
| `-addext 'subjectAltName=DNS:…'` | 请求的 SAN；客户端用 SAN 匹配主机名 |
| `req -verify -text` | 检查 CSR 的自签名（持有私钥的证明）并打印内容 |

密钥未加密，所以文件权限和存放位置就是它唯一的保护。绝不要把它提交到 Git，也绝不要发给 CA。CSR 是什么，见 [[pki-and-x509-certificates_zh|VI.A.04 PKI 与 X.509]]。

## 3. 授权名称并签发

ingress 名称必须先能解析（一条指向 `192.168.1.80` 的 A 记录，按[[freeipa-dns-records_zh#3. 主机记录：A 与 PTR|VI.E.02 DNS 记录]]发布）。然后持有 IdM 票据，一次性注册逻辑主机和服务并申请证书。这就是 [[freeipa-certificate-authority_zh#6.2 通过 CSR 签发|VI.E.08 CA 第 6.2 节]]的 CSR 方式，用在 ingress 名称上：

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
| `host-add FQDN` | 创建主机身份。使用外部 DNS 时，IdM 会检查是否有 A/AAAA 记录；只有在确定稍后发布 DNS 时才用 `--force` |
| `service-add HTTP/FQDN` | 证书签发给的服务主体 |
| `cert-request CSR_FILE` | 提交 CSR 文件 |
| `--principal` | CSR 中的每个 DNS SAN 都必须属于该主体的主机（或它管理的主机） |
| `--profile-id=caIPAserviceCert` | 默认的 TLS 服务器配置文件，这里显式写出；CA ACL `hosts_services_caIPAserviceCert` 允许使用它 |
| `--certificate-out` | 写出签发的 PEM 证书 |

- 主机和服务条目用来**授权这个名称**；它们不会让 ingress 控制器或 Pod 成为已注册的 IdM 主机。
- 条目已存在时，用 `ipa host-show` / `ipa service-show`，不要再次添加。
- 签发被拒绝时，检查主体、主机条目、配置文件和 CA ACL（见[[freeipa-certificate-authority_zh#7. 证书配置文件与 CA ACL|VI.E.08 配置文件与 CA ACL]]）；绝不要为了强行签发而放宽策略。
- 需要反复签发时，使用委派的角色，而不是管理员账户（见第 6.1 节）。

在密钥所在的工作区**验证**信任和名称两者：

```bash
openssl x509 -in app.crt -noout -subject -issuer -dates -ext subjectAltName
openssl verify -purpose sslserver -verify_hostname app.idm.example.com \
  -CAfile ./freeipa-ca.crt app.crt
# 这两个公钥哈希必须一致：
openssl pkey -in app.key -pubout -outform DER | openssl dgst -sha256
openssl x509 -in app.crt -pubkey -noout | openssl pkey -pubin -outform DER | openssl dgst -sha256
```

- `-purpose sslserver` 要求证书带有 serverAuth 扩展密钥用途。
- `-verify_hostname` 检查 SAN；名称错误时报 `error 62 … hostname mismatch`。
- 哈希一致证明 `app.crt` 属于 `app.key`。
- 检查的是**签发后的**证书里的 SAN，而不只是 CSR 里的。我们的 IdM CA 是自签名根，所以服务器证书链只有叶证书；如果使用子 CA，就先提供叶证书，再跟上它的中间证书。

## 4. 存为 TLS Secret

```bash
kubectl -n pki-demo create secret tls app-tls --cert=app.crt --key=app.key
# 以后续期时：用相同参数渲染后 apply，即可更新已有的 Secret
kubectl -n pki-demo create secret tls app-tls --cert=app.crt --key=app.key \
  --dry-run=client -o yaml | kubectl apply -f -
shred -u app.key      # 确认 Secret 无误后，删除工作站上的副本
```

- Secret 的类型是 `kubernetes.io/tls`，键为 `tls.crt` 和 `tls.key`。如果有证书链，`tls.crt` 先放叶证书，再放中间证书。它绝不包含 CA 私钥。
- **Base64 不是加密。** 在需要时为 Secret 启用静态加密，保护 etcd 备份，并限制谁能在该命名空间中 `get` Secret。

## 5. 对外提供服务

### 5.1 Ingress

把 `nginx` 换成你的控制器的类（`kubectl get ingressclass`）。社区版 **Ingress NGINX** 控制器已于 2026 年 3 月退役，不再获得安全修复：请使用仍在维护的控制器或 Gateway API（见 5.2）。`Ingress` API 本身仍然稳定。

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

需要已安装的 Gateway API 实现；替换类名。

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

两个示例都**在边缘终止 TLS**，再用明文 HTTP 转发到后端；如果内部这一跳也必须加密，要另外配置后端 TLS。

### 5.3 自己提供 TLS 的 Pod

把 `app-tls` 作为 Secret 卷以只读方式挂载到唯一需要该密钥的工作负载中，并让应用的 HTTPS 监听器使用 `tls.crt` 和 `tls.key`。如果收紧了文件权限（例如 `defaultMode: 0440`），就设置 Pod 的 `fsGroup`，让非 root 进程仍能读取密钥。Secret 本身不会启动任何 TLS 服务器。

## 6. 自动签发与续期

通过 CSR 签发的证书**不受任何东西跟踪**：IdM 的 certmonger 只续期它被要求跟踪的证书。在第一张证书到期之前，从下面选一种。

| 方式 | 谁持有密钥 | 续期 | 适用场景 |
|---|---|---|---|
| certops 主机 + certmonger | 一台已注册的虚拟机；再复制进 Secret | certmonger + 保存后钩子 | 少量名称，没有 ACME |
| FreeIPA ACME + cert-manager | 集群内的 cert-manager | cert-manager，自动 | 名称很多，HTTP-01 或 DNS-01 可达 |
| 手工（第 2–4 节） | 管理主机 | 日历 + `checkend` 告警（见第 7 节） | 学习、一次性使用 |

绝不要为了方便把 IdM 根签名密钥导入 cert-manager 的 `CA` 签发者：那会把整个领域的密钥放进一个 Kubernetes Secret。

### 6.1 使用 certmonger 的 certops 主机

授予一台已注册主机只管理它负责续期的那些服务的权限，然后让 certmonger 用该主机自己的 keytab 申请并续期：

```bash
ipa service-add-host HTTP/app.idm.example.com --hosts=certops.idm.example.com
# 在 certops 上以 root 执行：
ipa-getcert request -K HTTP/app.idm.example.com -D app.idm.example.com \
  -k /etc/pki/tls/private/app.key -f /etc/pki/tls/certs/app.crt \
  -C "/usr/local/sbin/push-app-tls"      # 你的脚本：kubectl apply 这个 Secret
```

`ipa-getcert` 的选项说明见 [[freeipa-certificate-authority_zh#6.1 已注册主机上的服务（certmonger）|VI.E.08 CA 第 6.1 节]]。保存后脚本需要一个权限范围很窄的 kubeconfig，只能更新这一个 Secret。

### 6.2 FreeIPA ACME 与 cert-manager

在 IdM 上启用 ACME（见 [[freeipa-certificate-authority_zh#9. ACME|VI.E.08 CA 第 9 节]]），然后从管理主机检查目录：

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

- ACME 通过质询证明对 **DNS 名称**的控制，而不是 Kerberos 身份；第 3 节的主机和服务条目在这里用不到。要决定谁能访问 ACME 端点，以及它应该为哪些名称签发。
- 使用 HTTP-01 时，IdM CA 服务器必须能访问 ingress 上的 `http://app.idm.example.com/.well-known/acme-challenge/…`。如果不能，就对一个你能更新的区域使用 DNS-01。
- ACME 证书有效期 90 天；cert-manager 会在到期前很早就续期。

## 7. 续期、吊销与监控

| 事件 | 处理 | Pod 的 CA 信任要变吗？ |
|---|---|---|
| 工作负载叶证书即将到期 | 重新签发（或交给 certmonger/cert-manager），`kubectl apply` Secret，重新加载服务器 | 不需要 |
| 工作负载密钥泄露 | 吊销证书，换新密钥和证书，调查原因 | 不需要 |
| IdM CA 证书续期或更换 | 按 [[freeipa-certificate-authority_zh#11. CA 证书自身的生命周期\|VI.E.08 CA 生命周期]]处理 | 需要，所有信任副本都要更新（见[[kubernetes-trust-freeipa-ca_zh#8. 轮换 CA 证书包\|VI.F.01 轮换]]） |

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

吊销原因代码以及吊销如何发布，见 [[freeipa-certificate-authority_zh#6.3 查找、导出、吊销|VI.E.08 CA 第 6.3 节]]。大多数 ingress 控制器会自动重新加载变更的 Secret；在启动时读取 `tls.crt` 的 Pod 需要 `kubectl rollout restart`。

## 8. 故障排查

| 症状 | 可能原因 | 首先要做的 |
|---|---|---|
| `ipa host-add`：没有 A/AAAA 记录 | 先有 DNS，后有身份 | 先发布记录（或有意识地使用 `--force`） |
| `ipa cert-request` 被拒绝 / SAN 被拒 | 签发策略 | SAN 必须属于该主体的主机；检查 CA ACL 和配置文件 |
| `openssl verify` 错误 62 | 证书中的名称不对 | 比较签发证书的 SAN 与客户端使用的名称 |
| 两个密钥哈希不一致 | 证书与密钥不匹配 | 用这个密钥生成的 CSR 重新签发 |
| 浏览器显示 ingress 的默认证书 | Ingress 的 `tls.hosts`/`secretName` 或 Gateway 主机名不匹配 | 检查 Ingress/Gateway 的事件，以及 Secret 名称和命名空间 |
| cert-manager `Order` 一直 pending | ACME 质询不可达 | 从 IdM 服务器访问质询 URL；检查 DNS、防火墙和 solver 的类 |
| cert-manager 访问目录时报 `x509: certificate signed by unknown authority` | 缺少 `caBundle` | 把已验证 CA 的 base64 放进 `ClusterIssuer` |
| 客户端报错误 20 / 19 | 客户端不信任 IdM CA | 把 CA 提供给客户端（见[[kubernetes-trust-freeipa-ca_zh#9. 故障排查\|VI.F.01 信任的故障排查]]） |

## 9. 参考资料

- Red Hat，[RHEL 10 文档](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10)：*Managing certificates in IdM*（签发、配置文件、ACME）。
- FreeIPA，[Certmonger](https://www.freeipa.org/page/Certmonger) 与 [ACME 设计](https://www.freeipa.org/page/V4/ACME)。
- Kubernetes：[Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)、[kubectl create secret tls](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_secret_tls/)、[Ingress NGINX 退役](https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/)、[Gateway API](https://gateway-api.sigs.k8s.io/)。
- cert-manager，[ACME 签发者](https://cert-manager.io/docs/configuration/acme/)。
- OpenSSL [verify](https://docs.openssl.org/master/man1/openssl-verify/)；IETF [RFC 8555](https://www.rfc-editor.org/rfc/rfc8555)（ACME）、[RFC 9525](https://www.rfc-editor.org/rfc/rfc9525)（服务身份）。
