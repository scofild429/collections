---
title: "VI.E.06 FreeIPA 用户、组与访问策略"
unlisted: true
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_users_groups_and_policy_zh
---

[[freeipa-users-groups-and-policy_en|VI.E.06 English]] · [[security/access/freeipa/index|VI.E.00 FreeIPA]] · [[identity-and-pki-overview_zh|VI.A.01 身份与 PKI 总览]]

本篇管理 IdM 中的身份（用户、组、主机）以及决定它们能做什么的策略：密码策略、基于主机的访问控制（HBAC）、sudo 规则、委派管理、双因素认证、ID 视图和 ID 范围。这里的一切都存放在 LDAP 中并复制到每台服务器；已注册的客户端通过 SSSD 获取它们（见[[freeipa-client-enrollment_zh|VI.E.05 客户端注册]]）。示例使用持有票据（`kinit alice-adm`）的 `ipa` 命令行；Web UI 提供同样的操作。

> [!tip] 一个选项的多个值
> `ipa` 不会按逗号拆分：`--users=alice,bob` 表示一个名叫 "alice,bob" 的用户。请重复该选项（`--users=alice --users=bob`）或使用 bash 花括号（`--users={alice,bob}`）。

## 1. 对象，以及一次登录如何被裁决

| 对象 | 是什么 | 谁使用 |
|---|---|---|
| 用户 | 带 UID/GID、Kerberos 主体 `alice@IDM.EXAMPLE.COM`、可选 SSH 密钥和 OTP 令牌的账户 | 一切 |
| 组 | POSIX 组（有 GID）、非 POSIX 组（仅用于授权）或外部组（存放 AD SID） | 文件权限、HBAC、sudo、应用 |
| 主机 / 主机组 | 已注册的机器；主机组把它们归在一起 | HBAC、sudo、automount、CA ACL |
| 服务 | 主机上某个服务的 Kerberos 主体（`HTTP/web01…`） | keytab、证书 |
| HBAC 规则 | 谁可以通过哪些 PAM 服务登录哪些主机 | 每台客户端上的 SSSD |
| sudo 规则 | 谁可以在哪些主机上以谁的身份运行哪些命令 | 每台客户端上的 SSSD + sudo |
| 角色 | 委派的 IdM 管理权限 | IdM 框架 |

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

SSSD、NSS 和 PAM 内部的完整流程见 [[linux-identity-sssd-nss-pam_zh|VI.I.01 Linux 身份：SSSD、NSS 与 PAM]]。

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

- **暂存用户**（`cn=staged users`）可以由外部预置系统通过 LDAP 创建，之后再激活。
- **保留的用户**保持其 UID 和历史，因此他们拥有的文件仍能对应到人。
- 锁定计数器按服务器单独保存（见[[freeipa-replicas-and-topology_zh#1. 哪些会复制，哪些不会|VI.E.04 复制]]）。

## 3. 组

```bash
ipa group-add hpc-users --desc="Cluster users"            # POSIX 组（获得 GID）
ipa group-add web-admins --nonposix                       # 没有 GID：仅用于应用授权
ipa group-add ad-hpc-users --external                     # 存放 AD SID（AD 信任）
ipa group-add-member hpc-users --users=alice --users=bob --groups=hpc-staff
ipa group-add-member-manager hpc-users --users=carol      # carol 可以管理成员关系
ipa group-show hpc-users
```

成员关系在 LDAP 中怎样存储（`member` 和 `memberOf`）、嵌套组以及组的一般类型，见[[ldap-users-and-groups_zh#2. 成员关系是引用|VI.G.16 LDAP 的用户与组第 2 至 5 节]]。

**自动成员**（automember）按属性把新条目放入组：

```bash
ipa automember-add --type=group hpc-users
ipa automember-add-condition --type=group hpc-users --key=mail --inclusive-regex='@example\.com$'
ipa automember-add --type=hostgroup compute
ipa automember-add-condition --type=hostgroup compute --key=fqdn --inclusive-regex='^node[0-9]+\.idm\.example\.com$'
ipa automember-rebuild --type=hostgroup --hosts=node01.idm.example.com   # 应用到已有条目
```

Kubernetes 节点主机组正是这样做的（见[[freeipa-client-enrollment_zh#3.3 IdM 对象（只需一次）|VI.E.05 客户端注册第 3.3 节]]）。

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

- 用户属于多个带策略的组时，**优先级数字最小**的策略生效。
- 额外的检查（`--maxrepeat`、`--maxsequence`、`--dictcheck`、`--usercheck`）使用 libpwquality。
- 到期日期在设置密码时计算，所以要在创建用户之前设定策略。
- 密码到期通知工具（`ipa-client-epn` 软件包、`ipa-epn.timer`）会在密码到期前给用户发邮件。
- 策略由 LDAP 和 Kerberos 共同执行（见 [[freeipa-ldap-and-kerberos_zh|VI.E.07 LDAP 与 Kerberos]]）。

## 6. 基于主机的访问控制（HBAC）

HBAC 决定**谁可以通过哪些服务登录哪些主机**（`sshd`、`login`、`sudo`、`su`、`gdm` …）。SSSD 在客户端上、在 PAM 的 *account* 步骤中评估这些规则。

我们的域安装时使用了 `--no-hbac-allow`，因此在有规则允许之前没有人能登录；`allow_admins` 规则在第一天就已创建（见[[freeipa-server-installation_zh#6. 第一天的设置|VI.E.03 服务器安装第 6 节]]）。不带该选项安装的域会有 `allow_all`，允许所有人登录所有地方：按第 4 步替换它。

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
- 保持 `allow_systemd-user` 启用：它让 `systemd --user` 会话能够启动。
- 在客户端上，`sudo sssctl user-checks alice` 显示 SSSD 的视角，包括 HBAC 的裁决。

## 7. sudo 规则

sudo 规则由 SSSD 传递给客户端。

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

- 只有当 **HBAC 也允许该用户在该主机上使用 `sudo` 服务**时，sudo 规则才生效。
- 有效期窗口：`ipa sudorule-mod slurm_ops --setattr sudonotafter=20271231235959Z`。

## 8. 委派管理（RBAC）

链条是 *权限*（一条 LDAP ACI）→ *特权*（一组权限）→ *角色*（一组特权）。角色可以分配给用户、组、主机、主机组、服务或系统账户。

```bash
ipa role-find                                               # 内置角色：helpdesk、User Administrator 等
ipa role-add-member "User Administrator" --groups=hpc-support
ipa role-add-member "Enrollment Administrator" --users=provisioner   # 可以注册主机
ipa privilege-find
ipa permission-find --right=write --type=user
```

- 自助服务规则（`ipa selfservice-*`）控制用户可以编辑自己条目中的哪些属性。
- 委派规则（`ipa delegation-*`）让一个组的成员编辑另一个组成员的属性。
- `admins` 组和 `ipaservers` 主机组的成员拥有（几乎）完全的控制权：两者都要保持精简。

## 9. 双因素、通行密钥与外部身份提供者

```bash
# OTP（TOTP/HOTP）。只设置了 "otp" 的用户在所有地方都必须使用 密码+OTP。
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

- 列出多种类型（`--user-auth-type=password --user-auth-type=otp`）时，用户可以任选其一。
- 至少要求 `admins` 组使用 OTP；应急用的 `admin` 账户密码离线保存。
- Rocky 10.2+ 可以在 GDM 登录界面上提供多种认证机制供选择（技术预览）。
- 反方向的关系（Keycloak *从* IdM 联合用户）见 [[sso-and-keycloak_zh|VI.H.02 SSO 与 Keycloak]]。

## 10. ID 视图

ID 视图为特定主机或主机组覆盖 POSIX 属性（UID、GID、shell、主目录、登录名），而不修改用户条目本身。适用于 UID 固定的旧系统。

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

- 我们的范围是 `1000000`–`1199999`（见[[freeipa-overview-and-planning_zh#5.1 安装程序设置（ipa-server-install 选项）|VI.E.01 参数表]]）。它不得与本地 UID、其他目录或共享存储上现有文件的属主重叠。
- 服务器在第一次创建条目时获得它那一份范围（DNA 范围）。移除唯一拥有 DNA 范围的服务器之前，先在另一台服务器上创建一个测试用户。
- UID 最大可到 2³²−2，但必须先执行 `ipa config-mod --addattr ipaconfigstring=SubID:Disable` 并删除从属 ID 范围：否则 32 位空间的上半部分保留给从属 ID。
