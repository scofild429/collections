---
title: "VI-E-03 安装 FreeIPA 服务器"
unlisted: true
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_server_installation_zh
---

[[freeipa-server-installation_en|VI-E-03 English]] · [[security/freeipa/index|VI-E FreeIPA]] · [[identity-and-pki-overview_zh|VI-A-01 身份与 PKI 总览]]

这一篇讲怎样安装我们域里的**第一台** IdM 服务器。它用一台独立的 DNS 服务器，CA 则是 IdM 自己集成的、给自己签名的根 CA。步骤包括准备 Rocky Linux 10 虚拟机、打开防火墙、用[[freeipa-overview-and-planning_zh#5. 参数表：设置与密码|VI-E-01 参数表]]里的值运行安装程序、检查结果，以及第一天的设置。

第 8 节讲其他安装方式（集成 DNS、由外部 CA 签名的 CA、没有 CA、密钥放在 HSM 上、加密 DNS）。发布安装程序生成的 DNS 记录见 [[freeipa-dns-records_zh|VI-E-02 DNS 记录]]；更多服务器见[[freeipa-replicas-and-topology_zh|VI-E-04 副本与拓扑]]。

![VI-E-09 FreeIPA CA 到 Kubernetes 的工作流程（A3，英文）。左侧 A 区的阶段 0–3 对应本篇：选择 CA 模型、准备虚拟机、安装、验证](freeipa_ca_kubernetes_workflow_a3.svg)

## 1. 准备 Rocky Linux 10 虚拟机

在一个**全新**的系统上装 IdM：不能已经有 DNS、Kerberos、Apache 或 Directory Server 的设置。安装程序会覆盖系统文件，并把原文件保存在 `/var/lib/ipa/sysrestore/` 里，供卸载时还原。每台 IdM 服务器都按这一节做一遍，用各自的名字和地址；例子是 `ipa01`。

**Proxmox：**CPU 类型 `host`（或 `x86-64-v3`），2 个以上 vCPU，8 GB 内存并关掉 ballooning，VirtIO 磁盘和网卡，固定 IP。用 cloud-init 模板时设置 `preserve_hostname: true` 和 `manage_etc_hosts: false`，这样 cloud-init 就不会改写主机名。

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

`/etc/hosts` 要么没有本机的条目，要么写成下面这样：先是 localhost 行，然后是真实地址，完整名字写在短名**前面**，并且完整名字绝不出现在 `127.x` 或 `::1` 行上。

```text
127.0.0.1     localhost localhost.localdomain localhost4 localhost4.localdomain4
::1           localhost localhost.localdomain localhost6 localhost6.localdomain6
192.168.1.50  ipa01.idm.example.com ipa01
```

### 1.2 操作系统检查清单

等 A 和 PTR 记录都发布之后再执行（见 [[freeipa-dns-records_zh#3. 主机记录：A 与 PTR|VI-E-02 DNS 记录]]）：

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

每一项为什么重要：

- **要查 DNS，不只是 `/etc/hosts`。**只靠 `/etc/hosts`，`getent` 也能成功，但客户端（以及 Pod）只看 DNS，所以要用 `dig` 直接问 DNS。从名字查地址和从地址查名字必须一致，每个地址恰好一条 PTR。
- **IPv6** 不用在网络上配置，但内核里必须开着，否则 CLDAP 插件启动不了。
- **umask** 不是 0022 时，安装程序会给出警告。如果不管警告继续安装，有些功能会出问题（比如没法从这台服务器安装副本）。在你执行安装的 shell 里运行 `umask 0022`。
- **时间：**和 KDC 的时钟相差超过五分钟，Kerberos 就会拒绝请求；时钟不对也会让证书检查失败。安装程序会配置 chronyd（第 3 节）；IdM 服务器只从别处取时间，自己不对外提供。
- **FIPS** 必须在安装前决定（装操作系统时加 `fips=1`）。在 FIPS 模式下，IdM 只用 AES-SHA2 这类 Kerberos 加密类型，RADIUS 登录也不符合 FIPS。

### 1.3 软件包

| 部署方式 | 命令 |
|---|---|
| 不带集成 DNS 的服务器（我们的情况） | `sudo dnf install ipa-server` |
| 带集成 DNS 的服务器 | `sudo dnf install ipa-server ipa-server-dns` |
| 将来要和 AD 建立信任的服务器 | 另加 `ipa-server-trust-ad samba-client` |
| 加密 DNS（DoT） | 另加 `ipa-server-encrypted-dns ipa-client-encrypted-dns` |
| 健康检查（建议每台都装） | 另加 `ipa-healthcheck` |

```bash
sudo dnf -y install ipa-server ipa-healthcheck bind-utils
rpm -q ipa-server 389-ds-base
ipa-server-install --help | less        # 查看所装版本的全部选项
```

`ca-certificates` 是一份受信任 CA 的名单，它本身不是 CA。装上它不会多出任何签发者（[[pki-and-x509-certificates_zh#7. 信任库与 CA 服务器|VI-A-04 信任库与 CA 服务器]]）。

## 2. 防火墙

### 2.1 端口

| 端口 | 服务 | 谁来连接 |
|---|---|---|
| 443/tcp | HTTPS：网页界面、JSON-RPC API（`ipa` 命令）、加入域、certmonger、安装副本 | 管理员、客户端、其他服务器 |
| 80/tcp | 只有 OCSP 和 CRL（签了名的数据）；其他请求都转到 443 | 任何检查证书是否已吊销的程序 |
| 389/tcp | 用 StartTLS 或 GSSAPI 加密的 LDAP | SSSD、应用、服务器之间的复制 |
| 636/tcp | LDAPS | 应用（JupyterHub、Keycloak）、LDAP 工具 |
| 88/tcp+udp | Kerberos KDC | 客户端、服务器 |
| 464/tcp+udp | Kerberos 改密码 | 客户端 |
| 53/tcp+udp | DNS | 只在用集成 DNS 时（不是我们的情况） |
| 853/tcp | DNS over TLS | 只在用加密 DNS 时 |
| 8080、8443/tcp | Dogtag 内部端口（pki-tomcat） | 保持**关闭** |
| 749/tcp | 远程 kadmin | 保持关闭 |

所有 IdM 服务器之间，上面这些端口都必须互相能通。客户端只需要**往外**连；让它们加入域不会打开任何入站端口。firewalld 服务 `freeipa-4` 包含 `http https kerberos kpasswd ldap ldaps`。**`ipa-server-install` 自己不会打开防火墙。**

### 2.2 只向已知网络开放端口（每台 IdM 服务器）

如果把服务加进一个没有绑定网卡或来源的区域，什么效果也没有。所以先找出正在生效的区域。然后把受信任的网络绑到它们自己的**来源区域**上，并在那里放行 IdM：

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

更简单的做法，是对所有能连到这块网卡的人开放 IdM：`sudo firewall-cmd --permanent --zone=public --add-service=freeipa-4 && sudo firewall-cmd --reload`。

- **Pod：**Pod 的流量离开集群时，发送方地址通常是节点的 IP（这取决于 CNI），所以要放行**节点**网络，而不是 Pod 的地址范围（[[kubernetes-trust-freeipa-ca_zh#6. 从 Pod 到 FreeIPA 的网络路径|VI-F-01 从 Pod 出发的网络路径]]）。
- **已经在用的服务器：**重新加载 firewalld 可能会短暂断开连接。在正在运行的服务器上，先改运行中的系统，再执行 `sudo firewall-cmd --runtime-to-permanent`。

### 2.3 从客户端检查

```bash
for p in 80 443 389 636 88 464; do
  timeout 2 bash -c "</dev/tcp/ipa01.idm.example.com/$p" && echo "$p open" || echo "$p CLOSED"
done
sudo nmap -sU -p 88,464 ipa01.idm.example.com      # UDP（或直接用 kinit 测试）
```

安装副本时，`ipa-replica-conncheck` 会在两个方向上测试服务器之间的端口。

## 3. 安装第一台服务器

开始之前：第 1 节已完成，`ipa01` 的 A 和 PTR 已发布，防火墙已打开，密码已生成（[[freeipa-overview-and-planning_zh#5.2 管理账户与密码|VI-E-01 参数表 5.2]]）。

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
| `--hostname` | 这台服务器的完整名字；正向和反向 DNS 都必须与它一致。以后不能改 |
| `--ip-address` | 已经设在网卡上；必须和 A/PTR 记录一致 |
| `--domain` / `--realm` | IdM DNS 域（小写）和 Kerberos 领域（大写）。以后不能改 |
| `--ca-subject`、`--subject-base`、`--ca-signing-algorithm` | 根 CA 的名字、每个签发名字的结尾部分，以及 CA 的签名方法。对这个 CA 是固定的 |
| `--ntp-server` | chrony 时间源（可以重复这个选项）。用时间池时写 `--ntp-pool=…`；只有时间由别处管理时才用 `-N`/`--no-ntp`。不给任何时间选项时，安装程序会去找 `_ntp._udp` SRV 记录 |
| `--idstart` / `--idmax` | 第一个 UID/GID 范围 |
| `--no-hbac-allow` | 不建 `allow_all` 规则：在有规则允许之前，谁都登录不了（第 6 节） |
| `--mkhomedir` | 在服务器本机上第一次登录时创建主目录 |
| （没有 `--setup-dns`） | 不装集成的 BIND；DNS 仍然独立在外 |
| （没有 `--external-ca`，也没有 `--*-cert-file`） | 集成的、给自己签名的根 CA |

对提示的回答：

```text
Do you want to configure integrated DNS (BIND)? [no]: no        <- DNS 保持外部
Directory Manager password:                                     <- 参数表第 1 行（8-63 个字符），输入两次
IPA admin password:                                             <- 参数表第 2 行，输入两次
（所有取值的汇总）
Continue to configure the system with these values? [no]: yes
```

手动输入这些回答，两个密码就不会进入 shell 历史和进程列表。安装需要 10–20 分钟，日志写在 `/var/log/ipaserver-install.log`，最后显示：

```text
Please add records in this file to your DNS system: /tmp/ipa.system.records.XXXXXXXX.db
```

**这些记录发布之前，安装还不算完成**（见 [[freeipa-dns-records_zh#5. 系统记录：SRV、TXT 与 ipa-ca|VI-E-02 DNS 记录]]）。

安装过程中发生了这些事：

1. 为领域 `IDM.EXAMPLE.COM` 配好 389 Directory Server（LDAP）和 Kerberos KDC。
2. **Dogtag 在它的 NSS 数据库里生成 CA 密钥对。**一切都依赖这个秘密。它从不作为单独的文件导出，也从不复制到 Kubernetes。
3. Dogtag 给自己的 CA 证书签名，发布为 `/etc/ipa/ca.crt`。
4. CA 签发 FreeIPA 自己要用的证书：Apache HTTPS、LDAP、KDC PKINIT、Dogtag 子系统证书和 RA 代理证书。certmonger 跟踪这些证书并负责续期。你不需要用 `openssl` 手动做一个根。
5. 因为 DNS 是独立的，安装程序把 SRV/TXT/`ipa-ca` 记录写进一个文件，而不是直接发布。

## 4. 安装程序创建了什么

| 项目 | 位置 / 名字 |
|---|---|
| CA 证书（公开） | `/etc/ipa/ca.crt`（权限 0644）；同时加进系统的信任名单 |
| CA 私钥 | Dogtag NSS 数据库 `/etc/pki/pki-tomcat/alias/`；一份备份在 `/root/cacert.p12`，用 Directory Manager 密码锁着 |
| 服务器自己的 IdM 客户端设置 | `/etc/ipa/default.conf`、`/etc/krb5.conf`、`/etc/sssd/sssd.conf` |
| Directory Server 实例 | `/etc/dirsrv/slapd-IDM-EXAMPLE-COM/`（配置、NSS 数据库），`/var/lib/dirsrv/slapd-IDM-EXAMPLE-COM/`（数据） |
| Dogtag 实例 | `/var/lib/pki/pki-tomcat/`、`/etc/pki/pki-tomcat/` |
| RA 代理证书（IdM → CA） | `/var/lib/ipa/ra-agent.pem` |
| 网页服务器证书 | `/var/lib/ipa/certs/httpd.crt` |
| KDC 证书 | `/var/kerberos/krb5kdc/kdc.crt` |
| 原始系统文件 | `/var/lib/ipa/sysrestore/` |
| 用户和组 | `admin`；组 `admins`、`ipausers`、`editors`、`trust admins` |
| 规则 | HBAC 规则 `allow_systemd-user`（以及 `allow_all`，除非用了 `--no-hbac-allow`）；全局密码规则；CA ACL `hosts_services_caIPAserviceCert` |
| 特殊角色 | `ipa01` 是 **CA 续期服务器**和 **CRL 发布者** |

根证书是给自己签名的：`CN=IDM.EXAMPLE.COM Root CA,O=IDM.EXAMPLE.COM`，RSA 3072，SHA256withRSA，有效期 20 年。它签发的服务器证书有效期大约两年，certmonger 会在到期前 28 天续期。关于 CA 的一切见[[freeipa-certificate-authority_zh|VI-E-08 证书颁发机构]]。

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

CA 证书的 subject 和 issuer 必须相同（给自己签名的根），并带有 `CA:TRUE` 和 `Certificate Sign, CRL Sign`。记下它的指纹；指纹是公开的，谁都可以用它核对自己手里的副本：

```text
根 CA SHA-256 指纹：<AA:BB:CC:...>   （来自 openssl x509 ... -fingerprint -sha256）
```

对网页界面更严格的 TLS 测试（名字和证书链）见 [[tls-handshake-and-verification_zh#5.1 openssl s_client|VI-B-01 TLS：openssl s_client]]。

## 6. 第一天的设置

在任意一台服务器上执行一次即可，这些设置会复制到所有服务器。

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

另外在**每台**服务器上执行：`sudo systemctl enable --now ipa-healthcheck.timer`（每天 04:00 运行，结果在 `/var/log/ipa/healthcheck/`）。

> [!tip] 一个选项的多个值
> `ipa` 命令不会按逗号拆开：`--users=alice,bob` 会去找一个叫 "alice,bob" 的用户。重复这个选项（`--users=alice --users=bob`），或者让 bash 展开花括号（`--users={alice,bob}`）。

其他加固措施分别在各自的笔记里：等没有旧客户端需要时，限制匿名 LDAP（[[freeipa-ldap-and-kerberos_zh|VI-E-07 LDAP]]）；要求管理员用双因素登录（[[freeipa-users-groups-and-policy_zh|VI-E-06 访问策略]]）；在让用户用上这套系统**之前**，加好带 CA 角色的副本和备份（[[freeipa-replicas-and-topology_zh|VI-E-04 副本]]、[[freeipa-operations_zh|VI-E-10 备份]]）。

## 7. 安装失败时

```bash
sudo less /var/log/ipaserver-install.log             # 搜索第一个 "ERROR" 或 "CRITICAL"
sudo ls /var/log/pki/                                # CA 失败时查看 pki-ca-spawn.*.log
sudo less /var/log/pki/pki-tomcat/ca/debug.*.log
```

失败的安装会留下文件，下次再试时报告 `IPA server is already configured on this system`。先清理，修好原因，再试一次：

```bash
sudo ipa-server-install --uninstall
```

如果一直失败，就重装操作系统。失败的安装可能改过系统文件，卸载也还原不了。常见原因（主机名指向 `127.x`、IPv6 被关掉、umask 不对、代理变量）见[[freeipa-operations_zh#8. 故障排查|VI-E-10 运维：故障排查]]。

## 8. 其他安装场景

我们的域用独立的 DNS 和给自己签名的根 CA。下面列出其他选择，供参考：

| 选项 | 主要设置 | 什么时候用 |
|---|---|---|
| 集成 DNS + 集成 CA | `--setup-dns --forwarder=… --auto-reverse` | 你有一个可以交给 IdM 管理的子域 |
| 不问问题地安装 | `--unattended --ds-password --admin-password …` | 脚本；更好的做法是用 Ansible，并把密码锁在 vault 里 |
| 由外部 CA 签名的集成 CA | `--external-ca`（运行两次） | 必须以组织自己的 PKI 为根 |
| 没有 CA | `--http-cert-file --dirsrv-cert-file --ca-cert-file --no-pkinit` | 证书来自别处；IdM 不能签发证书 |
| CA 密钥放在 HSM 上 | `--token-name --token-library-path` | 用硬件保护 CA 密钥 |
| 加密 DNS | `--setup-dns --dns-over-tls …` | 集成 DNS 并使用 DNS over TLS |

### 8.1 集成 DNS

```bash
sudo dnf -y install ipa-server ipa-server-dns ipa-healthcheck
sudo firewall-cmd --permanent --add-service={freeipa-4,dns} && sudo firewall-cmd --reload
umask 0022
sudo ipa-server-install --setup-dns --forwarder=192.168.1.10 --auto-reverse
```

安装程序会依次问这些问题：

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

之后要在上一级区域里委派这个区域，并发布时间源；这两件事，以及转发器检查和 DNSSEC 选项，见 [[freeipa-dns-records_zh#9. 集成 DNS|VI-E-02 DNS 记录：集成 DNS]]。

和 DNS 有关的安装选项：`--forwarder` / `--auto-forwarders` / `--no-forwarders`，`--forward-policy=only`（绝不退回到根服务器），`--reverse-zone` / `--auto-reverse` / `--no-reverse`，`--zonemgr`，`--allow-zone-overlap`（用于这个区域已经在别处存在的情况，比如迁移期间），`--no-dnssec-validation`（转发器不支持 DNSSEC），`--no-dns-sshfp`。

### 8.2 无人值守安装

不问问题地安装，最少需要 `--realm`、`--ds-password`、`--admin-password` 和 `--unattended`。安装程序运行期间，命令行里的密码会出现在进程列表里，所以只在只有一位管理员的全新虚拟机上这样做，或者用把密码锁在 vault 里的 Ansible 角色（[[freeipa-operations_zh#7. 用 Ansible 自动化|VI-E-10 自动化]]）。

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

IdM CA 变成一个**下级 CA**（由更高一级的 CA 担保的 CA），仍然持有自己的密钥，并签发所有 IdM 证书。它的证书必须在到期前，由你手动找上级 CA 续期（[[freeipa-certificate-authority_zh#11. CA 证书自身的生命周期|VI-E-08 CA 生命周期]]）。

```bash
# 第 1 步：生成 CSR
sudo ipa-server-install --external-ca
#   上级为 Microsoft AD CS 时：
#   sudo ipa-server-install --external-ca --external-ca-type=ms-cs [--external-ca-profile=SubCA-template-name]
```

安装程序写出 **`/root/ipa.csr`** 后就停下。让上级 CA 用下级 CA 的配置文件（`CA:TRUE`，密钥用途 `keyCertSign, cRLSign`）给它签名，拿回签发的证书**和上级 CA 的完整证书链**（PEM 格式），然后用 `--external-cert-file` 继续，每个文件写一次这个选项：

```bash
# 第 2 步：用已签名的 IdM CA 证书和上级证书链继续
sudo ipa-server-install \
  --external-cert-file=/root/ipa-ca-signed.pem \
  --external-cert-file=/root/parent-ca-chain.pem
```

绝不要把上级 CA 的私钥交给 IdM。如果第 1 步失败，报出 `CRITICAL failed to configure ca instance … pkispawn … returned non-zero exit status 1`，原因通常是 `*_proxy` 环境变量：

```bash
for i in ftp http https; do unset ${i}_proxy; done
sudo pkidestroy -s CA -i pki-tomcat
sudo rm -rf /var/log/pki/pki-tomcat /etc/sysconfig/pki-tomcat /etc/sysconfig/pki/tomcat/pki-tomcat \
            /var/lib/pki/pki-tomcat /etc/pki/pki-tomcat /root/ipa.csr
sudo ipa-server-install --uninstall
# 然后用 --external-ca 重新开始
```

### 8.4 无 CA 安装

不装 Dogtag。HTTP 和 LDAP 服务器证书（以及可选的 KDC PKINIT 证书）由你从另一个 CA 拿来，并且**由你自己续期**：certmonger 不管它们，IdM 也不能给机器或应用签发证书。**没有** `--no-ca` 这个选项；给出下面这些证书选项，就选定了这种模式：

| 你必须提供 | 选项 |
|---|---|
| LDAP 服务器证书和私钥 | `--dirsrv-cert-file`（可重复）、`--dirsrv-pin` |
| Apache 服务器证书和私钥 | `--http-cert-file`（可重复）、`--http-pin` |
| 签发者的 CA 证书链（如果上面那些文件里还没有） | `--ca-cert-file` |
| KDC PKINIT 证书，**或者**不用 PKINIT | `--pkinit-cert-file` + `--pkinit-pin`，**或者** `--no-pkinit`（两样都没有，安装会被拒绝） |

接受的格式：PEM（一个文件里放好几样东西也没问题）、DER、PKCS#7 证书链、PKCS#8 私钥、PKCS#12。证书必须能一路链到一个真正的 CA；给自己签名的服务器证书会被拒绝。

```bash
sudo ipa-server-install \
  --hostname=ipa01.idm.example.com --domain=idm.example.com --realm=IDM.EXAMPLE.COM \
  --http-cert-file=/root/ipa01-http.p12 \
  --dirsrv-cert-file=/root/ipa01-ldap.p12 \
  --ca-cert-file=/root/org-ca-chain.pem \
  --no-pkinit
#   省略 --http-pin/--dirsrv-pin 时，安装程序会提示输入 PKCS#12 的 PIN。
```

HTTP 证书需要 SAN `DNS:ipa01.idm.example.com`。以后仍然可以用 `ipa-ca-install` 加上一个 IdM CA（然后在每台主机上运行 `ipa-certupdate`）。

### 8.5 CA 密钥放在硬件安全模块上

文档里列出的 HSM 是 **nCipher nShield Connect XC** 和 **Thales Luna Network HSM 7**。先装好并设置好厂商的客户端软件：

```bash
sudo ipa-server-install -r IDM.EXAMPLE.COM -N \
  --random-serial-numbers \
  --token-name=HSM-TOKEN \
  --token-library-path=/opt/nfast/toolkits/pkcs11/libcknfast.so
#   会提示输入密码和令牌密码；加 --setup-kra 可把 KRA 密钥也放到 HSM 上
sudo certutil -L -d /etc/pki/pki-tomcat/alias -h HSM-TOKEN    # 列出的密钥带有令牌前缀
```

副本通过 HSM 的网络拿到同一组密钥。卸载 IdM **不会**擦掉 HSM 上的密钥，已有的 CA 也不能搬到 HSM 上。

### 8.6 加密 DNS（DNS over TLS）

用集成 DNS 时，服务器上的 BIND 可以接收 DNS over TLS，客户端则用 `unbound` 作为本地 DNS 缓存。

| 策略 | 行为 |
|---|---|
| `--dns-policy=relaxed`（默认） | 能用 DoT 就用，否则用普通 DNS；客户端和副本会自动找到 DoT 服务器 |
| `--dns-policy=enforced` | 只用 DoT。客户端和副本在安装**之前**就必须信任服务器的 DoT 证书 |

```bash
sudo dnf install ipa-server ipa-server-dns ipa-server-encrypted-dns ipa-client-encrypted-dns
sudo firewall-cmd --permanent --add-service=dns-over-tls && sudo firewall-cmd --reload
sudo ipa-server-install --setup-dns --dns-over-tls \
  --dot-forwarder="192.168.1.10#dns.example.com" \
  --auto-reverse --domain=idm.example.com --realm=IDM.EXAMPLE.COM --hostname=ipa01.idm.example.com
# 已有 DNS 服务器时：sudo ipa-dns-install --dns-over-tls --dot-forwarder=…
```

不给 `--dns-over-tls-cert`/`--dns-over-tls-key` 时，由 IdM CA 签发 DoT 证书。排错用 `unbound-control verbosity 3` 和 `journalctl -u unbound -f`。

### 8.7 其他安装选项

| 选项 | 用途 |
|---|---|
| `--setup-kra` | 立即安装密钥恢复机构（保险库） |
| `--setup-adtrust`、`--netbios-name`、`--rid-base`、`--secondary-rid-base`、`--enable-compat` | 为 Active Directory 信任做准备 |
| `--subid` | 让 SSSD 作为从属 ID 的来源（不用 root 的 Podman） |
| `--no-ssh`、`--no-sshd`、`--ssh-trust-dns` | 改变 OpenSSH 接入的方式（默认的 GSSAPI 和来自 IdM 的 SSH 密钥，正是我们要的） |
| `--no-ui-redirect` | 不把 `/` 转到网页界面 |
| `--pki-config-override=file.ini`、`--dirsrv-config-file=file.ldif` | 安装时用你自己的 Dogtag / 389-ds 设置 |
| `--no-host-dns`、`--skip-mem-check` | 跳过主机名 DNS 检查 / 内存检查（正确的做法是把 DNS 和内存问题修好） |
| `-P`、`--master-password` | Kerberos 主密码：已经过时，会自动生成 |
| `--ignore-topology-disconnect`、`--ignore-last-of-role` | 卸载时跳过安全检查：只在紧急情况下用 |
| `-d` | 调试日志 |
