---
title: "VI-E-06 用户、组与访问策略"
unlisted: true
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_users_groups_and_policy_zh
---

[[freeipa-users-groups-and-policy_en|VI-E-06 English]] · [[security/freeipa/index|VI-E FreeIPA]] · [[identity-and-pki-overview_zh|VI-A-01 身份与 PKI 总览]]

这一篇讲怎样管理 IdM 里的账号（用户、组、机器），以及决定它们能做什么的规则：密码规则、每个人能登录哪些机器（基于主机的访问控制，**HBAC**）、sudo 规则、分派管理权限、双因素登录、ID 视图和 ID 范围。

这里的一切都存在 LDAP 里，并复制到每台服务器；加入域的机器通过 SSSD 拿到它们（[[freeipa-client-enrollment_zh|VI-E-05 客户端注册]]）。例子先用 `kinit alice-adm` 拿到票据，再运行 `ipa` 命令；网页界面也能做同样的事。

> [!tip] 一个选项的多个值
> `ipa` 不按逗号拆分：`--users=alice,bob` 指的是一个叫“alice,bob”的用户。把选项重复写（`--users=alice --users=bob`），或者用 bash 的花括号（`--users={alice,bob}`）。

## 1. 对象，以及一次登录如何被裁决

| 对象 | 是什么 | 谁用它 |
|---|---|---|
| 用户 | 一个账号，带 UID/GID、Kerberos 名字 `alice@IDM.EXAMPLE.COM`，可以有 SSH 密钥和一次性验证码（OTP）令牌 | 所有东西 |
| 组 | POSIX 组（有 GID）、非 POSIX 组（只用于权限）或外部组（装着 AD SID） | 文件权限、HBAC、sudo、应用 |
| 主机 / 主机组 | 加入了域的机器；主机组把它们归到一起 | HBAC、sudo、automount、CA ACL |
| 服务 | 一台机器上某个服务的 Kerberos 名字（`HTTP/web01…`） | keytab、证书 |
| HBAC 规则 | 谁可以通过哪些 PAM 服务登录哪些机器 | 每台客户端上的 SSSD |
| sudo 规则 | 谁可以在哪些机器上以谁的身份运行哪些命令 | 每台客户端上的 SSSD + sudo |
| 角色 | 交给某个人的 IdM 管理权限 | IdM 自己 |

```mermaid
flowchart LR
    A["ssh alice@node01"] --> B{"PAM 认证：<br/>密码或 Kerberos<br/>（SSSD → KDC）"}
    B -- 错误 --> X["拒绝"]
    B -- 通过 --> C{"PAM 账户检查：<br/>是否有允许 alice、<br/>node01、sshd 的 HBAC 规则？"}
    C -- 没有规则 --> X
    C -- 允许 --> D["会话：UID/GID 来自 IdM，<br/>创建主目录"]
    D --> E{"sudo …：<br/>HBAC 允许 'sudo'<br/>且有匹配的 sudo 规则？"}
    E -- 是 --> F["命令以 root 运行"]
    E -- 否 --> G["sudo 被拒绝"]
```

SSSD、NSS 和 PAM 内部的完整流程见 [[linux-identity-sssd-nss-pam_zh|VI-I-01 Linux 身份：SSSD、NSS 与 PAM]]。

## 2. 用户

```bash
ipa user-add alice --first=Alice --last=Smith --email=alice@example.com --shell=/bin/bash --password
ipa user-mod alice --sshpubkey="$(cat ~/.ssh/id_ed25519.pub)"   # 由 SSSD 提供给客户端
ipa passwd alice                      # 管理员重置：alice 下次登录时必须修改
ipa user-disable alice                # 锁定（用 ipa user-enable 解锁）
ipa user-unlock alice                 # 清除因密码错误导致的锁定
ipa user-del alice --preserve         # 把条目保留在 "deleted users" 中（恢复：ipa user-undel）
ipa stageuser-add bob --first=Bob --last=Jones && ipa stageuser-activate bob   # 预置流程
ipa user-find --in-groups=hpc-users --all
```

- **暂存用户**（stage users，`cn=staged users`）可以由外部的账号系统通过 LDAP 建好，以后再打开，就像新员工的账号在等他们上班的第一天。
- **保留用户**（preserved users）留着自己的 UID 和历史，所以你仍然分得清哪些文件是谁的。
- 锁定计数器在每台服务器上分开记（[[freeipa-replicas-and-topology_zh#1. 哪些会复制，哪些不会|VI-E-04 复制]]）。

## 3. 组

```bash
ipa group-add hpc-users --desc="Cluster users"            # POSIX 组（获得 GID）
ipa group-add web-admins --nonposix                       # 没有 GID：仅用于应用授权
ipa group-add ad-hpc-users --external                     # 存放 AD SID（AD 信任）
ipa group-add-member hpc-users --users=alice --users=bob --groups=hpc-staff
ipa group-add-member-manager hpc-users --users=carol      # carol 可以管理成员关系
ipa group-show hpc-users
```

成员关系在 LDAP 里怎样存（`member` 和 `memberOf`）、组里套组，以及组的一般种类，见[[ldap-users-and-groups_zh#2. 成员关系是引用|VI-G-15 LDAP 的用户与组第 2 至 5 节]]。

**自动成员**（automember）按新条目的属性把它们放进组：

```bash
ipa automember-add --type=group hpc-users
ipa automember-add-condition --type=group hpc-users --key=mail --inclusive-regex='@example\.com$'
ipa automember-add --type=hostgroup compute
ipa automember-add-condition --type=hostgroup compute --key=fqdn --inclusive-regex='^node[0-9]+\.idm\.example\.com$'
ipa automember-rebuild --type=hostgroup --hosts=node01.idm.example.com   # 应用到已有条目
```

Kubernetes 节点的主机组用的正是这个（[[freeipa-client-enrollment_zh#3.3 IdM 对象（只需一次）|VI-E-05 客户端注册第 3.3 节]]）。

## 4. 主机与主机组

```bash
ipa host-add node02.idm.example.com --ip-address=192.168.1.72   # 只有集成 DNS 时才会创建 A/PTR
ipa host-add node03.idm.example.com --random                    # 一次性注册密码
ipa hostgroup-add compute --desc="Compute nodes"
ipa hostgroup-add-member compute --hosts=node01.idm.example.com --hosts=node02.idm.example.com
ipa host-del node03.idm.example.com --updatedns
```

## 5. 密码策略

```bash
ipa pwpolicy-show                         # 全局策略
ipa pwpolicy-mod --minlength=12 --minclasses=3 --history=5 --maxlife=365 \
                 --maxfail=6 --failinterval=60 --lockouttime=600
ipa pwpolicy-add admins --priority=1 --minlength=16 --maxlife=180     # 针对某个组的更严格策略
ipa pwpolicy-find
```

- 如果用户属于好几个带规则的组，**优先级数字最小**的那条规则生效。
- 额外的检查（`--maxrepeat`、`--maxsequence`、`--dictcheck`、`--usercheck`）用的是 libpwquality。
- 到期日是在设置密码时算出来的，所以要在建用户之前定好规则。
- 密码到期提醒工具（`ipa-client-epn` 软件包、`ipa-epn.timer`）会在用户密码过期前给他们发邮件。
- LDAP 和 Kerberos 一起执行这些规则（见 [[freeipa-ldap-and-kerberos_zh|VI-E-07 LDAP 与 Kerberos]]）。

## 6. 基于主机的访问控制（HBAC）

HBAC 决定**谁可以通过哪些服务登录哪些机器**（`sshd`、`login`、`sudo`、`su`、`gdm` …）。可以把它当成每台机器的宾客名单。SSSD 在客户端上、在 PAM 的 *account* 步骤里检查这些规则。

我们的域装的时候用了 `--no-hbac-allow`，所以在有规则允许之前，谁也登录不了；`allow_admins` 规则在第一天就建好了（[[freeipa-server-installation_zh#6. 第一天的设置|VI-E-03 服务器安装第 6 节]]）。安装时不带这个选项的域会有 `allow_all` 规则，允许所有人登录所有机器。要按第 4 步停用它。

```bash
# 1. 管理员可登录所有地方（第一天的规则）
ipa hbacrule-add allow_admins --hostcat=all --servicecat=all
ipa hbacrule-add-user allow_admins --groups=admins

# 2. 集群用户只能通过 SSH 登录计算节点
ipa hbacrule-add hpc_users_compute
ipa hbacrule-add-user hpc_users_compute --groups=hpc-users
ipa hbacrule-add-host hpc_users_compute --hostgroups=compute
ipa hbacrule-add-service hpc_users_compute --hbacsvcs=sshd

# 3. 依赖规则之前先测试
ipa hbactest --user=alice --host=node01.idm.example.com --service=sshd --rules=hpc_users_compute
ipa hbactest --user=alice-adm --host=ipa01.idm.example.com --service=sshd --rules=allow_admins

# 4. 仅在有 allow_all 的域中（同时在一台服务器上保持一个 root 会话）
ipa hbacrule-disable allow_all
```

- 自定义服务：`ipa hbacsvc-add myapp`、`ipa hbacsvcgroup-add …`。
- 让 `allow_systemd-user` 一直开着：有了它，`systemd --user` 会话才能启动。
- 在客户端上，`sudo sssctl user-checks alice` 会显示 SSSD 看到了什么，包括 HBAC 的决定。

## 7. sudo 规则

SSSD 把 sudo 规则提供给客户端。

```bash
ipa sudocmd-add /usr/bin/systemctl
ipa sudorule-add slurm_ops
ipa sudorule-add-allow-command slurm_ops --sudocmds=/usr/bin/systemctl
ipa sudorule-add-host slurm_ops --hostgroups=compute
ipa sudorule-add-user slurm_ops --groups=hpc-ops

ipa sudorule-add admins_all --hostcat=all --cmdcat=all --runasusercat=all --runasgroupcat=all
ipa sudorule-add-user admins_all --groups=admins

# 在客户端上，以该用户身份
sudo -l
```

- 只有 **HBAC 也允许这个用户在这台机器上用 `sudo` 服务**时，sudo 规则才生效。
- 带结束日期的规则：`ipa sudorule-mod slurm_ops --setattr sudonotafter=20271231235959Z`。

## 8. 委派管理（RBAC）

RBAC 由三层组成：*权限*（permission，一条 LDAP 访问规则，ACI）；*特权*（privilege，一组权限）；*角色*（role，一组特权）。角色可以分配给用户、组、机器、主机组、服务或系统账号。这就像一个职位，配着一串钥匙。

```bash
ipa role-find                                               # 内置角色：helpdesk、User Administrator 等
ipa role-add-member "User Administrator" --groups=hpc-support
ipa role-add-member "Enrollment Administrator" --users=provisioner   # 可以注册主机
ipa privilege-find
ipa permission-find --right=write --type=user
```

- 自助规则（`ipa selfservice-*`）控制用户能改自己的哪些资料。
- 委派规则（`ipa delegation-*`）让一个组的成员改另一个组的资料。
- `admins` 组和 `ipaservers` 主机组的成员拥有（几乎）全部控制权，所以这两个组的成员都要尽量少。

## 9. 双因素、通行密钥与外部身份提供者

```bash
# OTP（TOTP/HOTP）。只设置了 "otp" 的用户在所有地方都必须使用密码 + OTP。
ipa otptoken-add --type=totp --owner=alice              # 显示二维码 / URI
ipa user-mod alice --user-auth-type=otp
ipa config-mod --user-auth-type=otp                     # 全局默认（慎用）
ipa config-mod --addattr ipaconfigstring=EnforceLDAPOTP # LDAP 简单绑定也要求 OTP

# FIDO2 通行密钥（客户端需要 fido2-tools；kinit 使用 FAST 保护）
ipa user-mod alice --user-auth-type=passkey
ipa user-add-passkey alice --register                   # 在插有密钥的机器上执行

# 通过设备授权向外部 OAuth2 IdP（例如 Keycloak）认证
ipa idp-add keycloak --provider=keycloak --org=main --base-url=keycloak.example.com:8443 \
  --client-id=ipa-device-flow --secret
ipa user-mod alice --user-auth-type=idp --idp=keycloak --idp-user-id=alice@example.com
```

- 列出好几种类型（`--user-auth-type=password --user-auth-type=otp`）时，用户可以任选一种。
- 至少要求 `admins` 组用一次性验证码；应急用的 `admin` 账号的密码离线保存。
- Rocky 10.2+ 可以在 GDM 登录界面上给出几种登录方式供选择（技术预览）。
- Keycloak 和 IdM 反过来怎样配合（Keycloak *从* IdM 拉用户），见 [[sso-and-keycloak_zh|VI-H-02 SSO 与 Keycloak]]。

## 10. ID 视图

ID 视图在指定的机器或主机组上替换 POSIX 资料（UID、GID、shell、家目录、登录名），而不改用户条目本身。对 UID 固定的老系统很方便。

```bash
ipa idview-add legacy-nfs
ipa idoverrideuser-add legacy-nfs alice --uid=5001 --homedir=/export/home/alice
ipa idview-apply legacy-nfs --hostgroups=legacy
# 在受影响的客户端上：
sudo sss_cache -E && sudo systemctl restart sssd
```

## 11. ID 范围与从属 ID

```bash
ipa idrange-find                     # 安装时创建的本地范围（以及信任范围）
ipa-replica-manage dnarange-show     # 哪台服务器分配范围中的哪一部分（在服务器上执行）
sudo ipa-idrange-fix                 # 找出不在任何范围内的用户/组并提出修复建议
ipa subid-generate --owner=alice     # 用于无 root Podman 的从属 UID/GID
```

- 我们的范围是 `1000000`–`1199999`（[[freeipa-overview-and-planning_zh#5.1 安装程序设置（ipa-server-install 选项）|VI-E-01 参数表]]）。它不能和本地 UID、其他目录，或共享存储上已有文件的属主重叠。
- 一台服务器在第一次创建条目时，才分到属于它的那一份范围（DNA 范围）。要移除唯一一台有 DNA 范围的服务器之前，先在另一台服务器上建一个测试用户。
- UID 最大可以到 2³²−2，但得先运行 `ipa config-mod --addattr ipaconfigstring=SubID:Disable` 并删掉从属 ID 范围；否则 32 位空间的上半部分会留给从属 ID。
