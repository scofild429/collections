---
title: "VI.E.04 Rocky Linux 10 上的 FreeIPA 副本与拓扑"
unlisted: true
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_replicas_and_topology_zh
---

[[freeipa-replicas-and-topology_en|VI.E.04 English]] · [[security/access/freeipa/index|VI.E.00 FreeIPA]] · [[identity-and-pki-overview_zh|VI.A.01 身份与 PKI 总览]]

副本是一台完整的 IdM 服务器，拥有自己的一份 LDAP 数据库。副本提供高可用、分担负载，并在某台服务器丢失时保留一份 CA 密钥。本篇为第一台服务器添加 `ipa02` 和 `ipa03`，把它们连接起来，并移除或替换服务器。每台新服务器都像第一台那样准备（见[[freeipa-server-installation_zh#1. 准备 Rocky Linux 10 虚拟机|VI.E.03 服务器安装第 1–2 节]]）；*客户端*节点只需注册（见[[freeipa-client-enrollment_zh|VI.E.05 客户端注册]]）。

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

| 自动复制（LDAP 多供应者复制） | 每台服务器单独处理：每台新服务器都要重复 |
|---|---|
| 用户、组、主机、主机组、服务及其 Kerberos 密钥 | 操作系统更新、防火墙、chrony、`/etc/hosts`、Proxmox 设置 |
| HBAC 和 sudo 规则、密码和票据策略、RBAC 角色、ID 视图、automount | 外部 DNS：A/PTR，然后是 SRV/TXT/`ipa-ca`（见 [[freeipa-dns-records_zh\|VI.E.02 DNS 记录]]） |
| 全局配置（`ipa config-mod`）、证书配置文件、CA ACL | `ipa-healthcheck.timer`、监控、备份定时器（仅备份主机） |
| CA 服务器之间的证书、请求和 CRL 数据（`ca` 后缀） | Directory Server 的 `cn=config` 修改（匿名访问限制、审计日志）以及之后对 Directory Manager 密码的任何修改 |
| CA 密钥：在安装新 CA 副本时复制过去 | CA 续期服务器和 CRL 发布者角色：各自恰好一台 |
| | 密码锁定计数器（每台服务器单独保存） |
| | 第一条之外的拓扑链接：需要你自己添加（见第 6 节） |

## 2. 规则

- 每台新服务器运行的 FreeIPA 版本**与现有服务器相同或更新**。
- **一次只安装一个副本。**
- 让**每台**服务器都拥有 CA 角色（`--setup-ca`），这样任意一台服务器丢失后 CA 密钥依然存在。
- 每台服务器至少连接另外两台，最多四台。
- **FIPS：** FIPS 模式的 Rocky 10 副本无法加入 Kerberos 主密钥仍基于 SHA-1 的领域（最初在 RHEL/Rocky 8.6 或更早版本上创建的领域）。在 Rocky 10 上创建的领域不受影响。

## 3. 授权安装

| 方式 | 适用情况 | 做法 |
|---|---|---|
| `ipaservers` 主机组 | 自动化，或由没有管理员凭据的人执行安装 | 把主机注册为客户端（或 `ipa host-add … --random`），然后 `ipa hostgroup-add-member ipaservers --hosts=ipa02.idm.example.com`；之后 `ipa-replica-install` 用主机 keytab 认证 |
| 管理员凭据 | 交互式 | 在已注册的客户端上 `kinit admin`，或让 `ipa-replica-install` 提示输入 |

`ipaservers` 的成员拥有接近管理员的权限：该组中只能有服务器。

## 4. 安装副本（ipa02）

1. 把虚拟机准备为 `ipa02.idm.example.com` / `192.168.1.51`，发布它的 A 和 PTR 记录，并开放防火墙（见[[freeipa-server-installation_zh|VI.E.03 服务器安装第 1–2 节]]、[[freeipa-dns-records_zh#3. 主机记录：A 与 PTR|VI.E.02 DNS 第 3 节]]）。
2. 先把它注册为客户端，再提升为副本：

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

安装程序先运行 `ipa-replica-conncheck`（双向检查所有服务器端口），日志写入 `/var/log/ipareplica-install.log`。它不会询问 Directory Manager 密码：副本会复制它。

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

发布记录的方法见 [[freeipa-dns-records_zh#6. 用 PowerDNS（pdnsutil）发布|VI.E.02 DNS 记录第 6 节]]。

**一步完成的方式：** 在未注册的主机上，使用 `ipa host-add ipa02.idm.example.com --random` 给出的一次性密码（并先把该主机加入 `ipaservers`）：`sudo ipa-replica-install --password='ONE-TIME-PASSWORD' --setup-ca`。

### 4.1 副本的各种形式

| 形式 | 命令 |
|---|---|
| 外部 DNS + CA（我们的情况） | `ipa-replica-install --setup-ca`，然后重新发布 DNS 记录 |
| 集成 DNS + CA | `ipa-replica-install --setup-dns --forwarder=… --setup-ca`，然后在父区域中添加 NS 委派 |
| 本副本不带 CA | `ipa-replica-install`（证书操作转发给 CA 服务器） |
| 无 CA 的域 | `ipa-replica-install --dirsrv-cert-file … --dirsrv-pin … --http-cert-file … --http-pin … --no-pkinit`（不加 `--ca-cert-file`） |
| 同时安装 KRA | `--setup-kra`，或之后用 `ipa-kra-install` |
| 隐藏副本 | `ipa-replica-install --hidden-replica …`：没有 SRV 记录，客户端发现不了（例如专用的备份服务器） |
| 之后为已有副本添加 CA | `sudo ipa-ca-install` |

副本的 CA 与现有 CA 一致：`--setup-ca` 会克隆它。

## 5. 客户端如何得知新服务器

**未使用** `--server` 注册的客户端通过 SRV 记录查找服务器，因此 DNS 记录一重新发布，它们就会使用 `ipa02`。用 `--server` 固定了服务器的客户端保留固定列表（`/etc/sssd/sssd.conf` 中的 `ipa_server`、`/etc/krb5.conf` 中的 `kdc` 行），必须手工修改。避免固定服务器。

## 6. 第三台服务器与拓扑

用同样的方法从任意一台服务器安装 `ipa03`。新副本只有一条链接，连向安装它时所用的服务器，所以要为**两个**后缀补上三角形缺失的那一边：

```bash
ipa topologysegment-add domain ipa01-to-ipa03 --leftnode=ipa01.idm.example.com --rightnode=ipa03.idm.example.com
ipa topologysegment-add ca     ipa01-to-ipa03 --leftnode=ipa01.idm.example.com --rightnode=ipa03.idm.example.com
ipa topologysuffix-verify domain
ipa topologysuffix-verify ca
```

查看和修改拓扑：

```bash
ipa topologysuffix-find                         # domain 和 ca
ipa topologysegment-find domain
ipa topologysegment-find ca
ipa topologysuffix-verify domain                # 连通性和协议数量警告
ipa topologysegment-del domain ipa01-to-ipa03
ipa-replica-manage list -v ipa01.idm.example.com     # 协议状态和最后更新时间（在服务器上执行）
```

- 拓扑段是双向的，`domain` 和 `ca` 两个拓扑互相独立。每台 CA 服务器都需要连向其他 CA 服务器的 `ca` 拓扑段。
- IdM 会拒绝会使拓扑断开的删除操作。
- 隐藏或恢复一个副本（先把 CA 续期角色移走）：

```bash
ipa server-state ipa03.idm.example.com --state=hidden
ipa server-state ipa03.idm.example.com --state=enabled
```

## 7. 移除或替换服务器

1. 确认它不是**最后一台** CA、DNS 或 KRA 服务器：`ipa server-role-find --role='CA server'`（`'DNS server'`、`'KRA server'` 同理）。
2. 如果它是 **CA 续期服务器**或 **CRL 发布者**，先迁移这些角色（见[[freeipa-certificate-authority_zh#4. CA 续期服务器与 CRL 发布者|VI.E.08 证书颁发机构第 4 节]]）。
3. 确认另一台服务器拥有用于新 UID 的 **DNA 范围**（`ipa-replica-manage dnarange-show`；在另一台服务器上创建一个测试用户就会分配一个范围）。
4. 在另一台服务器上：`ipa server-del ipa01.idm.example.com`。这会删除 `domain` 和 `ca` 协议以及该服务器的条目。
5. 在被移除的主机上：`sudo ipa-server-install --uninstall`。
6. DNS：重新发布系统记录，并删除该主机的 A 和 PTR 记录（见 [[freeipa-dns-records_zh|VI.E.02 DNS 记录]]）；使用集成 DNS 时，还要删除它的 NS 记录和父区域中的委派。
7. 如有需要，清理残留的复制元数据：`ipa-replica-manage list-ruv`，然后 `ipa-replica-manage clean-dangling-ruv`。

要**重命名**服务器，就用新名字安装一个新副本，再移除旧服务器。`--ignore-topology-disconnect` 和 `--ignore-last-of-role` 会跳过 `server-del`/卸载的安全检查：仅限紧急情况。
