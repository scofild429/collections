---
title: "VI.E.03 在 Rocky Linux 10 上安装 FreeIPA 服务器"
unlisted: true
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_server_installation_zh
---

[[freeipa-server-installation_en|VI.E.03 English]] · [[security/access/freeipa/index|VI.E.00 FreeIPA]] · [[identity-and-pki-overview_zh|VI.A.01 身份与 PKI 总览]]

本篇安装我们域中的**第一台** IdM 服务器：外部 DNS，集成的自签名根 CA。内容包括准备 Rocky Linux 10 虚拟机、开放防火墙、用[[freeipa-overview-and-planning_zh#5. 参数表：设置与密码|VI.E.01 参数表]]中的值运行安装程序、验证结果，以及第一天的设置。第 8 节介绍其他安装场景（集成 DNS、外部签名的 CA、无 CA、HSM、加密 DNS）。发布安装程序生成的 DNS 记录见 [[freeipa-dns-records_zh|VI.E.02 DNS 记录]]；更多服务器见[[freeipa-replicas-and-topology_zh|VI.E.04 副本与拓扑]]。

![VI.E.09 FreeIPA CA 到 Kubernetes 的工作流程（A3，英文）。左侧 A 区的阶段 0–3 对应本篇：选择 CA 模型、准备虚拟机、安装、验证](freeipa_ca_kubernetes_workflow_a3.svg)

## 1. 准备 Rocky Linux 10 虚拟机

在**干净**的系统上安装 IdM：不能已有 DNS、Kerberos、Apache 或 Directory Server 配置。安装程序会覆盖系统文件，并把原文件保存在 `/var/lib/ipa/sysrestore/` 中，供卸载时恢复。每台 IdM 服务器都按本节操作，使用各自的名称和地址；示例为 `ipa01`。

**Proxmox：** CPU 类型 `host`（或 `x86-64-v3`），2 个以上 vCPU，8 GB 内存并关闭 ballooning，VirtIO 磁盘和网卡，静态 IP。使用 cloud-init 模板时设置 `preserve_hostname: true` 和 `manage_etc_hosts: false`，避免 cloud-init 改写主机名。

### 1.1 网络、主机名与 `/etc/hosts`

```bash
# 在 ipa01 上，以有 sudo 权限的管理员执行
cat /etc/rocky-release                                   # Rocky Linux release 10.x
nmcli -t -f NAME,DEVICE connection show                  # 连接名，例如 ens18
sudo nmcli connection modify ens18 \
  ipv4.method manual ipv4.addresses 192.168.1.50/24 ipv4.gateway 192.168.1.1 \
  ipv4.dns "192.168.1.10 192.168.1.11" ipv4.dns-search idm.example.com
sudo nmcli connection up ens18
sudo hostnamectl set-hostname ipa01.idm.example.com
echo '192.168.1.50 ipa01.idm.example.com ipa01' | sudo tee -a /etc/hosts
sudo dnf -y update && sudo reboot                        # 安装 IdM 之前先完成内核更新
```

`/etc/hosts` 要么不包含本机条目，要么写成下面的样子：先是 localhost 行，然后是真实地址，FQDN 写在短名**之前**，且 FQDN 绝不出现在 `127.x` 或 `::1` 行上。

```text
127.0.0.1     localhost localhost.localdomain localhost4 localhost4.localdomain4
::1           localhost localhost.localdomain localhost6 localhost6.localdomain6
192.168.1.50  ipa01.idm.example.com ipa01
```

### 1.2 操作系统检查清单

A 和 PTR 记录生效后执行（见 [[freeipa-dns-records_zh#3. 主机记录：A 与 PTR|VI.E.02 DNS 记录]]）：

```bash
hostname                                  # ipa01.idm.example.com（绝不能是 localhost）
hostname -f                               # ipa01.idm.example.com
getent ahosts ipa01.idm.example.com       # 只有 192.168.1.50，没有 127.x（会包含 /etc/hosts）
dig +short ipa01.idm.example.com A        # 192.168.1.50   （DNS 本身：客户端看到的结果）
dig +short -x 192.168.1.50                # ipa01.idm.example.com.  （恰好一个名字）
sysctl net.ipv6.conf.all.disable_ipv6     # 0：IPv6 协议栈必须启用
grep -o 'ipv6.disable=1' /proc/cmdline    # 不应有任何输出
getenforce                                # Enforcing（保持开启）
update-crypto-policies --show             # DEFAULT（IdM 不支持 FUTURE）
cat /proc/sys/crypto/fips_enabled         # 只有计划 FIPS 部署时才为 1
umask                                     # 安装时为 0022
systemctl is-active fapolicyd             # 若为 active，确认它不会拦截 Java/Tomcat
chronyc tracking                          # "Leap status : Normal"，偏差很小
timedatectl                               # "System clock synchronized: yes"
```

每一项的原因：

- **要查 DNS，而不只是 `/etc/hosts`。** 仅靠 `/etc/hosts`，`getent` 也能成功，但客户端（以及 Pod）只看 DNS，所以要用 `dig` 直接查询 DNS。正向和反向必须一致，每个地址恰好一条 PTR。
- **IPv6** 不必在网络上配置，但内核必须启用它，否则 CLDAP 插件无法启动。
- **umask** 不是 0022 时会出现警告，继续安装会导致部分功能损坏（例如无法从这台服务器安装副本）。在执行安装的 shell 中运行 `umask 0022`。
- **时间：** Kerberos 拒绝与 KDC 相差超过 5 分钟的时钟，时钟错误也会导致证书检查失败。安装程序会配置 chronyd（见第 3 节）；IdM 服务器只作为 NTP 客户端。
- **FIPS** 必须在安装前决定（安装操作系统时加 `fips=1`）。在 FIPS 模式下 IdM 只使用 AES-SHA2 类 Kerberos 加密类型，且 RADIUS 认证不符合 FIPS。

### 1.3 软件包

| 部署类型 | 命令 |
|---|---|
| 不带集成 DNS 的服务器（我们的情况） | `sudo dnf install ipa-server` |
| 带集成 DNS 的服务器 | `sudo dnf install ipa-server ipa-server-dns` |
| 将建立 AD 信任的服务器 | 另加 `ipa-server-trust-ad samba-client` |
| 加密 DNS（DoT） | 另加 `ipa-server-encrypted-dns ipa-client-encrypted-dns` |
| 健康检查（建议每台都装） | 另加 `ipa-healthcheck` |

```bash
sudo dnf -y install ipa-server ipa-healthcheck bind-utils
rpm -q ipa-server 389-ds-base
ipa-server-install --help | less        # 查看所装版本的全部选项
```

`ca-certificates` 是信任库，不是 CA：安装它不会产生任何证书颁发机构（见[[pki-and-x509-certificates_zh#7. 信任库与 CA 服务器|VI.A.04 信任库与 CA 服务器]]）。

## 2. 防火墙

### 2.1 端口

| 端口 | 服务 | 谁来连接 |
|---|---|---|
| 443/tcp | HTTPS：Web UI、JSON-RPC API（`ipa` 命令行）、注册、certmonger、副本安装 | 管理员、客户端、其他服务器 |
| 80/tcp | 仅 OCSP 和 CRL（已签名的数据）；其他请求都重定向到 443 | 任何检查证书吊销状态的程序 |
| 389/tcp | 使用 StartTLS 或 GSSAPI 加密的 LDAP | SSSD、应用、复制 |
| 636/tcp | LDAPS | 应用（JupyterHub、Keycloak）、LDAP 工具 |
| 88/tcp+udp | Kerberos KDC | 客户端、服务器 |
| 464/tcp+udp | Kerberos 改密 | 客户端 |
| 53/tcp+udp | DNS | 仅集成 DNS 时（不是我们的情况） |
| 853/tcp | DNS over TLS | 仅加密 DNS 时 |
| 8080、8443/tcp | Dogtag 内部端口（pki-tomcat） | 保持**关闭** |
| 749/tcp | 远程 kadmin | 保持关闭 |

所有 IdM 服务器之间必须能互相访问上述全部端口。客户端只需要**出站**访问；注册客户端不会打开任何入站端口。firewalld 服务 `freeipa-4` 包含 `http https kerberos kpasswd ldap ldaps`。**`ipa-server-install` 不会自己开放防火墙。**

### 2.2 只向已知网络开放端口（每台 IdM 服务器）

把服务加入一个没有绑定接口或来源的区域不会产生任何效果，所以先找出活动区域。然后把受信任网络绑定到一个专用的**来源区域**，并在其中允许 IdM：

```bash
sudo firewall-cmd --get-active-zones                                       # 接口所在区域，通常是 public
sudo firewall-cmd --info-service=freeipa-4                                 # http https kerberos kpasswd ldap ldaps
sudo firewall-cmd --permanent --new-zone=idm
sudo firewall-cmd --permanent --zone=idm --add-source=192.168.1.0/24       # 服务器、Kubernetes 节点、工作站
sudo firewall-cmd --permanent --zone=idm --add-source=10.8.0.0/24          # 管理 VPN
sudo firewall-cmd --permanent --zone=idm --add-service=freeipa-4
sudo firewall-cmd --permanent --zone=idm --add-service=ssh                 # 来源区域不会回退到接口区域
sudo firewall-cmd --reload
sudo firewall-cmd --zone=idm --list-all
```

更简单的做法是向所有能到达该接口的人开放 IdM：`sudo firewall-cmd --permanent --zone=public --add-service=freeipa-4 && sudo firewall-cmd --reload`。

- **Pod：** Pod 流量离开集群时通常被源地址转换为节点 IP（取决于 CNI），因此应放行**节点**网络，而不是 Pod CIDR（见[[kubernetes-trust-freeipa-ca_zh#6. 从 Pod 到 FreeIPA 的网络路径|VI.F.01 从 Pod 出发的网络路径]]）。
- **运行中的服务器：** 重新加载 firewalld 可能短暂中断连接。生产服务器上先做运行时修改，再执行 `sudo firewall-cmd --runtime-to-permanent`。

### 2.3 从客户端检查

```bash
for p in 80 443 389 636 88 464; do
  timeout 2 bash -c "</dev/tcp/ipa01.idm.example.com/$p" && echo "$p open" || echo "$p CLOSED"
done
sudo nmap -sU -p 88,464 ipa01.idm.example.com      # UDP（或直接用 kinit 测试）
```

安装副本时，`ipa-replica-conncheck` 会双向测试服务器之间的端口。

## 3. 安装第一台服务器

前提：第 1 节已完成，`ipa01` 的 A 和 PTR 已发布，防火墙已开放，密钥已生成（见[[freeipa-overview-and-planning_zh#5.2 管理账户与密码|VI.E.01 参数表 5.2]]）。

```bash
# 在 ipa01 上
umask 0022
sudo ipa-server-install \
  --hostname=ipa01.idm.example.com \
  --ip-address=192.168.1.50 \
  --domain=idm.example.com \
  --realm=IDM.EXAMPLE.COM \
  --ca-subject="CN=IDM.EXAMPLE.COM Root CA,O=IDM.EXAMPLE.COM" \
  --subject-base="O=IDM.EXAMPLE.COM" \
  --ca-signing-algorithm=SHA256withRSA \
  --ntp-server=ntp1.example.com \
  --ntp-server=ntp2.example.com \
  --idstart=1000000 \
  --idmax=1199999 \
  --no-hbac-allow \
  --mkhomedir
```

| 参数 | 含义 |
|---|---|
| `--hostname` | 本服务器的 FQDN；必须与正向和反向 DNS 一致。之后不能修改 |
| `--ip-address` | 已配置在网卡上；必须与 A/PTR 记录一致 |
| `--domain` / `--realm` | IdM DNS 域（小写）和 Kerberos 领域（大写）。之后不能修改 |
| `--ca-subject`、`--subject-base`、`--ca-signing-algorithm` | 根 CA 的名称、所有签发证书主题的后缀，以及 CA 签名算法。对这个 CA 是固定的 |
| `--ntp-server` | chrony 时间源（可重复该选项）。池用 `--ntp-pool=…`；只有时间由其他方式管理时才用 `-N`/`--no-ntp`。不给任何 NTP 选项时，安装程序会查找 `_ntp._udp` SRV 记录 |
| `--idstart` / `--idmax` | 第一个 UID/GID 范围 |
| `--no-hbac-allow` | 不创建 `allow_all` 规则：在规则允许之前拒绝所有访问（见第 6 节） |
| `--mkhomedir` | 在服务器本机上首次登录时创建主目录 |
| （无 `--setup-dns`） | 不安装集成 BIND；DNS 保持外部 |
| （无 `--external-ca`，无 `--*-cert-file`） | 集成的自签名根 CA |

对提示的回答：

```text
Do you want to configure integrated DNS (BIND)? [no]: no        <- DNS 保持外部
Directory Manager password:                                     <- 参数表第 1 行（8-63 个字符），输入两次
IPA admin password:                                             <- 参数表第 2 行，输入两次
（所有取值的汇总）
Continue to configure the system with these values? [no]: yes
```

交互模式可以让两个密码不进入 shell 历史和进程列表。安装需要 10–20 分钟，日志写入 `/var/log/ipaserver-install.log`，结尾显示：

```text
Please add records in this file to your DNS system: /tmp/ipa.system.records.XXXXXXXX.db
```

**这些记录发布之前，安装并没有完成**（见 [[freeipa-dns-records_zh#5. 系统记录：SRV、TXT 与 ipa-ca|VI.E.02 DNS 记录]]）。

内部发生了什么：

1. 为领域 `IDM.EXAMPLE.COM` 配置 389 Directory Server（LDAP）和 Kerberos KDC。
2. **Dogtag 在其 NSS 数据库中生成 CA 密钥对。** 它是一切所依赖的那个秘密：从不以散落文件的形式导出，也从不复制到 Kubernetes。
3. Dogtag 自签名 CA 证书，发布为 `/etc/ipa/ca.crt`。
4. CA 为 FreeIPA 自身签发所需证书：Apache HTTPS、LDAP、KDC PKINIT、Dogtag 子系统证书和 RA 代理证书。certmonger 跟踪并续期它们。无需手工用 `openssl` 生成根证书。
5. 由于 DNS 在外部，安装程序把 SRV/TXT/`ipa-ca` 记录写入文件，而不是直接发布。

## 4. 安装程序创建了什么

| 项目 | 位置 / 名称 |
|---|---|
| CA 证书（公开） | `/etc/ipa/ca.crt`（权限 0644）；同时加入系统信任库 |
| CA 私钥 | Dogtag NSS 数据库 `/etc/pki/pki-tomcat/alias/`；备份副本 `/root/cacert.p12`，用 Directory Manager 密码加密 |
| 服务器自身的 IdM 客户端配置 | `/etc/ipa/default.conf`、`/etc/krb5.conf`、`/etc/sssd/sssd.conf` |
| Directory Server 实例 | `/etc/dirsrv/slapd-IDM-EXAMPLE-COM/`（配置、NSS 数据库），`/var/lib/dirsrv/slapd-IDM-EXAMPLE-COM/`（数据） |
| Dogtag 实例 | `/var/lib/pki/pki-tomcat/`、`/etc/pki/pki-tomcat/` |
| RA 代理证书（IdM 框架 → CA） | `/var/lib/ipa/ra-agent.pem` |
| Web 服务器证书 | `/var/lib/ipa/certs/httpd.crt` |
| KDC 证书 | `/var/kerberos/krb5kdc/kdc.crt` |
| 原始系统文件 | `/var/lib/ipa/sysrestore/` |
| 用户和组 | `admin`；组 `admins`、`ipausers`、`editors`、`trust admins` |
| 策略 | HBAC 规则 `allow_systemd-user`（以及 `allow_all`，除非使用 `--no-hbac-allow`）；全局密码策略；CA ACL `hosts_services_caIPAserviceCert` |
| 特殊角色 | `ipa01` 是 **CA 续期服务器**和 **CRL 发布者** |

根证书是自签名的 `CN=IDM.EXAMPLE.COM Root CA,O=IDM.EXAMPLE.COM`，RSA 3072，SHA256withRSA，有效期 20 年。它签发的服务器证书有效期约两年，由 certmonger 在到期前 28 天续期。关于 CA 的全部内容见[[freeipa-certificate-authority_zh|VI.E.08 证书颁发机构]]。

## 5. 验证

```bash
kinit admin
klist                                                   # krbtgt/IDM.EXAMPLE.COM@IDM.EXAMPLE.COM
ipa ping                                                # 框架可以访问
sudo ipactl status                                      # 所有服务均为 RUNNING
ipa server-role-find --status=enabled                   # ipa01 上的 CA server 角色
ipa config-show | grep -i 'renewal'                     # IPA CA renewal master: ipa01.idm.example.com
sudo getcert list | grep -E 'status:|subject:|expires:' # 每个请求都处于 MONITORING
openssl x509 -in /etc/ipa/ca.crt -noout -subject -issuer -dates -fingerprint -sha256
curl -sS --cacert /etc/ipa/ca.crt -o /dev/null -w '%{http_code}\n' https://ipa01.idm.example.com/ipa/ui/   # 200
sudo ipa-healthcheck --failures-only --output-type human   # DNS 记录发布后应无报错
```

CA 证书的 subject 和 issuer 必须相同（自签名根），并带有 `CA:TRUE` 和 `Certificate Sign, CRL Sign`。记录它的指纹；指纹是公开的，任何人都可以用它核对自己手中的副本：

```text
根 CA SHA-256 指纹：<AA:BB:CC:...>   （来自 openssl x509 ... -fingerprint -sha256）
```

对 Web UI 端点更严格的 TLS 测试（名称和证书链）见 [[tls-handshake-and-verification_zh#5.1 openssl s_client|VI.B.01 TLS：openssl s_client]]。

## 6. 第一天的设置

在任意一台服务器上执行一次；它们会复制到所有服务器。

```bash
kinit admin

# 1. 先设置密码策略：到期日期在设置密码时计算
ipa pwpolicy-mod --minlength=12 --minclasses=3 --history=5 --maxlife=365 \
  --maxfail=6 --failinterval=60 --lockouttime=600

# 2. 一个具名管理员；"admin" 留作应急（长密码离线保存）
ipa user-add alice-adm --first=Alice --last=Admin --password
ipa group-add-member admins --users=alice-adm

# 3. HBAC：安装时用了 --no-hbac-allow，所以要显式允许管理员
ipa hbacrule-add allow_admins --hostcat=all --servicecat=all --desc="Admins may log in everywhere"
ipa hbacrule-add-user allow_admins --groups=admins
ipa hbactest --user=alice-adm --host=ipa01.idm.example.com --service=sshd   # Access granted: True

# 4. 管理员在每台已注册主机上的 sudo
ipa sudorule-add admins_all --hostcat=all --cmdcat=all --runasusercat=all --runasgroupcat=all
ipa sudorule-add-user admins_all --groups=admins
```

并在**每台**服务器上执行：`sudo systemctl enable --now ipa-healthcheck.timer`（每天 04:00 运行，结果在 `/var/log/ipa/healthcheck/`）。

> [!tip] 一个选项的多个值
> `ipa` 命令不会按逗号拆分：`--users=alice,bob` 会查找名为 "alice,bob" 的用户。请重复该选项（`--users=alice --users=bob`），或让 bash 展开花括号（`--users={alice,bob}`）。

进一步的加固各有专门的笔记：在没有旧客户端需要时限制匿名 LDAP（见 [[freeipa-ldap-and-kerberos_zh|VI.E.07 LDAP]]），要求管理员使用双因素认证（见[[freeipa-users-groups-and-policy_zh|VI.E.06 访问策略]]），并在系统投入用户使用**之前**添加带 CA 角色的副本和备份（见[[freeipa-replicas-and-topology_zh|VI.E.04 副本]]、[[freeipa-operations_zh|VI.E.10 备份]]）。

## 7. 安装失败时

```bash
sudo less /var/log/ipaserver-install.log             # 搜索第一个 "ERROR" 或 "CRITICAL"
sudo ls /var/log/pki/                                # CA 失败时查看 pki-ca-spawn.*.log
sudo less /var/log/pki/pki-tomcat/ca/debug.*.log
```

失败的安装会留下文件，下次尝试时报告 `IPA server is already configured on this system`。先清理，修正原因后重试：

```bash
sudo ipa-server-install --uninstall
```

如果多次尝试都失败，就重装操作系统：失败的安装可能以卸载无法还原的方式修改了系统文件。常见根因（主机名解析为 `127.x`、IPv6 被禁用、umask 错误、代理变量）见[[freeipa-operations_zh#8. 故障排查|VI.E.10 运维：故障排查]]。

## 8. 其他安装场景

我们的域使用外部 DNS 和自签名根 CA。以下备选方案供参考：

| 场景 | 关键选项 | 适用情况 |
|---|---|---|
| 集成 DNS + 集成 CA | `--setup-dns --forwarder=… --auto-reverse` | 你拥有一个委派给 IdM 的子域 |
| 无人值守安装 | `--unattended --ds-password --admin-password …` | 自动化；更推荐使用密码经 vault 加密的 Ansible |
| 由外部 CA 签名的集成 CA | `--external-ca`（运行两次） | 必须以组织的 PKI 为根 |
| 无 CA | `--http-cert-file --dirsrv-cert-file --ca-cert-file --no-pkinit` | 证书来自别处；IdM 无法签发证书 |
| CA 密钥放在 HSM 上 | `--token-name --token-library-path` | 需要硬件保护 CA 密钥 |
| 加密 DNS | `--setup-dns --dns-over-tls …` | 集成 DNS 并使用 DNS over TLS |

### 8.1 集成 DNS

```bash
sudo dnf -y install ipa-server ipa-server-dns ipa-healthcheck
sudo firewall-cmd --permanent --add-service={freeipa-4,dns} && sudo firewall-cmd --reload
umask 0022
sudo ipa-server-install --setup-dns --forwarder=192.168.1.10 --auto-reverse
```

交互提示依次为：

```text
Do you want to configure integrated DNS (BIND)? [no]: yes
Server host name [ipa01.idm.example.com]:
Please confirm the domain name [idm.example.com]:
Please provide a realm name [IDM.EXAMPLE.COM]:
Directory Manager password:            <- LDAP 超级用户（cn=Directory Manager）
IPA admin password:                    <- IdM 的 "admin" 账户
Do you want to configure DNS forwarders? [yes]:
Do you want to search for missing reverse zones? [yes]:
Do you want to create reverse zone for IP 192.168.1.50 [yes]:
NetBIOS domain name [IDM]:
Do you want to configure chrony with NTP server or pool address? [no]:
Continue to configure the system with these values? [no]: yes
```

之后在父区域中委派该区域并发布 NTP 时间源；这两项以及转发器检查和 DNSSEC 选项见 [[freeipa-dns-records_zh#9. 集成 DNS|VI.E.02 DNS 记录：集成 DNS]]。

与 DNS 相关的安装选项：`--forwarder` / `--auto-forwarders` / `--no-forwarders`，`--forward-policy=only`（绝不回退到根服务器），`--reverse-zone` / `--auto-reverse` / `--no-reverse`，`--zonemgr`，`--allow-zone-overlap`（该区域已在别处解析，例如迁移期间），`--no-dnssec-validation`（转发器不支持 DNSSEC），`--no-dns-sshfp`。

### 8.2 无人值守安装

最少的非交互选项是 `--realm`、`--ds-password`、`--admin-password` 和 `--unattended`。安装程序运行期间，命令行中的密码在进程列表里可见，因此只应在全新的、只有一位管理员的虚拟机上这样做，或者使用密码经 vault 加密的 Ansible 角色（见[[freeipa-operations_zh#7. 用 Ansible 自动化|VI.E.10 自动化]]）。

```bash
umask 0022
read -rsp 'Directory Manager password: ' DM_PW; echo
read -rsp 'admin password: ' ADMIN_PW; echo
sudo ipa-server-install --unattended \
  --hostname=ipa01.idm.example.com --domain=idm.example.com --realm=IDM.EXAMPLE.COM \
  --ds-password="$DM_PW" --admin-password="$ADMIN_PW" \
  --ntp-server=ntp1.example.com --mkhomedir
unset DM_PW ADMIN_PW
```

### 8.3 由外部 CA 签名的集成 CA

IdM CA 成为**下级 CA**，仍然持有自己的密钥并签发所有 IdM 证书。它的证书必须在到期前由你手工找上级 CA 续期（见[[freeipa-certificate-authority_zh#11. CA 证书自身的生命周期|VI.E.08 CA 生命周期]]）。

```bash
# 第 1 步：生成 CSR
sudo ipa-server-install --external-ca
#   上级为 Microsoft AD CS 时：
#   sudo ipa-server-install --external-ca --external-ca-type=ms-cs [--external-ca-profile=SubCA-template-name]
```

安装程序写出 **`/root/ipa.csr`** 后停止。让上级 CA 用下级 CA 配置文件（`CA:TRUE`，密钥用途 `keyCertSign, cRLSign`）签名，取回签发的证书**以及上级 CA 的完整证书链**（PEM 格式），然后用 `--external-cert-file` 继续安装，每个文件重复一次该选项：

```bash
# 第 2 步：用已签名的 IdM CA 证书和上级证书链继续
sudo ipa-server-install \
  --external-cert-file=/root/ipa-ca-signed.pem \
  --external-cert-file=/root/parent-ca-chain.pem
```

绝不要把上级 CA 的私钥交给 IdM。如果第 1 步失败并报告 `CRITICAL failed to configure ca instance … pkispawn … returned non-zero exit status 1`，通常是 `*_proxy` 环境变量导致的：

```bash
for i in ftp http https; do unset ${i}_proxy; done
sudo pkidestroy -s CA -i pki-tomcat
sudo rm -rf /var/log/pki/pki-tomcat /etc/sysconfig/pki-tomcat /etc/sysconfig/pki/tomcat/pki-tomcat \
            /var/lib/pki/pki-tomcat /etc/pki/pki-tomcat /root/ipa.csr
sudo ipa-server-install --uninstall
# 然后用 --external-ca 重新开始
```

### 8.4 无 CA 安装

不安装 Dogtag。你从其他 CA 提供 HTTP 和 LDAP 服务器证书（以及可选的 KDC PKINIT 证书），并且**自己负责续期**：certmonger 不跟踪它们，IdM 也无法为主机或工作负载签发证书。**没有** `--no-ca` 选项；这种模式由证书选项决定：

| 你必须提供 | 选项 |
|---|---|
| LDAP 服务器证书和私钥 | `--dirsrv-cert-file`（可重复）、`--dirsrv-pin` |
| Apache 服务器证书和私钥 | `--http-cert-file`（可重复）、`--http-pin` |
| 签发者的 CA 证书链（如果上述文件中没有） | `--ca-cert-file` |
| KDC PKINIT 证书，**或**不使用 PKINIT | `--pkinit-cert-file` + `--pkinit-pin`，**或** `--no-pkinit`（两者都没有时安装被拒绝） |

接受的格式：PEM（可以拼接多个对象）、DER、PKCS#7 证书链、PKCS#8 私钥、PKCS#12。证书必须能链接到真正的 CA；自签名的服务器证书会被拒绝。

```bash
sudo ipa-server-install \
  --hostname=ipa01.idm.example.com --domain=idm.example.com --realm=IDM.EXAMPLE.COM \
  --http-cert-file=/root/ipa01-http.p12 \
  --dirsrv-cert-file=/root/ipa01-ldap.p12 \
  --ca-cert-file=/root/org-ca-chain.pem \
  --no-pkinit
#   省略 --http-pin/--dirsrv-pin 时，安装程序会提示输入 PKCS#12 的 PIN。
```

HTTP 证书需要 SAN `DNS:ipa01.idm.example.com`。之后仍可用 `ipa-ca-install` 添加 IdM CA（随后在每台主机上运行 `ipa-certupdate`）。

### 8.5 CA 密钥放在硬件安全模块上

文档列出的 HSM 有 **nCipher nShield Connect XC** 和 **Thales Luna Network HSM 7**。先安装并配置厂商客户端：

```bash
sudo ipa-server-install -r IDM.EXAMPLE.COM -N \
  --random-serial-numbers \
  --token-name=HSM-TOKEN \
  --token-library-path=/opt/nfast/toolkits/pkcs11/libcknfast.so
#   会提示输入密码和令牌密码；加 --setup-kra 可把 KRA 密钥也放到 HSM 上
sudo certutil -L -d /etc/pki/pki-tomcat/alias -h HSM-TOKEN    # 列出的密钥带有令牌前缀
```

副本通过 HSM 的网络访问同一组密钥。卸载 IdM **不会**清除 HSM 上的密钥，已有的 CA 也不能迁移到 HSM 上。

### 8.6 加密 DNS（DNS over TLS）

使用集成 DNS 时，服务器上的 BIND 可以接收 DNS over TLS，客户端上由 `unbound` 充当本地缓存解析器。

| 策略 | 行为 |
|---|---|
| `--dns-policy=relaxed`（默认） | 可用时使用 DoT，否则回退到普通 DNS；客户端和副本会自动发现 DoT 服务器 |
| `--dns-policy=enforced` | 只用 DoT。客户端和副本在安装**之前**就必须信任服务器的 DoT 证书 |

```bash
sudo dnf install ipa-server ipa-server-dns ipa-server-encrypted-dns ipa-client-encrypted-dns
sudo firewall-cmd --permanent --add-service=dns-over-tls && sudo firewall-cmd --reload
sudo ipa-server-install --setup-dns --dns-over-tls \
  --dot-forwarder="192.168.1.10#dns.example.com" \
  --auto-reverse --domain=idm.example.com --realm=IDM.EXAMPLE.COM --hostname=ipa01.idm.example.com
# 已有 DNS 服务器时：sudo ipa-dns-install --dns-over-tls --dot-forwarder=…
```

不提供 `--dns-over-tls-cert`/`--dns-over-tls-key` 时，由 IdM CA 签发 DoT 证书。调试用 `unbound-control verbosity 3` 和 `journalctl -u unbound -f`。

### 8.7 其他安装选项

| 选项 | 用途 |
|---|---|
| `--setup-kra` | 立即安装密钥恢复机构（保险库） |
| `--setup-adtrust`、`--netbios-name`、`--rid-base`、`--secondary-rid-base`、`--enable-compat` | 为 Active Directory 信任做准备 |
| `--subid` | 以 SSSD 作为从属 ID 的来源（无 root 的 Podman） |
| `--no-ssh`、`--no-sshd`、`--ssh-trust-dns` | 改变 OpenSSH 集成（默认行为，即 GSSAPI 和来自 IdM 的 SSH 密钥，正是我们需要的） |
| `--no-ui-redirect` | 不把 `/` 重定向到 Web UI |
| `--pki-config-override=file.ini`、`--dirsrv-config-file=file.ldif` | 安装时自定义 Dogtag / 389-ds 设置 |
| `--no-host-dns`、`--skip-mem-check` | 跳过主机名 DNS 检查 / 内存检查（应当修好 DNS 和内存） |
| `-P`、`--master-password` | Kerberos 主密码：已弃用，自动生成 |
| `--ignore-topology-disconnect`、`--ignore-last-of-role` | 卸载时的安全检查覆盖：仅限紧急情况 |
| `-d` | 调试日志 |
