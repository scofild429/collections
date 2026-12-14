---
title: "VI.D.01 SSH：主机密钥、用户密钥与 SSH 证书"
unlisted: true
permalink: infra/ssh_freeipa_and_kubernetes/ssh_host_and_user_keys_zh
---

[[ssh-host-and-user-keys_en|VI.D.01 English]] · [[security/access/ssh/index|VI.D.00 SSH]] · [[identity-and-pki-overview_zh|VI.A.01 身份与 PKI 总览]]

SSH 用**两个不同的密钥对认证两件不同的事**：服务器（主机密钥）和用户（用户密钥、密码或 Kerberos 票据）。本篇解释 SSH 会话如何建立、双方各自如何获得信任、`known_hosts` 与 `authorized_keys` 的区别、HPC 中常用的替代方案（基于主机的认证、Kerberos、SSH 证书）以及排错方法。用 Ansible 在集群中分发密钥，见 [[ssh-key-mesh-for-ansible-and-hpc_zh|VI.D.03 面向 Ansible 与 HPC 的 SSH 密钥网格]]；基础原语见[[cryptography-fundamentals_zh|VI.A.02 密码学基础]]。单台机器上日常的客户端与服务器设置（密钥登录、主机别名、agent、`sshd` 加固）见 [[linux-ssh-client-and-server_zh|VI.D.02 SSH 客户端与服务器]]。

![VI.A.03 海报面板 ⑥（SSH 的两种身份）和面板 ⑨（SSH 证书与排错）（英文）](cryptography_ssh_workflow_a3.svg)

## 1. 两种身份

```text
SSH 客户端                                                     SSH 服务器
  用户私钥     (~/.ssh/id_ed25519)                               主机私钥        (/etc/ssh/ssh_host_*_key)
  known_hosts （受信任的主机公钥）                               authorized_keys（每个账户允许的用户公钥）

  ① TCP 连接、版本字符串、KEXINIT（算法协商）
  ② 临时密钥交换（mlkem768x25519 / curve25519）─────► │
    │◄──── 服务器的临时份额 + 主机公钥 + 对交换哈希 H 的签名
  ③ 客户端：验证签名，在 known_hosts 中查找主机密钥 ✔（否则中止/询问）
  ④ NEWKEYS ═════════════ 此后传输全部加密（AEAD 会话密钥）═════════════
  ⑤ 用户认证（在加密通道内）：用用户私钥签名(session-id ‖ 请求) ─►
    │                                     服务器：该密钥在此用户的 authorized_keys 中吗？签名有效吗？
  ⑥ 通道：shell / exec / sftp / 端口转发，全部使用会话密钥
```

## 2. 会话建立的每一步

1. **TCP** 连接（默认端口 22）。
2. **交换版本**（`SSH-2.0-OpenSSH_10.2…`）和 `SSH_MSG_KEXINIT`。双方列出各自支持的密钥交换、主机密钥、加密和 MAC 算法；第一个双方都支持的条目胜出。OpenSSH 还会通告 `kex-strict-*`，即针对 Terrapin 攻击（CVE-2023-48795；OpenSSH ≥ 9.6）的“严格 KEX”措施。
3. **临时密钥交换。** OpenSSH 10.2 首选 **`mlkem768x25519-sha256`**（混合后量子），其次是 `sntrup761x25519-sha512`，再次是 `curve25519-sha256`（`ssh -G host | grep kexalgorithms` 可查看顺序）。客户端发送临时份额；服务器回复自己的份额、**主机公钥 `K_S`** 以及**对交换哈希 `H` 的签名**。`H` 涵盖版本字符串、双方的 KEXINIT、`K_S`、双方临时份额和共享秘密。第一个 `H` 成为**会话标识**。
4. **主机认证。** 客户端用 `K_S` 验证签名，并检查 `K_S` *对于它所连接的名字*是否受信任（`known_hosts`、`ssh_known_hosts`、`@cert-authority` 行、SSHFP，或通过 SSSD 从 IdM 获取）。不匹配则中止连接（第 3 节）。
5. **`SSH_MSG_NEWKEYS`**：双方从共享秘密和 `H` 派生对称密钥。默认加密算法为 ChaCha20-Poly1305 和 AES-GCM。**此后一切都是加密的。**
6. **用户认证**（`ssh-userauth`）。使用公钥时，客户端可以先询问某个密钥是否可接受，然后用用户私钥对 `会话标识 ‖ 用户 ‖ 服务 ‖ 密钥` 签名。会话标识是唯一的，因此签名无法重放到别的会话。其他方式：`password`、`keyboard-interactive`（OTP）、`gssapi-with-mic`（Kerberos）、`hostbased`（第 6 节）。
7. **授权与通道**（`ssh-connection`）：服务器检查账户（`authorized_keys` 及其选项、`AllowUsers`/`AllowGroups`、FreeIPA HBAC 等 PAM 账户规则），然后打开 shell、exec 或 SFTP 通道。密钥会定期更新（rekey）。

长期的主机密钥和用户密钥**只负责签名**。会话密钥来自临时交换，所以日后主机密钥或用户密钥被盗，也无法解密录下的会话（前向保密）。

## 3. 主机密钥：认证服务器

每台服务器为每种算法各有一个主机密钥对，在安装或首次启动时生成（`ssh-keygen -A` 生成 RSA、ECDSA 和 Ed25519；OpenSSH 10 已不再支持 DSA）。

```text
/etc/ssh/ssh_host_ed25519_key       # 私钥，仅 root 可读（部分发行版使用 ssh_keys 组）
/etc/ssh/ssh_host_ed25519_key.pub   # 公钥
/etc/ssh/ssh_host_ecdsa_key{,.pub}
/etc/ssh/ssh_host_rsa_key{,.pub}
```

客户端从这些地方获得受信任的主机密钥：`~/.ssh/known_hosts`、系统级的 `/etc/ssh/ssh_known_hosts`、`@cert-authority` 行（第 9 节）、经 DNSSEC 签名的 **SSHFP** 记录（`VerifyHostKeyDNS yes`），以及 FreeIPA 客户端上存于 IdM 的主机密钥（第 8 节）。

```bash
# 在服务器上（或其控制台）：权威指纹
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub

# 在客户端：发现一个密钥（这不是认证！）并打印其指纹用于比对
ssh-keyscan -t ed25519 node01 | ssh-keygen -lf -

# 查找 / 删除 known_hosts 条目（对哈希条目同样有效；非 22 端口写作 '[node01]:2222'）
ssh-keygen -F node01
ssh-keygen -R node01        # 仅在确认主机密钥是合法变更后执行
```

- `ssh-keyscan` 显示的是*某个*在该地址应答的东西所出示的密钥，它可能是攻击者。信任之前，**把指纹与权威来源比对**（服务器控制台、部署输出、配置管理记录）。
- `StrictHostKeyChecking`：`yes` 拒绝未知密钥；`ask`（默认）询问用户；`accept-new` 静默接受未知密钥（首次使用即信任），但仍**拒绝已变化的密钥**；`no` 关闭保护，绝不应使用。
- **克隆镜像**：从同一磁盘镜像克隆、却没有重新生成主机密钥的节点共享同一个主机密钥，任一节点（或任何拿到镜像的人）都能冒充其他节点。应在首次启动时重新生成：`rm /etc/ssh/ssh_host_*; ssh-keygen -A; systemctl restart sshd`。
- `REMOTE HOST IDENTIFICATION HAS CHANGED` 意味着重装、密钥轮换、克隆镜像或攻击。先通过独立渠道弄清是哪一种，再执行 `ssh-keygen -R` 并添加核实后的新密钥。
- `UpdateHostKeys`（默认开启）允许已受信任的服务器通过已认证的连接通告*新增或轮换后*的主机密钥，使计划内的轮换更顺畅。

## 4. 用户密钥：认证用户

```bash
# 生成带口令的用户密钥对（以 bcrypt KDF 加密存储）
ssh-keygen -t ed25519 -C "alice@laptop" -f ~/.ssh/id_ed25519
#   硬件密钥替代方案（FIDO2 令牌）：ssh-keygen -t ed25519-sk

# 借助现有登录方式（如密码）安装公钥。
# 这次首次连接就是接受主机密钥的时刻，所以现在就核对指纹。
ssh-copy-id -i ~/.ssh/id_ed25519.pub user@node01

# 只用这个密钥连接（避免 agent 逐个尝试它持有的所有密钥）
ssh -i ~/.ssh/id_ed25519 -o IdentitiesOnly=yes user@node01
```

服务器上的 `~/.ssh/authorized_keys` 列出允许**以该账户**登录的公钥。其位置可以修改，也可以用 `AuthorizedKeysCommand`（FreeIPA 就这样做，第 8 节）或证书（第 9 节）取代。私钥从不传输。

**`authorized_keys` 选项**可以限制密钥能做什么，对自动化密钥必不可少：

```text
from="10.0.0.0/24",no-agent-forwarding,no-X11-forwarding ssh-ed25519 AAAA… cluster@node02
restrict,command="/usr/local/bin/backup-only" ssh-ed25519 AAAA… backup@nas
expiry-time="20270331" ssh-ed25519 AAAA… contractor@laptop
```

`restrict` 关闭所有转发和 PTY 分配，`from=` 限制来源地址，`command=` 强制只执行一条命令，`expiry-time=` 让普通密钥到期失效。

**口令与自动化：**

- 交互式密钥和管理员密钥（包括 Ansible 控制机密钥）应设置口令并通过 `ssh-agent` 使用，或存放在 FIDO 令牌中。
- 节点间的集群密钥（MPI、作业启动器）通常必须无交互工作，因此常常不加密。要用严格的权限、`from=` 限制、专用的非特权账户和定期轮换来弥补。
- **Agent 转发（`-A`）**让远程主机上拥有 root 权限的任何人在你连接期间都能使用你的 agent。优先使用 `ProxyJump`（`ssh -J bastion node01`），它不需要转发。

## 5. `known_hosts` 与 `authorized_keys`

| 方面 | `known_hosts` | `authorized_keys` |
|---|---|---|
| 由谁读取 | SSH **客户端**（基于主机的认证时服务器也读） | SSH **服务器** |
| 内容 | 受信任的**主机**公钥，按主机名 / IP 索引 | 某个账户允许的**用户**公钥及选项 |
| 回答的问题 | “我连的是正确的服务器吗？” | “这个密钥能否以该用户身份登录？有哪些限制？” |
| 对应的私钥 | 该服务器的主机私钥 | 该用户的私钥 |
| 位置 | `~/.ssh/known_hosts`、`/etc/ssh/ssh_known_hosts` | `~<user>/.ssh/authorized_keys`（可配置） |
| 出错时 | `Host key verification failed` 或“CHANGED”警告 | `Permission denied (publickey)` |

主机密钥不是登录密钥，用户密钥也不是主机身份：把主机密钥放进 `authorized_keys` 不会建立主机信任，把用户密钥放进 `known_hosts` 也不会授权登录。**例外是基于主机的认证**，见下文。

## 6. HPC 中常见的替代方案

| 方法 | 工作方式 | 适用场景 |
|---|---|---|
| **基于主机的认证** | 客户端*机器*用**它的主机密钥**签名（通过 setuid 辅助程序 `ssh-keysign`）。服务器接受来自 `/etc/ssh/shosts.equiv` 所列主机、且主机密钥在其 `/etc/ssh/ssh_known_hosts` 中的用户。双方都需 `HostbasedAuthentication yes`，客户端还需 `EnableSSHKeysign yes` | 无需每用户密钥即可让**所有**用户在集群内免密 SSH。信任按机器计算：一个节点被攻陷，就能冒充其上的任何用户 |
| **Kerberos / GSSAPI** | 用户用 Kerberos 票据认证（`gssapi-with-mic`） | 已有 Kerberos 领域的站点，如 FreeIPA 域（第 8 节） |
| **SSH 证书** | 第 9 节 | 大规模集群和短期凭据 |
| **每用户密钥** | [[ssh-key-mesh-for-ansible-and-hpc_zh\|VI.D.03 SSH 密钥网格]] | 节点很少，或需要明确的每节点身份 |

## 7. 故障排查

客户端：

```bash
ssh -vvv user@node01                                                  # 协商过程、提供的密钥、认证失败原因
ssh -o BatchMode=yes -o StrictHostKeyChecking=yes user@node01 true    # 非交互式检查
ssh -G user@node01 | grep -Ei 'identityfile|kexalgorithms|stricthostkeychecking|user '
ssh-keygen -lf ~/.ssh/id_ed25519.pub                                  # 你的密钥指纹
ssh-add -l                                                            # agent 当前持有的密钥
```

服务器端（需要管理员权限）：

```bash
sudo sshd -t                        # sshd_config 语法检查
sudo sshd -T | grep -Ei 'pubkey|authorizedkeys|strictmodes|passwordauth|hostbased|gssapi'
sudo journalctl -u sshd -e          # Rocky/RHEL（Debian/Ubuntu：-u ssh）
namei -l ~user/.ssh/authorized_keys # 路径上每个目录的属主和权限
sudo restorecon -Rv ~user/.ssh      # SELinux：修复文件标签
```

| 现象 | 最可能的原因 | 解决办法 |
|---|---|---|
| `Host key verification failed` | 主机密钥未知（使用 `BatchMode`/严格模式时），或该名字不在 `known_hosts` 中 | 为**这个确切的名字 / 别名**添加*核实过的*密钥 |
| `REMOTE HOST IDENTIFICATION HAS CHANGED` | 重装、密钥轮换、克隆镜像或攻击 | 带外核实，然后 `ssh-keygen -R`，再添加新密钥 |
| `Permission denied (publickey)` | 提供了错误的密钥；密钥不在**该账户**的 `authorized_keys` 中；`from=` 不匹配；**StrictModes**（主目录、`.ssh` 或文件对组/其他人可写）；SELinux 标签；FreeIPA 主机上的 HBAC 拒绝 | 客户端 `ssh -vvv`，**服务器端看 `journalctl`**（客户端从不说明原因），如 *bad ownership or modes for directory …* |
| `Too many authentication failures` | agent 在正确密钥之前提供了太多密钥（`MaxAuthTries`） | `-i key -o IdentitiesOnly=yes` |
| `WARNING: UNPROTECTED PRIVATE KEY FILE!` | 私钥对其他人可读 | `chmod 600 ~/.ssh/id_*`（`.pub` 保持 644） |
| `no matching host key type found` / `no matching key exchange method` | 对端只支持已移除的算法（SHA-1 的 `ssh-rsa`、DSA、旧 DH 组） | 升级对端。启用旧算法只能是临时的、针对单台主机的例外 |
| `Connection refused` / 超时 | sshd 未运行、端口错误、防火墙、路由：发生在检查任何密钥之前 | `systemctl status sshd`、`ss -tlnp`、防火墙规则 |

能预防上述大多数问题的安全规则：

- **权限**：`~/.ssh` 为 `0700`；私钥 `0600`；`authorized_keys` 为 `0600`（或 `0644`），属主为该用户。主目录及其每一级父目录都不得对组或其他人可写（`StrictModes`）。修改前先用 `namei -l` 检查。
- **绝不为了让自动化跑通而关闭主机密钥验证**（`StrictHostKeyChecking=no`、`ANSIBLE_HOST_KEY_CHECKING=False`）。应正确地建立初始信任（[[ssh-key-mesh-for-ansible-and-hpc_zh#4. 阶段 0：建立初始信任|VI.D.03 阶段 0]]）。
- **每个身份和角色使用独立密钥**；按计划轮换；一旦泄露立即删除。
- **算法**：OpenSSH 10 已移除 DSA；`ssh-rsa`（SHA-1）签名默认禁用，但 RSA *密钥*仍可配合 `rsa-sha2-256/512` 使用。

## 8. FreeIPA 域中的 SSH

在用 `ipa-client-install` 注册的主机上（见[[freeipa-client-enrollment_zh|VI.E.05 客户端注册]]），OpenSSH 与 IdM 连在一起：

- 已注册主机的**主机密钥**存放在 IdM 中，SSSD 把它们提供给 SSH 客户端，用户无需在首次连接时手工接受。
- **用户公钥**可以存放在 IdM 中（`ipa user-mod alice --sshpubkey="$(cat ~/.ssh/id_ed25519.pub)"`），由 SSSD 通过 `AuthorizedKeysCommand /usr/bin/sss_ssh_authorizedkeys` 提供给 sshd，无需编辑任何 `authorized_keys` 文件。
- **Kerberos 单点登录**：持有票据（`kinit`）的用户通过 `gssapi-with-mic` 登录，无需输入密码。
- **访问仍由 HBAC 规则决定**，SSSD 在 PAM 账户检查时评估这些规则（见[[freeipa-users-groups-and-policy_zh|VI.E.06 访问策略]]）。

完整的登录路径（NSS、PAM、SSSD、Kerberos）在 [[linux-identity-sssd-nss-pam_zh|VI.I.01 Linux 身份：SSSD、NSS 与 PAM]] 中逐步画出。

## 9. SSH 证书

普通的 OpenSSH 密钥认证不需要 CA：密钥逐个被信任。OpenSSH 还有**自己的证书格式**，它不是 X.509（更简单：没有证书链，扩展很少）。

| 特性 | X.509 PKI | 普通 SSH 密钥信任 | OpenSSH 证书 |
|---|---|---|---|
| 典型用途 | TLS、S/MIME、代码签名 | SSH，小规模 | SSH，大规模 |
| 身份 | CA 签名证书中的 Subject/SAN | 密钥本身 | SSH CA 签名证书中的 **principal**（用户名 / 主机名） |
| 信任锚 | 已安装的根 CA | 逐个主机密钥 / 用户密钥 | 一个 SSH CA 公钥：`known_hosts` 中的 `@cert-authority`；`sshd_config` 中的 `TrustedUserCAKeys` |
| 证书链 | 根 → 中间 → 叶 | 无 | 无：只有一级 CA |
| 有效期 | `notAfter` | 默认无；可用 `expiry-time=` 选项 | 有效区间（`-V`），用户证书通常为数小时或数天 |
| 吊销 | CRL / OCSP | 删除那一行 | **KRL**（`sshd_config` 中的 `RevokedKeys`） |

```bash
# 两个独立的 CA（生产环境中离线保存 / 放进 HSM）
ssh-keygen -t ed25519 -f host_ca -C host-ca
ssh-keygen -t ed25519 -f user_ca -C user-ca

# 为 node01 签发主机证书（-h），有效期 52 周，涵盖客户端使用的每个名字
ssh-keygen -s host_ca -I node01-host -h -n node01,node01.cluster.local,10.0.0.11 \
  -V +52w /etc/ssh/ssh_host_ed25519_key.pub         # -> ssh_host_ed25519_key-cert.pub
#   sshd_config：   HostCertificate /etc/ssh/ssh_host_ed25519_key-cert.pub
#   客户端 known_hosts（取代逐台主机的条目）：
#   @cert-authority *.cluster.local,node0* ssh-ed25519 AAAA…host-ca

# 为 principal "cluster" 签发用户证书，有效期 1 天
ssh-keygen -s user_ca -I cluster-user-cert -n cluster -V +1d ~/.ssh/id_ed25519.pub
#   sshd_config：   TrustedUserCAKeys /etc/ssh/user_ca.pub

ssh-keygen -L -f ~/.ssh/id_ed25519-cert.pub     # 查看 principal 和有效期
```

只有 `@cert-authority` 一行的客户端，可以用用户证书登录出示主机证书的服务器；服务器日志记录 `Accepted certificate ID "cluster-user-cert" … signed by ED25519 CA`。

SSH 证书省去了分发每个主机密钥和用户密钥的麻烦，但**不能**取代账户级授权（principal 必须映射到账户），也不能免除保护 CA 密钥的需要（用户 CA 被盗就能为任何 principal 铸造登录凭据），更不能省掉吊销规划。

## 10. 小结

```text
SSH 主机密钥   = 服务器身份            → 客户端的 known_hosts / @cert-authority / 经 SSSD 从 IdM 获取
SSH 用户密钥   = 用户登录身份          → 服务器的 authorized_keys（带选项）/ 经 SSSD 从 IdM 获取
握手           = 临时交换 + 主机密钥对交换哈希签名 → 会话密钥
用户认证       = 用户密钥对会话标识签名（不可重放）；或密码、OTP、Kerberos
基于主机的认证 = 客户端机器的主机密钥认证用户（HPC 的例外情况）
SSH 证书       = SSH CA 签名的密钥，带 principal 和有效期；取代逐个分发密钥
```
