---
title: "VI-E-08 FreeIPA CA（Dogtag）"
unlisted: true
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_certificate_authority_zh
---

[[freeipa-certificate-authority_en|VI-E-08 English]] · [[security/freeipa/index|VI-E FreeIPA]] · [[identity-and-pki-overview_zh|VI-A-01 身份与 PKI 总览]]

FreeIPA 集成的**证书颁发机构（CA）**，也就是像护照办公室一样签发证书的那部分，是一个 Dogtag PKI 实例，运行在每台装了 CA 角色的 IdM 服务器上。

这一篇讲安装程序搭了什么、其他机器怎样信任它、怎样签发、限制、续期和吊销证书，以及证书过期之后怎样恢复。通用的概念（CSR、证书链、信任名单、吊销）见 [[pki-and-x509-certificates_zh|VI-A-04 PKI 与 X.509 证书]]；CA 的安装见[[freeipa-server-installation_zh|VI-E-03 服务器安装]]；把它的证书分发到 Kubernetes 见 [[kubernetes-trust-freeipa-ca_zh|VI-F-01 Kubernetes：信任 FreeIPA CA]]。

![VI-E-09 FreeIPA CA 到 Kubernetes 的工作流程（A3，英文）。阶段 2–4（创建 CA、验证 CA、建立初始信任）以及 B 区的生命周期循环是本篇的主题](freeipa_ca_kubernetes_workflow_a3.svg)

我们的域用集成 CA，根证书是**给自己签名的** `CN=IDM.EXAMPLE.COM Root CA,O=IDM.EXAMPLE.COM`。CA 服务器是 `ipa01`（续期服务器、CRL 发布者）和 `ipa02`，都在 `idm.example.com` 里。

## 1. 三种 CA 模式

模式在安装时选定，它决定谁坐在信任链的最顶端。

| 模式 | 运行什么 | 客户端必须信任什么 | 什么时候选它 |
|---|---|---|---|
| **集成，根给自己签名**（默认，我们用的） | IdM 服务器上的 Dogtag，有自己的根密钥 | IdM 根证书 | 你被允许有一套独立的内部 PKI |
| **集成，由外部 CA 签名**（`--external-ca`） | 有自己密钥的 Dogtag，它的证书由组织的 CA 签名 | 组织的根证书（通常已经装好了） | 中央 PKI 规则允许下级 CA |
| **没有 CA**（用证书文件，没有 `--no-ca` 这个选项） | 没有 CA；HTTP 和 LDAP 证书由你提供 | 签发这些证书的那个 CA | 证书在别处管理；IdM 不能签发机器证书或应用证书 |

每种模式的安装命令见[[freeipa-server-installation_zh#8. 其他安装场景|VI-E-03 服务器安装第 8 节]]。集成 CA 以后没法移除。给自己签名的 IdM CA 以后可以改由组织的 CA 重新签名，由外部签名的也可以改成给自己签名（第 11 节）。没有 CA 的部署，以后可以用 `ipa-ca-install` 加上一个 CA。

## 2. IdM CA 的构成

| CA | 是什么 | 常见用途 |
|---|---|---|
| `ipa`（IdM CA） | Dogtag CA：给自己签名的根，或者挂在一个外部 CA 下面 | 服务器、机器、服务和用户证书 |
| 轻量级子 CA | 在 Dogtag 里面创建、由 `ipa` 签名的 CA | 缩小信任范围：VPN 只接受 `vpn-ca` 签发的证书（第 8 节） |
| 外部 CA | 不归 IdM 管 | IdM 可以把它们的证书存在用户、机器和服务上，并信任它们的证书链 |

**系统证书**由所有 CA 服务器共用。*CA 续期服务器*负责续期，再通过 LDAP 分发给其他服务器：

| 证书 | 昵称 / 位置 | 用途 |
|---|---|---|
| IdM CA | `/etc/pki/pki-tomcat/alias` 里的 `caSigningCert cert-pki-ca`；`/etc/ipa/ca.crt` | 给一切签名；信任标志 `CT,C,C` |
| OCSP 签名 | `ocspSigningCert cert-pki-ca` | 给 OCSP 回应签名 |
| CA 子系统 | `subsystemCert cert-pki-ca`；LDAP `uid=pkidbuser,ou=people,o=ipaca` | Dogtag 登录 LDAP |
| 审计签名 | `auditSigningCert cert-pki-ca` | 给 CA 审计日志签名 |
| IPA RA 代理 | `/var/lib/ipa/ra-agent.pem`；LDAP `uid=ipara,ou=people,o=ipaca` | IdM 和 certmonger 登录 CA |
| KRA 传输 / 存储 | KRA 的 NSS 条目 | 保险库加密（只在装了 KRA 时，第 15 节） |

**服务证书**每台服务器各有一套，密钥和名字都不一样：

| 证书 | 位置 | 必须包含 |
|---|---|---|
| Dogtag Tomcat 服务器 | `Server-Cert cert-pki-ca` | `CN=<主机名>` |
| Apache（网页界面、API） | `/var/lib/ipa/certs/httpd.crt` | SAN `DNS:<主机名>`，主体 `HTTP/<主机名>@IDM.EXAMPLE.COM` |
| LDAP（389-ds TLS/StartTLS） | `/etc/dirsrv/slapd-IDM-EXAMPLE-COM/` 中的 `Server-Cert` | SAN `DNS:<主机名>`，主体 `ldap/<主机名>@IDM.EXAMPLE.COM` |
| KDC（PKINIT） | `/var/kerberos/krb5kdc/kdc.crt` | EKU `id-pkinit-KPkdc`，主体 `krbtgt/IDM.EXAMPLE.COM@IDM.EXAMPLE.COM` |

每张签发的证书里都写着**到哪里查它是否已吊销**（80 端口；数据本身带签名）：

- CRL：`http://ipa-ca.idm.example.com/ipa/crl/MasterCRL.bin`
- OCSP：`http://ipa-ca.idm.example.com/ca/ocsp`

`ipa-ca.idm.example.com` 必须指向每一台 CA 服务器（见 [[freeipa-dns-records_zh#5. 系统记录：SRV、TXT 与 ipa-ca|VI-E-02 DNS 记录]]）。

**默认有效期：**

| 证书 | 有效期 | 续期 |
|---|---|---|
| 给自己签名的 IdM CA | 20 年 | 续期服务器上的 certmonger |
| 服务证书和系统证书 | 大约 2 年 | certmonger，到期前 **28 天** |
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

`/etc/ipa/ca.crt`（权限 0644）是公开的。CA 续期之后，或者 CA 由外部签名时，它里面可能有好几张证书；`openssl x509` 只显示第一张，所以要用 `crl2pkcs7` 这条管道。签名密钥本身从不离开 Dogtag 的 NSS 数据库（以及它上了锁的备份 `/root/cacert.p12`）。

## 4. CA 续期服务器与 CRL 发布者

**恰好一台** CA 服务器是 **CA 续期服务器**，也应该恰好一台发布 **CRL**（已吊销证书的列表）。除非你把它们挪走，这两个角色都属于第一台 CA 服务器。续期服务器必须在运行、并且在复制数据：如果它错过了续期的时间窗口，其他 CA 服务器会一遍遍重装那些快过期的证书，直到它们真的过期，然后 IdM 就停了。

### 4.1 查看和迁移角色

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

`ipa-cacert-manage renew` 和 `ipa-cert-fix` 也会把运行它们的那台服务器变成续期服务器。

CRL 每四小时重新生成一次。要在 CRL 发布者上改这个间隔：停止 `pki-tomcatd@pki-tomcat`，在 `/var/lib/pki/pki-tomcat/conf/ca/CS.cfg` 里设置 `ca.crl.MasterCRL.autoUpdateInterval=60`（分钟），然后再启动它。

### 4.2 让同时承担两个角色的服务器退役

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

移除服务器的通用步骤见[[freeipa-replicas-and-topology_zh|VI-E-04 副本与拓扑]]。

## 5. 建立对 IdM CA 的初始信任

**`ca.crt` 的第一份副本，是整个系统里最需要弄对的那一份。**谁控制了它，谁就控制了之后所有信任它的东西。

**加入域的机器**什么都不用手动做。`ipa-client-install` 写好 `/etc/ipa/ca.crt`，并把 IdM CA 加进系统的信任名单；CA 变了之后，`sudo ipa-certupdate` 会把两者都刷新。不要在这些机器上再手动加第二份。

**没加入域的机器**（管理工作站、设备、构建机）：

```bash
# 1. 通过已认证的渠道复制（主机密钥已核对的 SSH，或虚拟机控制台）
scp alice-adm@ipa01.idm.example.com:/etc/ipa/ca.crt ./freeipa-ca.crt

# 2. 与安装时记录的指纹比对（服务器安装第 5 节）
openssl x509 -in ./freeipa-ca.crt -noout -fingerprint -sha256

# 3. 不改动系统信任库进行测试
curl -sS --cacert ./freeipa-ca.crt -o /dev/null -w '%{http_code}\n' https://ipa01.idm.example.com/ipa/ui/
echo "curl exit code: $?"
```

- 退出码 0 表示 TLS 成功了，不管 HTTP 状态是什么（重定向或 401 也算 TLS 成功，也仍然不等于登录）。证书检查失败时打印 `000`，退出码为 60（见 [[tls-handshake-and-verification_zh#5.3 错误信息及其含义|VI-B-01 TLS 错误]]）。
- 绝不要信任一个刚通过 HTTPS 下载、却没核实过的文件。如果是证书包，要核实整个文件和里面的每一张证书，而不只是第一个指纹。
- 要让一台没加入域的机器整机信任这个 CA，用 `update-ca-trust`（Rocky）或 `update-ca-certificates`（Ubuntu）把它装成受信任的根，步骤见 [[pki-and-x509-certificates_zh#7. 信任库与 CA 服务器|VI-A-04 PKI 第 7 节]]。整机的根会扩大整台机器信任的范围，所以只要够用，就只给那一个应用设置信任（`--cacert`、`REQUESTS_CA_BUNDLE`、Java 信任库）。
- 装上 CA 证书不等于让机器加入域：没有 SSSD、没有 keytab、没有 IdM 用户。那是 [[freeipa-client-enrollment_zh|VI-E-05 客户端注册]]的事。
- **Kubernetes** 通过 ConfigMap 用同一份核实过的文件：见 [[kubernetes-trust-freeipa-ca_zh|VI-F-01 Kubernetes：信任 FreeIPA CA]]。

## 6. 签发证书

**默认规则：**`ipa cert-request` 在 CA `ipa` 上用配置文件 `caIPAserviceCert`。默认的 CA ACL `hosts_services_caIPAserviceCert` 允许每台机器和每个服务申请这个配置文件；用户则需要一条 CA ACL，允许他们使用某个配置文件（第 7 节）。请求里的每个 SAN 都必须属于提出申请的主体或它的其他名字，否则请求会被拒绝。

| 方式 | 密钥在哪里生成 | 续期 | 用在哪里 |
|---|---|---|---|
| certmonger（`ipa-getcert`） | 加入域的机器上 | 自动 | 加入域的机器上的服务 |
| CSR + `ipa cert-request` | 密钥将来所在的地方 | **手动**：自己记着到期时间 | 设备、没加入域的机器、一次性的应用 |
| ACME（第 9 节） | 由 ACME 客户端生成 | 自动（由客户端） | 网页服务器、Kubernetes 里的 cert-manager |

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
| `-C` | 每次签发或重新签发后运行的命令，比如重新加载服务 |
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

在要用密钥的地方生成 CSR；绝不要把服务私钥复制到 IdM 服务器上。换别的配置文件时加 `--profile-id=…`，用子 CA 时加 `--ca=…`。需要自己 IdM 证书的 Kubernetes 应用走的就是这条路：见 [[kubernetes-workload-certificates_zh|VI-F-02 Kubernetes 工作负载证书]]。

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
| 0 | 未指定（默认） | 5 | 不再使用 |
| 1 | 密钥泄露 | 6 | 证书暂停（唯一能撤回的一种） |
| 2 | CA 泄露 | 8 | 从 CRL 中移除 |
| 3 | 转到了另一个组织 | 9 | 权限被收回 |
| 4 | 已被替换 | 10 | 属性机构泄露 |

吊销信息通过 CRL 和 OCSP 发布（第 2 节），所以检查吊销的程序需要能查到 `ipa-ca` 的 DNS，并能访问 80 端口。程序是不是真的拒绝已吊销的证书，取决于它的库和设置；吊销既不能代替检查到期时间，也不能代替密钥泄露后该有的应对。

## 7. 证书配置文件与 CA ACL

**配置文件**（profile）是证书长什么样的模板：能用多久、密钥用途、扩展密钥用途、扩展。**CA ACL** 决定谁能在哪个 CA 上用哪个配置文件。内置的配置文件有 `caIPAserviceCert`（TLS 服务器/客户端）、`IECUserRoles`、`KDCs_PKINIT_Certs` 和 `acmeIPAServerCert`（ACME 用）。

### 7.1 例子：给一组服务做一个 90 天的 TLS 配置文件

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

### 7.2 例子：给用户签发 S/MIME 证书

[[smime-email-encryption_zh|VI-A-06 S/MIME]] 用这种证书给邮件签名和加密。复制一个配置文件，把扩展密钥用途改成电子邮件保护（`policyset.serverCertSet.7.default.params.exKeyUsageOIDs=1.3.6.1.5.5.7.3.4`），以 `smime` 为名导入，再授权给一个组：

```bash
ipa caacl-add smime_acl
ipa caacl-add-user smime_acl --group=smime_users
ipa caacl-add-profile smime_acl --certprofile=smime
ipa cert-request user.csr --principal=alice --profile-id=smime
```

### 7.3 修改或停用配置文件

- 用 `ipa certprofile-mod svc90d --file=svc90d.cfg` 原地更新配置文件。
- `admin`，以及有 *Request Certificate ignoring CA ACLs* 权限的用户，会跳过 CA ACL 检查。
- 要快速停止签发一整类证书，运行 `ipa caacl-disable ACL`，或者停用对应的子 CA。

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

- 让 VPN 服务器**只**信任 `vpn-ca`，而不是整个 IdM CA：子 CA 的意义就在这里。
- 不运行 `ipa-certupdate`，就没有任何东西会续期子 CA 证书；它一过期，它签发的所有东西都会失效。
- 子 CA 的主题名必须唯一。在把密钥放在 HSM 上的 CA 里，子 CA 的密钥也在同一个设备上生成。
- 退役：在它的证书还有效时用 `ipa ca-disable vpn-ca`；等它们全部过期后才用 `ipa ca-del vpn-ca`（删掉它会让吊销检查失效）。`ipa` CA 本身不能停用，也不能删除。

## 9. ACME

IdM 自带一个 ACME 服务（RFC 8555），也就是 Let's Encrypt 用的那套自动系统，所以 certbot、mod_md、cert-manager 和其他 ACME 客户端可以自己拿到证书。它支持 `http-01` 和 `dns-01` 质询，用配置文件 `acmeIPAServerCert` 签发 90 天的证书，并且需要随机序列号（第 10 节）。它装在每台 CA 服务器上，但默认停用。在一台上启用，所有 CA 服务器就都启用了。

```bash
sudo ipa-acme-manage enable
sudo ipa-acme-manage pruning --enable --cron "0 0 1 * *"   # 清理过期证书
sudo ipa-acme-manage status
```

- 目录 URL：`https://ipa-ca.idm.example.com/acme/directory`。请求通过 `ipa-ca` 这个名字分到各台 CA 服务器上。
- 日志：`/var/log/pki/pki-tomcat/acme/`。

```bash
# 在已注册的客户端上（certbot 来自 EPEL）
sudo dnf install certbot
sudo certbot certonly --standalone \
  --server https://ipa-ca.idm.example.com/acme/directory \
  -d web01.idm.example.com --register-unsafely-without-email
```

- 加入域的客户端已经信任 IdM CA。在没加入域的机器上，先让 ACME 客户端指向 CA 文件（对 certbot：在 root 的环境里设置 `REQUESTS_CA_BUNDLE=/etc/ipa/ca.crt`）。
- ACME 把证书发给能证明自己控制着那个 **DNS 名字**的人，而不是看 Kerberos 身份。如果这在你的网络里很要紧，就限制谁能访问 ACME 服务。
- 在 Kubernetes 里，cert-manager 的 ACME 签发者指向同一个目录 URL（[[kubernetes-workload-certificates_zh|VI-F-02 工作负载证书]]）。

## 10. 随机序列号与清理

用 **RSNv3**（FreeIPA 4.13 里新 CA 的默认设置，所以 Rocky 10 上也是）时，序列号是随机的，副本之间不用分号段，过期的证书和请求可以自动清掉。这种清理（pruning）在新的 Rocky 10 服务器上默认开启，过期后保留 30 天。它让 `o=ipaca` 数据库保持小巧，一旦开始签发短期的 ACME 证书，这一点就很重要。RSNv3 只能在创建 CA 时选；已有的 CA 继续按顺序编号。

## 11. CA 证书自身的生命周期

### 11.1 事件及其影响

| 事件 | 操作 | 信任锚是否必须改变？ |
|---|---|---|
| IdM 自己的服务证书快到期了 | certmonger 会续期；留意 `getcert list` | 否 |
| 通过 CSR 签发的证书快到期了 | 重新签发（或改用 certmonger/ACME），放到位，重新加载服务 | 否 |
| IdM CA 证书续期，密钥不变 | `ipa-cacert-manage renew`，然后在所有地方运行 `ipa-certupdate`；更新没加入域的机器上的每一份副本 | **是，要在旧证书到期之前** |
| 新的 CA 密钥或新的根 | 把**新旧**两个根一起分发，把证书迁过去，然后移除旧根 | 是 |
| 某张证书的私钥泄露 | `ipa cert-revoke SERIAL --revocation-reason=1`，换新密钥和新证书，查清原因 | 否 |
| CA 私钥泄露 | 启动应急预案：新建 CA，重新签发一切，在所有地方移除旧根 | 是，而且很紧急 |

“没加入域的机器上的副本”指 Kubernetes ConfigMap（[[kubernetes-trust-freeipa-ca_zh|VI-F-01 Kubernetes 信任]]）、Java 信任库、内置了 CA 的容器镜像，以及没加入域的机器上的浏览器。新 CA 证书要在用它签发任何东西**之前**分发出去，并且在每台服务器都出示新 CA 签发的证书之前，证书包里要一直保留旧的那张。

### 11.2 续期

**给自己签名的 IdM CA（我们的情况）：**续期服务器上的 certmonger 会自动续期。想现在就续期：

```bash
sudo ipa-cacert-manage renew --self-signed     # 在 CA 续期服务器上
```

**由外部签名的 IdM CA：**要你自己续期，而且要在到期前留足时间。同样的命令也能把给自己签名的 CA 变成由外部签名：

```bash
sudo ipa-cacert-manage renew --external-ca                     # 写出 /var/lib/ipa/ca.csr
#   上级为 AD CS 时：加 --external-ca-type=ms-cs [--external-ca-profile=…]
# … 让上级 CA 签署 /var/lib/ipa/ca.csr …
sudo ipa-cacert-manage renew \
  --external-cert-file=/root/ipa-ca-renewed.pem \
  --external-cert-file=/root/parent-ca-chain.pem
```

**由外部签名 → 给自己签名：**`sudo ipa-cacert-manage renew --self-signed`。以前签发的证书仍然有效；只有 CA 证书变了。

**上级 CA 续期了它自己的证书：**把新上级证书链里的每一张证书都装上，**每个文件一张证书**（一个文件里只会读第一张）：

```bash
sudo ipa-cacert-manage install /root/new-intermediate.pem
sudo ipa-cacert-manage install /root/new-root.pem
```

### 11.3 每次 CA 证书变更之后

在每台服务器上运行 `ipa-certupdate`（先从续期服务器开始），然后在每台客户端上运行。它会根据 LDAP 重写 `/etc/ipa/ca.crt`、IdM 的 NSS 数据库和系统的信任名单。然后确认新证书已经列了出来：

```bash
sudo ipa-certupdate
openssl crl2pkcs7 -nocrl -certfile /etc/ipa/ca.crt | openssl pkcs7 -print_certs -noout
```

接着更新 11.1 里列出的、没加入域的机器上的副本。

## 12. 为 Web UI 和 LDAP 使用第三方证书

当网页界面或 LDAP 必须出示公共 CA 或公司 CA 的证书时，用这一节。要一台一台服务器地做，因为每台服务器有自己的 HTTP 和 LDAP 密钥，而且至少还要有另一台服务器的证书仍然有效（命令要通过 TLS 和它通信）。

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

certmonger 不会续期外部证书。把它们的到期日加进你的监控；`ipa-healthcheck` 会提前 28 天警告。

## 13. 证书过期后的恢复

症状：IdM 启动不了，`pki-tomcatd` 失败，网页界面报错，`getcert list` 显示 `CA_UNREACHABLE` 或者已经过去的日期。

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

有好几台 CA 服务器坏了时：先确认 LDAP 复制正常，在一台 CA 服务器上运行 `ipa-cert-fix`，在其他服务器上用 `getcert resubmit` 开始续期共用的证书，然后才在那些服务器上运行 `ipa-cert-fix`。在一台不是续期服务器的 CA 服务器上运行 `ipa-cert-fix`，会让它变成续期服务器。

**IdM CA 证书本身过期了**（最糟的情况）：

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

预防比事后用 `ipa-cert-fix` 修复更好。要监控这些：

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

如果证书在 N 秒之后仍然有效，`-checkend N` 返回 0。同时让续期服务器保持健康、正常复制数据（第 4 节）。健康检查定时器和告警的设置见[[freeipa-operations_zh|VI-E-10 运维]]。

## 15. KRA 与保险库

密钥恢复机构（Key Recovery Authority，KRA）存放机密（“保险库”），用 CA 的密钥锁起来，就像银行的保险箱。

```bash
sudo ipa-kra-install                       # 在一台 CA 服务器上；会询问 Directory Manager 密码
ipa vault-add db-secret --type=standard
ipa vault-archive db-secret --in=db-password.txt
ipa vault-retrieve db-secret --out=db-password.txt
ipa vault-add-member db-secret --users=bob
```

至少在两台服务器上装 KRA，并把一台 KRA 服务器放进快照和备份：一旦失去最后一台 KRA，存储密钥和所有保险库也会一起丢失。

## 16. 参考资料

- Red Hat Enterprise Linux 10 文档，*Managing certificates in IdM*（配置文件、CA ACL、子 CA、续期服务器、CRL、外部 CA、`ipa-cert-fix`、certmonger、ACME）：[docs.redhat.com，RHEL 10](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10)。
- FreeIPA：[Certmonger](https://www.freeipa.org/page/Certmonger)、[ACME 设计](https://www.freeipa.org/page/V4/ACME)。
- IETF：[RFC 5280](https://www.rfc-editor.org/rfc/rfc5280)（证书与 CRL）、[RFC 8555](https://www.rfc-editor.org/rfc/rfc8555)（ACME）。
- 手册页：`ipa-cacert-manage(1)`、`ipa-cert-fix(1)`、`ipa-certupdate(1)`、`ipa-acme-manage(1)`、`ipa-crlgen-manage(1)`、`ipa-server-certinstall(1)`、`getcert(1)`。
