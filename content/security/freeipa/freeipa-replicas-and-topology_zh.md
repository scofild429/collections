---
title: "VI-E-04 副本与拓扑"
unlisted: true
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_replicas_and_topology_zh
---

[[freeipa-replicas-and-topology_en|VI-E-04 English]] · [[security/freeipa/index|VI-E FreeIPA]] · [[identity-and-pki-overview_zh|VI-A-01 身份与 PKI 总览]]

**副本**（replica）是一台完整的 IdM 服务器，有自己的一份 LDAP 数据库。一台服务器坏了，副本能让一切照常运行。副本还能分担工作，并各留一份 CA 密钥，以防丢了一台服务器。可以把它们想成各自保存全套档案的分公司。

这一篇讲怎样在第一台服务器之外加上 `ipa02` 和 `ipa03`，怎样把它们连起来，以及怎样移除或替换服务器。每台新服务器都像第一台那样准备（[[freeipa-server-installation_zh#1. 准备 Rocky Linux 10 虚拟机|VI-E-03 服务器安装第 1–2 节]]）；*客户端*机器只需加入域（[[freeipa-client-enrollment_zh|VI-E-05 客户端注册]]）。

```mermaid
flowchart LR
    ipa01["ipa01 · 192.168.1.50<br/>CA 续期服务器 · CRL 发布者"]
    ipa02["ipa02 · 192.168.1.51<br/>CA"]
    ipa03["ipa03 · 192.168.1.52<br/>CA · 备份"]
    ipa01 <-- "domain + ca" --> ipa02
    ipa02 <-- "domain + ca" --> ipa03
    ipa01 <-- "domain + ca<br/>（手工添加）" --> ipa03
```

## 1. 哪些会复制，哪些不会

| 自动复制（LDAP 多供应者复制） | 每台服务器单独设置：每台新服务器都要再做一遍 |
|---|---|
| 用户、组、主机、主机组、服务，以及它们的 Kerberos 密钥 | 操作系统更新、防火墙、chrony、`/etc/hosts`、Proxmox 设置 |
| HBAC 和 sudo 规则、密码和票据策略、RBAC 角色、ID 视图、automount | 外部 DNS：A/PTR，然后是 SRV/TXT/`ipa-ca`（见 [[freeipa-dns-records_zh\|VI-E-02 DNS 记录]]） |
| 全局设置（`ipa config-mod`）、证书配置文件、CA ACL | `ipa-healthcheck.timer`、监控、备份定时器（只在备份机器上） |
| CA 服务器之间的证书、请求和 CRL 数据（`ca` 后缀） | Directory Server 的 `cn=config` 改动（匿名访问限制、审计日志），以及之后对 Directory Manager 密码的任何修改 |
| CA 密钥：在装新的 CA 副本时复制过去 | CA 续期服务器和 CRL 发布者这两个角色：各自恰好一台 |
| | 密码锁定计数器（每台服务器单独计数） |
| | 第一条之外的服务器间连接：要你自己添加（第 6 节） |

## 2. 规则

- 每台新服务器运行的 FreeIPA 版本，要**和现有的相同或更新**。
- **一次只装一个副本。**
- 给**每台**服务器都加上 CA 角色（`--setup-ca`），这样丢了任何一台，CA 密钥都还在。
- 每台服务器至少连另外两台，最多四台。
- **FIPS：**有些领域（realm）是最初在 RHEL/Rocky 8.6 或更早版本上建的，它们的 Kerberos 主密钥仍基于 SHA-1。处在 FIPS 模式的 Rocky 10 副本加入不了这样的领域。在 Rocky 10 上建的领域不受影响。

## 3. 授权安装

| 方式 | 什么时候用 | 怎么做 |
|---|---|---|
| `ipaservers` 主机组 | 用脚本，或者由没有管理员密码的人来装 | 把机器作为客户端加入域（或 `ipa host-add … --random`），然后 `ipa hostgroup-add-member ipaservers --hosts=ipa02.idm.example.com`；`ipa-replica-install` 之后用这台机器的 keytab 登录 |
| 管理员密码 | 手工装 | 在已加入的客户端上 `kinit admin`，或者让 `ipa-replica-install` 提示你输入 |

`ipaservers` 组的成员有接近管理员的权限，所以这个组里只放服务器。

## 4. 安装副本（ipa02）

1. 把虚拟机准备成 `ipa02.idm.example.com` / `192.168.1.51`，发布它的 A 和 PTR 记录，并打开它的防火墙（[[freeipa-server-installation_zh|VI-E-03 服务器安装第 1–2 节]]、[[freeipa-dns-records_zh#3. 主机记录：A 与 PTR|VI-E-02 DNS 第 3 节]]）。
2. 先把它作为客户端加入域，再把它升级成服务器：

```bash
# 在 ipa02 上
sudo dnf -y install ipa-server ipa-healthcheck bind-utils

# 注册（会提示输入有权限的用户，例如 alice-adm）。NTP 在这里设置：
# 提升步骤中无法再修改。
sudo ipa-client-install --domain=idm.example.com --realm=IDM.EXAMPLE.COM \
  --ntp-server=ntp1.example.com --ntp-server=ntp2.example.com --mkhomedir

# 提升为带 CA 副本的副本（会提示输入管理员凭据）
umask 0022
sudo ipa-replica-install --setup-ca
```

安装程序先运行 `ipa-replica-conncheck`（两个方向检查所有服务器端口），日志写进 `/var/log/ipareplica-install.log`。它不会询问 Directory Manager 密码，因为副本会把它复制过来。

3. 收尾：

```bash
# 重新发布 DNS：SRV 记录现在包含 ipa02，ipa-ca 增加 192.168.1.51
kinit admin
ipa dns-update-system-records --dry-run

# 第 1 节中每台服务器单独处理的项目，在 ipa02 上
sudo systemctl enable --now ipa-healthcheck.timer

# 检查复制
ipa server-role-find --status=enabled                 # ipa02：CA server 已启用
ipa topologysegment-find domain                       # ipa01 <-> ipa02
ipa topologysegment-find ca
ipa user-add repltest --first=Repl --last=Test        # 在 ipa02 上 ...
ipa user-show repltest                                # ... 几秒后在 ipa01 上
ipa user-del repltest
sudo ipa-healthcheck --source ipahealthcheck.ds.replication --output-type human
```

怎样发布这些记录，见 [[freeipa-dns-records_zh#6. 用 PowerDNS（pdnsutil）发布|VI-E-02 DNS 记录第 6 节]]。

**一步到位的办法：**在一台还没加入域的机器上，直接用一次性密码安装。这个密码来自 `ipa host-add ipa02.idm.example.com --random`，并且要先把这台机器加进 `ipaservers`：`sudo ipa-replica-install --password='ONE-TIME-PASSWORD' --setup-ca`。

### 4.1 副本的各种形式

| 形式 | 命令 |
|---|---|
| 外部 DNS + CA（我们的情况） | `ipa-replica-install --setup-ca`，然后重新发布 DNS 记录 |
| 集成 DNS + CA | `ipa-replica-install --setup-dns --forwarder=… --setup-ca`，然后在父区域中添加 NS 委派 |
| 这个副本不带 CA | `ipa-replica-install`（证书请求会转给 CA 服务器） |
| 无 CA 的域 | `ipa-replica-install --dirsrv-cert-file … --dirsrv-pin … --http-cert-file … --http-pin … --no-pkinit`（不加 `--ca-cert-file`） |
| 顺便装上 KRA | `--setup-kra`，或者以后用 `ipa-kra-install` |
| 隐藏副本 | `ipa-replica-install --hidden-replica …`：没有 SRV 记录，所以客户端找不到它（比如只用来做备份的服务器） |
| 以后给已有副本加上 CA | `sudo ipa-ca-install` |

副本的 CA 是现有 CA 的一个副本：`--setup-ca` 把它克隆过来。

## 5. 客户端如何得知新服务器

**没用** `--server` 加入的客户端通过 DNS 里的 SRV 记录找服务器，所以 DNS 记录一重新发布，它们就开始用 `ipa02`。用 `--server` 加入的客户端被绑在一份固定的服务器名单上（`/etc/sssd/sssd.conf` 里的 `ipa_server`、`/etc/krb5.conf` 里的 `kdc` 行），会一直用这份名单，只能手工修改。不要用固定名单。

## 6. 第三台服务器与拓扑

用同样的方法，从任意一台服务器装 `ipa03`。新副本只有一条连接，连向安装它时用的那台服务器。所以要为数据的**两个**部分（后缀）补上三角形缺的那一边：

```bash
ipa topologysegment-add domain ipa01-to-ipa03 --leftnode=ipa01.idm.example.com --rightnode=ipa03.idm.example.com
ipa topologysegment-add ca     ipa01-to-ipa03 --leftnode=ipa01.idm.example.com --rightnode=ipa03.idm.example.com
ipa topologysuffix-verify domain
ipa topologysuffix-verify ca
```

查看和修改服务器之间怎样连接（拓扑）：

```bash
ipa topologysuffix-find                         # domain 和 ca
ipa topologysegment-find domain
ipa topologysegment-find ca
ipa topologysuffix-verify domain                # 连通性和协议数量警告
ipa topologysegment-del domain ipa01-to-ipa03
ipa-replica-manage list -v ipa01.idm.example.com     # 协议状态和最后更新时间（在服务器上执行）
```

- 连接（拓扑段，segment）是双向的，`domain` 和 `ca` 两张连接图是分开的。每台 CA 服务器都需要连向其他 CA 服务器的 `ca` 连接。
- 如果删掉一条连接会让某台服务器被孤立，IdM 会拒绝删除。
- 隐藏或显示一个副本（先把 CA 续期角色移走）：

```bash
ipa server-state ipa03.idm.example.com --state=hidden
ipa server-state ipa03.idm.example.com --state=enabled
```

## 7. 移除或替换服务器

1. 确认它不是**最后一台** CA、DNS 或 KRA 服务器：`ipa server-role-find --role='CA server'`（`'DNS server'`、`'KRA server'` 也一样）。
2. 如果它是 **CA 续期服务器**或 **CRL 发布者**，先把这些角色挪走（[[freeipa-certificate-authority_zh#4. CA 续期服务器与 CRL 发布者|VI-E-08 证书颁发机构第 4 节]]）。
3. 确认另一台服务器有给新 UID 用的 **DNA 范围**（运行 `ipa-replica-manage dnarange-show` 查看；在另一台服务器上建一个测试用户，它就会分到一个范围）。
4. 在另一台服务器上：`ipa server-del ipa01.idm.example.com`。这会删掉 `domain` 和 `ca` 连接，以及这台服务器的条目。
5. 在被移除的机器上：`sudo ipa-server-install --uninstall`。
6. DNS：重新发布系统记录，并删掉这台机器的 A 和 PTR 记录（[[freeipa-dns-records_zh|VI-E-02 DNS 记录]]）；用集成 DNS 时，还要删掉它的 NS 记录和父区域里的委派。
7. 需要的话，清理残留的复制记录：`ipa-replica-manage list-ruv`，然后 `ipa-replica-manage clean-dangling-ruv`。

要给服务器**改名**，就用新名字装一个新副本，再移除旧的。`--ignore-topology-disconnect` 和 `--ignore-last-of-role` 会跳过 `server-del` 和卸载时的安全检查，只在紧急情况下用。
