---
title: "VI.E.08 Rocky Linux 10 上的 FreeIPA 证书颁发机构（Dogtag）"
unlisted: true
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_certificate_authority_zh
---

[[freeipa-certificate-authority_en|VI.E.08 English]] · [[security/access/freeipa/index|VI.E.00 FreeIPA]] · [[identity-and-pki-overview_zh|VI.A.01 身份与 PKI 总览]]

FreeIPA 的集成 CA 是一个 Dogtag PKI 实例，运行在每台安装了 CA 角色的 IdM 服务器上。本篇介绍安装程序构建了什么、其他机器如何信任它、如何签发、限制、续期和吊销证书，以及证书过期后如何恢复。通用概念（CSR、证书链、信任库、吊销）见 [[pki-and-x509-certificates_zh|VI.A.04 PKI 与 X.509 证书]]；CA 的安装见[[freeipa-server-installation_zh|VI.E.03 服务器安装]]；把它的证书分发到 Kubernetes 见 [[kubernetes-trust-freeipa-ca_zh|VI.F.01 Kubernetes：信任 FreeIPA CA]]。

![VI.E.09 FreeIPA CA 到 Kubernetes 的工作流程（A3，英文）。阶段 2–4（创建 CA、验证 CA、建立初始信任）以及 B 区的生命周期循环是本篇的主题](freeipa_ca_kubernetes_workflow_a3.svg)

我们的域：集成的**自签名根** `CN=IDM.EXAMPLE.COM Root CA,O=IDM.EXAMPLE.COM`，CA 服务器为 `ipa01`（续期服务器、CRL 发布者）和 `ipa02`，都在 `idm.example.com` 中。

## 1. 三种 CA 模式

模式在安装时选定，它决定了谁是信任的根。

| 模式 | 运行什么 | 客户端必须信任什么 | 适用情况 |
|---|---|---|---|
| **集成，自签名根**（默认，我们的选择） | IdM 服务器上的 Dogtag，拥有自己的根密钥 | IdM 根证书 | 允许独立的内部 PKI |
| **集成，由外部签名**（`--external-ca`） | 拥有自己密钥的 Dogtag，其证书由组织 CA 签名 | 组织的根证书（通常已经存在） | 中央 PKI 策略允许下级 CA |
| **无 CA**（提供证书文件，没有 `--no-ca` 选项） | 没有 CA；由你提供 HTTP 和 LDAP 证书 | 签发这些证书的 CA | 证书签发由别处管理；IdM 无法签发主机或工作负载证书 |

每种模式的安装命令见[[freeipa-server-installation_zh#8. 其他安装场景|VI.E.03 服务器安装第 8 节]]。集成 CA 之后无法移除。自签名的 IdM CA 之后可以改由组织 CA 重新签名，外部签名的 CA 也可以改为自签名（见第 11 节）。无 CA 的部署之后可以用 `ipa-ca-install` 添加 CA。

## 2. IdM CA 的构成

| CA | 是什么 | 典型用途 |
|---|---|---|
| `ipa`（IdM CA） | Dogtag CA：自签名根或外部 CA 的下级 | 服务器、主机、服务和用户证书 |
| 轻量级子 CA | 在 Dogtag 内部创建、由 `ipa` 签名的 CA | 收窄信任：VPN 只接受 `vpn-ca` 签发的证书（见第 8 节） |
| 外部 CA | 不由 IdM 管理 | IdM 可以在用户、主机和服务上存放它们的证书，并信任它们的证书链 |

**系统证书**，由所有 CA 服务器共享。*CA 续期服务器*统一续期一次，再通过 LDAP 分发：

| 证书 | 昵称 / 位置 | 用途 |
|---|---|---|
| IdM CA | `/etc/pki/pki-tomcat/alias` 中的 `caSigningCert cert-pki-ca`；`/etc/ipa/ca.crt` | 签署一切；信任标志 `CT,C,C` |
| OCSP 签名 | `ocspSigningCert cert-pki-ca` | 签署 OCSP 响应 |
| CA 子系统 | `subsystemCert cert-pki-ca`；LDAP `uid=pkidbuser,ou=people,o=ipaca` | Dogtag 向 LDAP 认证 |
| 审计签名 | `auditSigningCert cert-pki-ca` | 签署 CA 审计日志 |
| IPA RA 代理 | `/var/lib/ipa/ra-agent.pem`；LDAP `uid=ipara,ou=people,o=ipaca` | IdM 框架和 certmonger 向 CA 认证 |
| KRA 传输 / 存储 | KRA 的 NSS 条目 | 保险库加密（仅在安装 KRA 时，见第 15 节） |

**每台服务器自己的服务证书**，每台服务器的密钥和主题都不同：

| 证书 | 位置 | 必须包含 |
|---|---|---|
| Dogtag Tomcat 服务器 | `Server-Cert cert-pki-ca` | `CN=<主机名>` |
| Apache（Web UI、API） | `/var/lib/ipa/certs/httpd.crt` | SAN `DNS:<主机名>`，主体 `HTTP/<主机名>@IDM.EXAMPLE.COM` |
| LDAP（389-ds TLS/StartTLS） | `/etc/dirsrv/slapd-IDM-EXAMPLE-COM/` 中的 `Server-Cert` | SAN `DNS:<主机名>`，主体 `ldap/<主机名>@IDM.EXAMPLE.COM` |
| KDC（PKINIT） | `/var/kerberos/krb5kdc/kdc.crt` | EKU `id-pkinit-KPkdc`，主体 `krbtgt/IDM.EXAMPLE.COM@IDM.EXAMPLE.COM` |

写入每张签发证书的**吊销端点**（80 端口，已签名的数据）：

- CRL：`http://ipa-ca.idm.example.com/ipa/crl/MasterCRL.bin`
- OCSP：`http://ipa-ca.idm.example.com/ca/ocsp`

`ipa-ca.idm.example.com` 必须解析到每一台 CA 服务器（见 [[freeipa-dns-records_zh#5. 系统记录：SRV、TXT 与 ipa-ca|VI.E.02 DNS 记录]]）。

**默认有效期：**

| 证书 | 有效期 | 续期 |
|---|---|---|
| 自签名 IdM CA | 20 年 | 续期服务器上的 certmonger |
| 服务证书和系统证书 | 约 2 年 | certmonger，到期前 **28 天** |
| ACME 证书 | 90 天 | 由 ACME 客户端负责 |

## 3. 检查 CA

```bash
kinit admin
ipa ca-find                                  # ipa 以及所有子 CA
ipa ca-show ipa --all
ipa config-show | grep -i 'CA renewal'       # 哪台服务器续期系统证书
sudo ipa-crlgen-manage status                # 在每台 CA 服务器上：这台是否发布 CRL？
sudo certutil -L -d /etc/pki/pki-tomcat/alias
sudo getcert list | grep -E 'Request ID|status:|subject:|expires:|CA:'
sudo ipa-cacert-manage list                  # 存放在 LDAP 中的 CA 证书（在服务器上执行）
openssl x509 -in /etc/ipa/ca.crt -noout -subject -issuer -dates -fingerprint -sha256
openssl crl2pkcs7 -nocrl -certfile /etc/ipa/ca.crt | openssl pkcs7 -print_certs -noout   # 证书包中的每一张证书
```

`/etc/ipa/ca.crt`（权限 0644）是公开的。CA 续期之后或使用外部签名 CA 时，它可能包含多张证书；`openssl x509` 只显示第一张，所以要用 `crl2pkcs7` 管道。签名密钥本身从不离开 Dogtag 的 NSS 数据库（以及它的加密备份 `/root/cacert.p12`）。

## 4. CA 续期服务器与 CRL 发布者

必须**恰好一台** CA 服务器是 **CA 续期服务器**，并且应当恰好一台发布 **CRL**。除非你迁移它们，这两个角色都属于第一台 CA 服务器。续期服务器必须在线并保持复制：如果它错过续期窗口，其他 CA 服务器会不断重新安装即将过期的证书，直到证书真正过期，IdM 随之停止工作。

```bash
# 角色在谁那里？
ipa server-role-find --role='CA server'
ipa config-show | grep 'CA renewal'
sudo ipa-crlgen-manage status                                   # 在每台 CA 服务器上

# 迁移续期角色
ipa config-mod --ca-renewal-master-server=ipa02.idm.example.com

# 迁移 CRL 发布
sudo ipa-crlgen-manage disable                                  # 在当前发布者（ipa01）上
sudo ipa-crlgen-manage enable                                   # 在新的发布者（ipa02）上
```

`ipa-cacert-manage renew` 和 `ipa-cert-fix` 也会把运行它们的服务器变成续期服务器。

CRL 默认每四小时重新生成一次。要在 CRL 发布者上修改间隔：停止 `pki-tomcatd@pki-tomcat`，在 `/var/lib/pki/pki-tomcat/conf/ca/CS.cfg` 中设置 `ca.crl.MasterCRL.autoUpdateInterval=60`（分钟），然后重新启动。

**下线同时持有两个角色的服务器：**

```bash
kinit admin
ipa config-mod --ca-renewal-master-server=ipa02.idm.example.com
sudo pki-server ca-config-set ca.certStatusUpdateInterval 0 && sudo ipactl restart     # 在 ipa01（旧）上
sudo pki-server ca-config-unset ca.certStatusUpdateInterval && sudo ipactl restart     # 在 ipa02（新）上
sudo ipa-crlgen-manage disable                                  # 在 ipa01 上
sudo ipa-crlgen-manage enable                                   # 在 ipa02 上
sudo ipactl stop                                                # 在 ipa01 上
ipa server-del ipa01.idm.example.com                            # 在 ipa02 上
sudo ipa-server-install --uninstall                             # 在 ipa01 上
```

移除服务器的通用步骤见[[freeipa-replicas-and-topology_zh|VI.E.04 副本与拓扑]]。

## 5. 建立对 IdM CA 的初始信任

**`ca.crt` 的第一份副本是整个系统中安全上最关键的一份。** 谁控制了它，谁就控制了之后所有信任它的东西。

**已注册的主机**无需任何手工操作。`ipa-client-install` 写入 `/etc/ipa/ca.crt` 并把 IdM CA 加入系统信任库，CA 变更后由 `sudo ipa-certupdate` 刷新两者。不要在这类主机上再手工添加第二个信任锚。

**未注册的机器**（管理工作站、设备、构建主机）：

```bash
# 1. 通过已认证的渠道复制（主机密钥已核对的 SSH，或虚拟机控制台）
scp alice-adm@ipa01.idm.example.com:/etc/ipa/ca.crt ./freeipa-ca.crt

# 2. 与安装时记录的指纹比对（服务器安装第 5 节）
openssl x509 -in ./freeipa-ca.crt -noout -fingerprint -sha256

# 3. 不改动系统信任库进行测试
curl -sS --cacert ./freeipa-ca.crt -o /dev/null -w '%{http_code}\n' https://ipa01.idm.example.com/ipa/ui/
echo "curl exit code: $?"
```

- 退出码 0 表示 TLS 成功，与 HTTP 状态无关（重定向或 401 仍然是 TLS 成功，也仍然没有登录）。证书验证失败时打印 `000`，退出码为 60（见 [[tls-handshake-and-verification_zh#5.3 错误信息及其含义|VI.B.01 TLS 错误]]）。
- 绝不要信任刚从未经验证的 HTTPS 下载的文件。如果是证书包，要认证整个文件并检查其中的每一张证书，而不只是第一个指纹。
- 要在未注册的机器上全系统信任该 CA，用 `update-ca-trust`（Rocky）或 `update-ca-certificates`（Ubuntu）把它安装为信任锚，步骤见 [[pki-and-x509-certificates_zh#7. 信任库与 CA 服务器|VI.A.04 PKI 第 7 节]]。全局信任锚会扩大整台机器所信任的范围，所以在够用时优先使用针对应用的信任（`--cacert`、`REQUESTS_CA_BUNDLE`、Java 信任库）。
- 安装 CA 证书并不会注册主机：没有 SSSD、没有 keytab、没有 IdM 用户。那是[[freeipa-client-enrollment_zh|VI.E.05 客户端注册]]的工作。
- **Kubernetes** 通过 ConfigMap 使用同一份已验证的文件：见 [[kubernetes-trust-freeipa-ca_zh|VI.F.01 Kubernetes：信任 FreeIPA CA]]。

## 6. 签发证书

**默认策略：** `ipa cert-request` 在 CA `ipa` 上使用配置文件 `caIPAserviceCert`。默认的 CA ACL `hosts_services_caIPAserviceCert` 允许每个主机和服务申请该配置文件；用户需要一条授予其某个配置文件的 CA ACL（见第 7 节）。请求中的每个 SAN 都必须属于申请的主体或其别名，否则请求被拒绝。

| 方式 | 密钥在哪里生成 | 续期 | 适用于 |
|---|---|---|---|
| certmonger（`ipa-getcert`） | 已注册的主机上 | 自动 | 已注册主机上的服务 |
| CSR + `ipa cert-request` | 密钥将要使用的地方 | **手工**：自己跟踪到期时间 | 设备、未注册的系统、一次性的工作负载 |
| ACME（见第 9 节） | 由 ACME 客户端生成 | 自动（由客户端） | Web 服务器、Kubernetes 中的 cert-manager |

### 6.1 已注册主机上的服务（certmonger）

```bash
ipa service-add HTTP/web01.idm.example.com             # 可选；certmonger 也能创建它

# 在 web01（已注册客户端）上以 root 执行
sudo ipa-getcert request \
  -K HTTP/web01.idm.example.com \
  -k /etc/pki/tls/private/web01.key \
  -f /etc/pki/tls/certs/web01.crt \
  -g 3072 \
  -D web01.idm.example.com \
  -C "systemctl reload httpd"
sudo ipa-getcert list -f /etc/pki/tls/certs/web01.crt  # status: MONITORING
```

| 选项 | 含义 |
|---|---|
| `-K` | 证书所属的 Kerberos 主体 |
| `-k` / `-f` | 私钥文件 / 证书文件（`ipa-getcert` = `getcert … -c IPA`） |
| `-g` | 需要生成新密钥时的密钥长度 |
| `-D` / `-N` | DNS SAN / 主题 |
| `-C` | 每次（重新）签发后运行的命令，例如重新加载服务 |
| `-T` / `-X` | 证书配置文件 / 签发的子 CA |

```bash
sudo getcert resubmit -i 20261202101500            # 立即续期（例如添加 SAN 之后）
sudo getcert stop-tracking -i 20261202101500       # 停止跟踪（文件保留）
sudo getcert start-tracking -c IPA -f /path/cert.pem -k /path/key.pem   # 不加 -c IPA 会停在 NEED_CA
```

### 6.2 通过 CSR 签发

```bash
# 在将要使用该密钥的机器上
openssl req -new -newkey rsa:3072 -nodes \
  -keyout app.key -out app.csr \
  -subj "/CN=app.idm.example.com" \
  -addext "subjectAltName=DNS:app.idm.example.com"

# 在持有票据的管理工作站上
ipa host-add app.idm.example.com --force               # 名字（尚）不在 DNS 中时加 --force
ipa service-add HTTP/app.idm.example.com --force
ipa cert-request app.csr --principal=HTTP/app.idm.example.com --certificate-out=app.crt
openssl x509 -in app.crt -noout -subject -issuer -ext subjectAltName -dates
```

在将要使用密钥的地方生成 CSR；绝不要把服务私钥复制到 IdM 服务器上。使用其他配置文件时加 `--profile-id=…`，使用子 CA 时加 `--ca=…`。需要自己 IdM 证书的 Kubernetes 工作负载走的就是这条路径：见 [[kubernetes-workload-certificates_zh|VI.F.02 Kubernetes 工作负载证书]]。

### 6.3 查找、导出、吊销

```bash
ipa cert-find --subject=app.idm.example.com
ipa cert-find --validnotafter-to=2027-03-01        # 某日期前到期的证书
ipa cert-show 0x1F4A9C3D --out=cert.pem            # 十进制或 0x 十六进制序列号
ipa cert-revoke 0x1F4A9C3D --revocation-reason=4   # 4 = superseded（已被取代）
ipa cert-remove-hold 0x1F4A9C3D                    # 仅适用于原因 6
```

| 代码 | 原因 | 代码 | 原因 |
|---|---|---|---|
| 0 | 未指定（默认） | 5 | 停止运营 |
| 1 | 密钥泄露 | 6 | 证书挂起（唯一可撤回的原因） |
| 2 | CA 泄露 | 8 | 从 CRL 中移除 |
| 3 | 隶属关系变更 | 9 | 权限撤回 |
| 4 | 已被取代 | 10 | 属性机构泄露 |

吊销信息通过 CRL 和 OCSP 发布（见第 2 节），因此检查吊销状态的客户端需要能解析 `ipa-ca` 并访问 80 端口。客户端是否真的拒绝已吊销的证书，取决于它的库和配置；吊销既不能代替到期监控，也不能代替密钥泄露后的事件响应。

## 7. 证书配置文件与 CA ACL

**配置文件**规定证书的样子：有效期、密钥用途、扩展密钥用途、扩展。**CA ACL** 决定谁可以在哪个 CA 上使用哪个配置文件。内置配置文件包括 `caIPAserviceCert`（TLS 服务器/客户端）、`IECUserRoles`、`KDCs_PKINIT_Certs` 和 `acmeIPAServerCert`（ACME 使用）。

示例：为一组服务创建 90 天的 TLS 配置文件。

```bash
ipa certprofile-show caIPAserviceCert --out=svc90d.cfg
# 编辑 svc90d.cfg：
#   profileId=svc90d
#   grep -n 'range' svc90d.cfg   -> 把 ValidityDefault 的 ...default.params.range 设为 90
#                                   并把对应的 ...constraint.params.range 设为 90
ipa certprofile-import svc90d --file=svc90d.cfg --desc="TLS server, 90 days" --store=TRUE

ipa caacl-add svc90d_acl
ipa caacl-add-profile svc90d_acl --certprofile=svc90d
ipa caacl-add-ca svc90d_acl --cas=ipa
ipa caacl-add-host svc90d_acl --hostgroups=k8s-ingress
ipa caacl-add-service svc90d_acl --services=HTTP/app.idm.example.com
ipa caacl-show svc90d_acl

ipa cert-request app.csr --principal=HTTP/app.idm.example.com --profile-id=svc90d
```

示例：S/MIME 用户证书（见 [[smime-email-encryption_zh|VI.A.06 S/MIME]]）。复制一个配置文件，把扩展密钥用途改为电子邮件保护（`policyset.serverCertSet.7.default.params.exKeyUsageOIDs=1.3.6.1.5.5.7.3.4`），以 `smime` 为名导入，再授权给一个组：

```bash
ipa caacl-add smime_acl
ipa caacl-add-user smime_acl --group=smime_users
ipa caacl-add-profile smime_acl --certprofile=smime
ipa cert-request user.csr --principal=alice --profile-id=smime
```

- 用 `ipa certprofile-mod svc90d --file=svc90d.cfg` 原地更新配置文件。
- `admin` 以及拥有 *Request Certificate ignoring CA ACLs* 权限的用户会绕过 CA ACL 检查。
- 要快速停止签发某一类证书：`ipa caacl-disable ACL`，或禁用对应的子 CA。

## 8. 轻量级子 CA

```bash
ipa ca-add vpn-ca --subject="CN=VPN CA,O=IDM.EXAMPLE.COM" --desc="VPN client certificates"
sudo ipa-certupdate                 # 在一台 CA 服务器上：为子 CA 建立 certmonger 跟踪
ipa ca-show vpn-ca --chain --certificate-out=vpn-ca-chain.pem

ipa caacl-add vpn_acl
ipa caacl-add-ca vpn_acl --cas=vpn-ca
ipa caacl-add-profile vpn_acl --certprofile=IECUserRoles
ipa caacl-add-user vpn_acl --group=vpn-users
ipa cert-request alice.csr --principal=alice --ca=vpn-ca --profile-id=IECUserRoles
```

- 让 VPN 服务器**只**信任 `vpn-ca`，而不是整个 IdM CA：这正是子 CA 的意义。
- 不运行 `ipa-certupdate` 就没有任何东西续期子 CA 证书；它过期时，它签发的一切都会失效。
- 子 CA 的主题 DN 必须唯一。使用 HSM 的 CA，子 CA 的密钥生成在同一个令牌上。
- 退役：在其证书仍然有效时用 `ipa ca-disable vpn-ca`；只有在它们全部过期后才用 `ipa ca-del vpn-ca`（删除会破坏吊销检查）。`ipa` CA 本身不能被禁用或删除。

## 9. ACME

IdM 内置 ACME 服务端（RFC 8555），因此 certbot、mod_md、cert-manager 等 ACME 客户端可以自动获取证书。它支持 `http-01` 和 `dns-01` 质询，用配置文件 `acmeIPAServerCert` 签发 90 天的证书，并要求随机序列号（见第 10 节）。它部署在每台 CA 服务器上，默认禁用；启用一次即全部启用。

```bash
sudo ipa-acme-manage enable
sudo ipa-acme-manage pruning --enable --cron "0 0 1 * *"   # 清理过期证书
sudo ipa-acme-manage status
```

- 目录 URL：`https://ipa-ca.idm.example.com/acme/directory`。请求通过 `ipa-ca` 名称分散到各台 CA 服务器。
- 日志：`/var/log/pki/pki-tomcat/acme/`。

```bash
# 在已注册的客户端上（certbot 来自 EPEL）
sudo dnf install certbot
sudo certbot certonly --standalone \
  --server https://ipa-ca.idm.example.com/acme/directory \
  -d web01.idm.example.com --register-unsafely-without-email
```

- 已注册的客户端已经信任 IdM CA。在未注册的机器上，先让 ACME 客户端指向 CA 文件（对 certbot：在 root 的环境中设置 `REQUESTS_CA_BUNDLE=/etc/ipa/ca.crt`）。
- ACME 依据对 **DNS 名称**的控制来授权，而不是依据 Kerberos 身份。如果这一点在你的网络中很重要，就限制谁能访问 ACME 端点。
- 在 Kubernetes 中，cert-manager 的 ACME 签发者指向同一个目录 URL（见[[kubernetes-workload-certificates_zh|VI.F.02 工作负载证书]]）。

## 10. 随机序列号与清理

**RSNv3** 是 FreeIPA 4.13 中新 CA 的默认设置，因此 Rocky 10 上也是如此：序列号随机，副本之间无需管理序列号范围，过期的证书和请求可以自动删除。在新的 Rocky 10 服务器上，清理默认开启，过期后保留 30 天。这让 `o=ipaca` 数据库保持精简，一旦签发短期的 ACME 证书，这一点就很重要。RSNv3 只能在创建 CA 时选择；已有的 CA 保持顺序序列号。

## 11. CA 证书自身的生命周期

### 11.1 事件及其影响

| 事件 | 操作 | 信任锚是否必须改变？ |
|---|---|---|
| IdM 自身的服务证书即将到期 | certmonger 自动续期；关注 `getcert list` | 否 |
| 通过 CSR 签发的叶证书即将到期 | 重新签发（或改用 certmonger/ACME），部署，重新加载服务 | 否 |
| IdM CA 证书续期，密钥不变 | `ipa-cacert-manage renew`，然后在所有地方运行 `ipa-certupdate`；更新每一份未注册的副本 | **是，必须在旧证书到期前完成** |
| CA 密钥轮换或新的根 | 同时分发**新旧两个**根，迁移叶证书，然后移除旧根 | 是 |
| 叶证书私钥泄露 | `ipa cert-revoke SERIAL --revocation-reason=1`，新密钥和新证书，调查原因 | 否 |
| CA 私钥泄露 | 按事件预案：新建 CA，重新签发一切，在所有地方移除旧信任锚 | 是，紧急 |

“未注册的副本”指 Kubernetes ConfigMap（见 [[kubernetes-trust-freeipa-ca_zh|VI.F.01 Kubernetes 信任]]）、Java 信任库、内嵌 CA 的容器镜像，以及未注册机器上的浏览器。新 CA 证书要在用它签发任何东西**之前**分发出去，并且在每台服务器都出示新 CA 签发的叶证书之前，证书包中要保留旧证书。

### 11.2 续期

**自签名 IdM CA（我们的情况）：** 续期服务器上的 certmonger 会自动续期。按需续期：

```bash
sudo ipa-cacert-manage renew --self-signed     # 在 CA 续期服务器上
```

**外部签名的 IdM CA：** 你必须在到期前足够早地自己续期。同样的命令也可以把自签名 CA 变为外部签名：

```bash
sudo ipa-cacert-manage renew --external-ca                     # 写出 /var/lib/ipa/ca.csr
#   上级为 AD CS 时：加 --external-ca-type=ms-cs [--external-ca-profile=…]
# … 让上级 CA 签署 /var/lib/ipa/ca.csr …
sudo ipa-cacert-manage renew \
  --external-cert-file=/root/ipa-ca-renewed.pem \
  --external-cert-file=/root/parent-ca-chain.pem
```

**外部签名 → 自签名：** `sudo ipa-cacert-manage renew --self-signed`。之前签发的证书依然有效；只有 CA 证书改变。

**上级 CA 续期了它自己的证书：** 安装新上级证书链中的每一张证书，**每个文件一张证书**（文件中只读取第一张证书）：

```bash
sudo ipa-cacert-manage install /root/new-intermediate.pem
sudo ipa-cacert-manage install /root/new-root.pem
```

### 11.3 每次 CA 证书变更之后

在每台服务器上（续期服务器优先）运行 `ipa-certupdate`，然后在每台客户端上运行。它从 LDAP 重写 `/etc/ipa/ca.crt`、IdM 的 NSS 数据库和系统信任库。然后确认新证书已列出：

```bash
sudo ipa-certupdate
openssl crl2pkcs7 -nocrl -certfile /etc/ipa/ca.crt | openssl pkcs7 -print_certs -noout
```

接着更新 11.1 中列出的未注册副本。

## 12. 为 Web UI 和 LDAP 使用第三方证书

当 Web UI 或 LDAP 必须出示公共 CA 或企业 CA 的证书时使用。它按服务器逐台进行，因为每台服务器有自己的 HTTP 和 LDAP 密钥，并且至少还要有一台服务器的证书仍然有效（命令要通过 TLS 与它通信）。

```bash
# 1. 信任签发证书链（每个文件一张证书），然后刷新本地数据库
sudo ipa-cacert-manage install /root/corp-intermediate.pem
sudo ipa-cacert-manage install /root/corp-root.pem
sudo ipa-certupdate

# 2. 密钥和 CSR
openssl req -new -newkey rsa:4096 -nodes -keyout ipa01.key -out ipa01.csr \
  -subj "/CN=ipa01.idm.example.com" -addext "subjectAltName=DNS:ipa01.idm.example.com"
# … 让外部 CA 签发为 ipa01.crt …

# 3. 安装（会提示输入 Directory Manager 密码）
sudo ipa-server-certinstall -w --pin=KEY_PASSWORD ipa01.key ipa01.crt   # -w = Web 服务器
sudo ipa-server-certinstall -d --pin=KEY_PASSWORD ipa01.key ipa01.crt   # -d = 目录服务器
sudo systemctl restart httpd dirsrv@IDM-EXAMPLE-COM
sudo ipa-certupdate        # 如果证书链变了，客户端上也要运行
```

certmonger 不会续期第三方证书。把它们的到期时间纳入监控；`ipa-healthcheck` 会提前 28 天警告。

## 13. 证书过期后的恢复

症状：IdM 无法启动，`pki-tomcatd` 失败，Web UI 报错，`getcert list` 显示 `CA_UNREACHABLE` 或已过去的日期。

```bash
# 在 CA 续期服务器上。先备份：ipa-cert-fix 的修改不可逆。
sudo ipactl start --ignore-service-failures    # LDAP 必须在运行
sudo ipa-cert-fix                              # 列出过期证书；回答 "yes"
sudo ipactl status

# 然后在其他每台服务器上
sudo ipactl restart --force
sudo getcert list | grep -E 'Request ID|status:|subject:'
# 某台 CA 服务器自己的 Server-Cert 仍显示 CA_UNREACHABLE 时：
sudo ipa-cert-fix
```

有多台 CA 服务器损坏时：先确认 LDAP 复制正常，在一台 CA 服务器上运行 `ipa-cert-fix`，在其他服务器上用 `getcert resubmit` 触发共享证书的续期，然后才在那些服务器上运行 `ipa-cert-fix`。在非续期 CA 服务器上运行 `ipa-cert-fix` 会使它成为续期服务器。

**IdM CA 证书本身过期**（最严重的情况）：

```bash
# 在续期服务器上
sudo ipa-cacert-manage renew --self-signed
sudo ipactl stop
sudo ipa-cert-fix
sudo ipa-certupdate
sudo ipactl start
# 外部签名的 CA：renew --external-ca，让上级签名，再 renew --external-cert-file=…
# 最后依次在续期服务器、所有副本、所有客户端上运行 ipa-certupdate
```

## 14. 监控到期时间

预防胜过 `ipa-cert-fix`。需要关注：

```bash
sudo getcert list | grep -E 'status:|expires:'          # 每个请求都应为 MONITORING
sudo ipa-healthcheck --source ipahealthcheck.ipa.certs --failures-only
ipa cert-find --validnotafter-to=2027-03-01             # 某日期前到期的证书

# CA 证书需要很长的提前量来重新分发信任：提前 365 天告警
openssl x509 -in /etc/ipa/ca.crt -noout -checkend 31536000 \
  && echo "CA 有效期超过一年" || echo "CA 一年内到期：计划续期"
# 通过 CSR 签发的叶证书：提前 30 天告警
openssl x509 -in app.crt -noout -checkend 2592000 || echo "app.crt 30 天内到期"
```

如果证书在 N 秒后仍然有效，`-checkend N` 返回 0。同时保持续期服务器健康并正常复制（见第 4 节）。健康检查定时器和告警的设置见[[freeipa-operations_zh|VI.E.10 运维]]。

## 15. KRA 与保险库

密钥恢复机构（KRA）存放由 CA 基础设施加密的机密（“保险库”）。

```bash
sudo ipa-kra-install                       # 在一台 CA 服务器上；会询问 Directory Manager 密码
ipa vault-add db-secret --type=standard
ipa vault-archive db-secret --in=db-password.txt
ipa vault-retrieve db-secret --out=db-password.txt
ipa vault-add-member db-secret --users=bob
```

至少在两台服务器上安装 KRA，并把一台 KRA 服务器纳入快照和备份：失去最后一台 KRA 就失去存储密钥和所有保险库。

## 16. 参考资料

- Red Hat Enterprise Linux 10 文档，*Managing certificates in IdM*（配置文件、CA ACL、子 CA、续期服务器、CRL、外部 CA、`ipa-cert-fix`、certmonger、ACME）：[docs.redhat.com，RHEL 10](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10)。
- FreeIPA：[Certmonger](https://www.freeipa.org/page/Certmonger)、[ACME 设计](https://www.freeipa.org/page/V4/ACME)。
- IETF：[RFC 5280](https://www.rfc-editor.org/rfc/rfc5280)（证书与 CRL）、[RFC 8555](https://www.rfc-editor.org/rfc/rfc8555)（ACME）。
- 手册页：`ipa-cacert-manage(1)`、`ipa-cert-fix(1)`、`ipa-certupdate(1)`、`ipa-acme-manage(1)`、`ipa-crlgen-manage(1)`、`ipa-server-certinstall(1)`、`getcert(1)`。
