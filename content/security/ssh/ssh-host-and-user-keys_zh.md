---
title: "VI-D-01 主机密钥与用户密钥"
unlisted: true
permalink: infra/ssh_freeipa_and_kubernetes/ssh_host_and_user_keys_zh
---

[[ssh-host-and-user-keys_en|VI-D-01 English]] · [[security/ssh/index|VI-D SSH]] · [[identity-and-pki-overview_zh|VI-A-01 身份与 PKI 总览]]

SSH 是通过网络登录另一台电脑的工具，它**用两个不同的密钥对检查两件不同的事**：服务器是不是你要连的那台（它的**主机密钥**），以及你是不是你说的那个人（你的**用户密钥**、密码或 Kerberos 票据）。可以想成在门口见面：你看对方的工牌，对方也看你的。

这一篇讲一条 SSH 连接怎样建立、双方各自怎样获得信任、`known_hosts` 和 `authorized_keys` 有什么不同、计算集群（HPC）上用的其他办法（基于主机的登录、Kerberos、SSH 证书）、怎样排错，以及 SSH 和 TLS 有什么异同。

用 Ansible 在集群里分发密钥，见 [[ssh-key-mesh-for-ansible-and-hpc_zh|VI-D-03 面向 Ansible 与 HPC 的 SSH 密钥网格]]；基础构件见[[cryptography-fundamentals_zh|VI-A-02 密码学基础]]。单台机器上的日常设置（密钥登录、主机别名、agent、给 `sshd` 加固）见 [[linux-ssh-client-and-server_zh|VI-D-02 SSH 客户端与服务器]]。

![VI-A-05 海报 C 部分：一次 SSH 登录，步骤 S1 到 S9（英文）](pki_keys_signatures_certificates.svg)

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

上面海报的 C 部分画的是同一次登录，用的是它自己的步骤编号 S1 到 S9：先由服务器签名、客户端检查（S4、S5），再由用户签名、服务器检查（S7、S8）。

## 2. 会话建立的每一步

1. **TCP** 连接（默认端口 22）。
2. **交换版本**（`SSH-2.0-OpenSSH_10.2…`）和 `SSH_MSG_KEXINIT`。双方各自列出支持的密钥交换、主机密钥、加密和防篡改检查（MAC）方法；选用列表中第一个双方都支持的方法。OpenSSH 还会宣告 `kex-strict-*`，这是针对 Terrapin 攻击（CVE-2023-48795；OpenSSH ≥ 9.6）的“严格 KEX”修复。
3. **一次性（临时，ephemeral）密钥交换。**OpenSSH 10.2 首选 **`mlkem768x25519-sha256`**（为抵御将来的量子计算机而设计的混合方案），其次是 `sntrup761x25519-sha512`，再次是 `curve25519-sha256`（`ssh -G host | grep kexalgorithms` 可以看顺序）。客户端发出它的一次性份额。服务器回复自己的份额、**它的主机公钥 `K_S`**，以及**对交换摘要 `H` 的签名**。`H` 涵盖版本字符串、双方的 KEXINIT、`K_S`、双方的一次性份额和共享秘密。第一个 `H` 成为**会话 ID**。
4. **检查服务器。**客户端用 `K_S` 检查签名，并检查 `K_S` *对它连接的那个名字*是否受信任（`known_hosts`、`ssh_known_hosts`、`@cert-authority` 行、SSHFP，或者通过 SSSD 从 IdM 获取）。如果不匹配，连接就会停止（第 3 节）。
5. **`SSH_MSG_NEWKEYS`**：双方从共享秘密和 `H` 算出共用的加密密钥。默认的加密算法是 ChaCha20-Poly1305 和 AES-GCM。**从这里开始，一切都是加密的。**
6. **检查用户**（`ssh-userauth`）。用公钥时，客户端可以先询问服务器是否接受这把密钥，然后用用户的私钥对 `会话标识 ‖ 用户 ‖ 服务 ‖ 密钥` 签名。会话 ID 是唯一的，所以签名无法在另一次会话里重复使用。其他方式：`password`、`keyboard-interactive`（一次性验证码）、`gssapi-with-mic`（Kerberos）、`hostbased`（第 6 节）。
7. **权限和通道**（`ssh-connection`）：服务器检查账户（`authorized_keys` 及其选项、`AllowUsers`/`AllowGroups`、FreeIPA HBAC 这类 PAM 账户规则），然后打开 shell、命令或 SFTP 通道。会话密钥每隔一段时间会更换一次（rekey）。

长期使用的主机密钥和用户密钥**只负责签名**。会话用的密钥来自一次性交换，所以以后就算主机密钥或用户密钥被偷，也解不开录下来的会话（前向保密）。

## 3. 主机密钥：认证服务器

每台服务器每种算法各有一个主机密钥对，在安装时或第一次启动时生成（`ssh-keygen -A` 生成 RSA、ECDSA 和 Ed25519；OpenSSH 10 不再支持 DSA）。

```text
/etc/ssh/ssh_host_ed25519_key       # 私钥，仅 root 可读（部分发行版使用 ssh_keys 组）
/etc/ssh/ssh_host_ed25519_key.pub   # 公钥
/etc/ssh/ssh_host_ecdsa_key{,.pub}
/etc/ssh/ssh_host_rsa_key{,.pub}
```

客户端在这些地方找它信任的主机密钥：`~/.ssh/known_hosts`、整台机器共用的 `/etc/ssh/ssh_known_hosts`、`@cert-authority` 行（第 9 节）、用 DNSSEC 签过名的 **SSHFP** 记录（`VerifyHostKeyDNS yes`），以及在 FreeIPA 客户端上存在 IdM 里的主机密钥（第 8 节）。

如果这些地方都没有这台服务器的密钥（第一次连接时通常如此），客户端会给你看这把密钥的**指纹**（fingerprint，主机公钥的一个简短哈希），并问你类似这样的问题：

```text
The authenticity of host 'node01 (10.0.0.11)' can't be established.
ED25519 key fingerprint is SHA256:…
Are you sure you want to continue connecting (yes/no/[fingerprint])?
```

输入 `yes` 之前先核对指纹：用下面第一条命令在服务器控制台上看，或者通过另一条你信得过的渠道向管理员要。如果看都不看就接受，截住这第一次连接的攻击者就能换上自己的密钥，而你会把它当成可信的存下来。正确的密钥存好以后，再连接就不会再问了。

```bash
# 在服务器上（或其控制台）：权威指纹
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub

# 在客户端：发现一个密钥（这不是认证！）并打印其指纹用于比对
ssh-keyscan -t ed25519 node01 | ssh-keygen -lf -

# 查找 / 删除 known_hosts 条目（对哈希条目同样有效；非 22 端口写作 '[node01]:2222'）
ssh-keygen -F node01
ssh-keygen -R node01        # 仅在确认主机密钥是合法变更后执行
```

- `ssh-keyscan` 显示的是那个地址上*任何*应答方出示的密钥，而应答方可能是攻击者。信任之前，**拿指纹和一个你信得过的来源比对**（服务器控制台、安装输出、你的配置记录）。
- `StrictHostKeyChecking`：`yes` 拒绝不认识的密钥；`ask`（默认）询问你；`accept-new` 自动接受不认识的密钥（第一次见到就信任），但仍然**拒绝已改变的密钥**；`no` 关闭这项保护，永远不要用。
- **克隆镜像**：从同一个磁盘镜像复制出来、却没重新生成主机密钥的机器，全都共用一个主机密钥，所以其中任何一台（或任何拿到镜像的人）都能假扮其他几台。在第一次启动时生成新密钥：`rm /etc/ssh/ssh_host_*; ssh-keygen -A; systemctl restart sshd`。
- `REMOTE HOST IDENTIFICATION HAS CHANGED` 意味着重装、换了密钥、克隆镜像或攻击。先通过另一条独立渠道弄清是哪一种，然后 `ssh-keygen -R`，再加上核对过的新密钥。
- `UpdateHostKeys`（默认开启）让一台你已经信任的服务器，通过检查过的连接宣告*额外的或替换的*主机密钥，这让计划内的密钥更换变得容易。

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

服务器上的 `~/.ssh/authorized_keys` 列出允许**以这个账户**登录的公钥，就像门口的宾客名单。你可以更改它的位置，或者用 `AuthorizedKeysCommand`（FreeIPA 就这样做，第 8 节）或证书（第 9 节）代替它。私钥从不离开你的机器。

服务器不会把这份名单念给你听，也不会拿名单上的每把密钥来考你。你的客户端提出一把密钥，服务器在名单里找它，客户端再用签名证明自己持有配对的私钥（第 2 节第 6 步）。如果你有好几把密钥，客户端可能会一把接一把地试。只要有一把在名单上、签名也有效，就够了，除非服务器设置成还要别的证明。

**`authorized_keys` 选项**限制一把密钥能做什么。给脚本用的密钥一定要加：

```text
from="10.0.0.0/24",no-agent-forwarding,no-X11-forwarding ssh-ed25519 AAAA… cluster@node02
restrict,command="/usr/local/bin/backup-only" ssh-ed25519 AAAA… backup@nas
expiry-time="20270331" ssh-ed25519 AAAA… contractor@laptop
```

`restrict` 关掉所有转发和终端（PTY）分配，`from=` 限制连接可以从哪里来，`command=` 强制只能执行一条命令，`expiry-time=` 给普通密钥一个到期日。

**口令和脚本：**

- 人用的密钥和管理员密钥（包括 Ansible 控制机的密钥）应该设口令，并通过 `ssh-agent` 使用，或者放在 FIDO 安全密钥上。
- 节点之间的集群密钥（MPI、作业启动器）通常必须在无人值守时工作，所以往往没有口令。要用严格的权限、`from=` 限制、一个权限很少的单独账户，以及定期更换来弥补。
- **Agent 转发（`-A`）**让远程机器上任何有 root 权限的人，在你保持连接期间都能使用你的 agent。改用 `ProxyJump`（`ssh -J bastion node01`），它不需要转发。

## 5. `known_hosts` 与 `authorized_keys`

| 方面 | `known_hosts` | `authorized_keys` |
|---|---|---|
| 谁来读 | SSH **客户端**（基于主机的登录时服务器也读） | SSH **服务器** |
| 存放什么 | 受信任的**主机**公钥，按主机名 / IP 列出 | 允许进入某个账户的**用户**公钥，以及选项 |
| 回答什么问题 | “我连接的是正确的服务器吗？” | “这把密钥能以这个用户身份登录吗？有什么限制？” |
| 对应的私钥 | 那台服务器的主机私钥 | 那个用户的私钥 |
| 放在哪里 | `~/.ssh/known_hosts`、`/etc/ssh/ssh_known_hosts` | `~<user>/.ssh/authorized_keys`（可以改） |
| 出错时 | `Host key verification failed` 或“CHANGED”警告 | `Permission denied (publickey)` |

主机密钥不是登录密钥，用户密钥也不是服务器的身份证：把主机密钥放进 `authorized_keys`，不会让谁信任这台主机；把用户密钥放进 `known_hosts`，也不会让谁能登录。**例外是基于主机的登录**，见下文。

## 6. HPC 中常见的替代方案

| 方法 | 怎样工作 | 什么时候用 |
|---|---|---|
| **基于主机的登录** | 客户端*机器*用**它的主机密钥**签名，细节见下文 | 不用每人一把密钥，就能让**所有**用户在集群里免密码 SSH |
| **Kerberos / GSSAPI** | 用户用 Kerberos 票据登录（`gssapi-with-mic`） | 有 Kerberos 领域的地方，比如 FreeIPA 域（第 8 节） |
| **SSH 证书** | 第 9 节 | 机器很多，或者需要短期有效的登录凭据 |
| **每人一把密钥** | [[ssh-key-mesh-for-ansible-and-hpc_zh\|VI-D-03 SSH 密钥网格]] | 节点很少，或者每个节点必须有自己的身份 |

**基于主机的登录怎样工作。**客户端机器通过辅助程序 `ssh-keysign` 签名，这个程序带额外权限运行。服务器接受来自 `/etc/ssh/shosts.equiv` 所列机器、且主机密钥在它的 `/etc/ssh/ssh_known_hosts` 里的用户。双方都需要 `HostbasedAuthentication yes`，客户端还需要 `EnableSSHKeysign yes`。信任以机器为单位：一个节点被入侵，攻击者就能在上面冒充任何用户。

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
| `Host key verification failed` | 主机密钥不认识（用 `BatchMode`/严格模式时），或者这个名字不在 `known_hosts` 里 | 为**这个确切的名字 / 别名**加上*核对过的*密钥 |
| `REMOTE HOST IDENTIFICATION HAS CHANGED` | 重装、换了密钥、克隆镜像或攻击 | 通过另一条独立渠道核实，然后 `ssh-keygen -R`，再加上新密钥 |
| `Permission denied (publickey)` | 给错了密钥；密钥不在**这个账户**的 `authorized_keys` 里；`from=` 不匹配；**StrictModes**（主目录、`.ssh` 或文件能被组或所有人写）；SELinux 标签；FreeIPA 机器上 HBAC 拒绝了 | 客户端用 `ssh -vvv`，**服务器端看 `journalctl`**（客户端从不显示原因），比如 *bad ownership or modes for directory …* |
| `Too many authentication failures` | agent 在找到正确的密钥之前尝试了太多把密钥（`MaxAuthTries`） | `-i key -o IdentitiesOnly=yes` |
| `WARNING: UNPROTECTED PRIVATE KEY FILE!` | 别人能读这把私钥 | `chmod 600 ~/.ssh/id_*`（`.pub` 保持 644） |
| `no matching host key type found` / `no matching key exchange method` | 对方只支持已经被移除的方法（SHA-1 的 `ssh-rsa`、DSA、旧的 DH 组） | 升级对方。重新打开一个旧方法，只能是针对一台机器的临时例外 |
| `Connection refused` / 超时 | sshd 没在运行、端口不对、防火墙、路由：这时连密钥都还没检查 | `systemctl status sshd`、`ss -tlnp`、防火墙规则 |

能预防上面大多数问题的安全规则：

- **权限**：`~/.ssh` 为 `0700`；私钥 `0600`；`authorized_keys` 为 `0600`（或 `0644`），属主是这个用户。主目录和它上面的每一级目录都不能让组或所有人写（`StrictModes`）。改任何东西之前先用 `namei -l` 看一下。
- **绝不要为了让脚本能运行就关掉主机密钥检查**（`StrictHostKeyChecking=no`、`ANSIBLE_HOST_KEY_CHECKING=False`）。应该正确地建立初始信任（[[ssh-key-mesh-for-ansible-and-hpc_zh#4. 阶段 0：建立初始信任|VI-D-03 阶段 0]]）。
- **每个人或每项任务一把密钥**；按计划更换；一旦泄露马上删掉。
- **算法**：OpenSSH 10 已经去掉了 DSA；`ssh-rsa`（SHA-1）签名默认关闭，但 RSA *密钥*仍然可以配合 `rsa-sha2-256/512` 使用。

## 8. FreeIPA 域中的 SSH

在用 `ipa-client-install` 加入域的机器上（[[freeipa-client-enrollment_zh|VI-E-05 客户端注册]]），OpenSSH 和 IdM 集成在一起：

- 加入域的机器的**主机密钥**存在 IdM 里，SSSD 把它们交给 SSH 客户端，所以用户不用在第一次连接时手动接受。
- **用户公钥**可以存在 IdM 里（`ipa user-mod alice --sshpubkey="$(cat ~/.ssh/id_ed25519.pub)"`），SSSD 通过 `AuthorizedKeysCommand /usr/bin/sss_ssh_authorizedkeys` 把它们交给 sshd；谁都不用去改 `authorized_keys` 文件。
- **Kerberos 单点登录**：有票据（`kinit`）的用户用 `gssapi-with-mic` 登录，不用输密码。
- **谁能登录，仍由 HBAC 规则决定**，SSSD 在 PAM 的账户检查那一步检查这些规则（[[freeipa-users-groups-and-policy_zh|VI-E-06 访问策略]]）。

完整的登录路径（NSS、PAM、SSSD、Kerberos）在 [[linux-identity-sssd-nss-pam_zh|VI-I-01 Linux 身份：SSSD、NSS 与 PAM]] 里有逐步的图解。

## 9. SSH 证书

普通的 OpenSSH 密钥登录不需要 CA：每把密钥都单独信任。OpenSSH 还有**自己的证书格式**，它不是 X.509（更简单：没有证书链，附加内容很少）。你不用把每把密钥加进每份宾客名单，而是信任一个签发者，很像酒店前台信任它自己发出的任何一张房卡。[VI-A-03 密码学、S/MIME 与 SSH 密钥](cryptography_ssh_workflow_a3.svg) 的面板 ⑥ 画的就是这个，旁边还有第 7 节排错表的简短版。

| 特性 | X.509 PKI | 普通 SSH 密钥信任 | OpenSSH 证书 |
|---|---|---|---|
| 常见用途 | TLS、S/MIME、代码签名 | SSH，小规模 | SSH，大规模 |
| 身份 | CA 签名的证书里的 Subject/SAN | 密钥本身 | SSH CA 签名的证书里的 **principal**（用户名 / 主机名） |
| 你信任什么 | 装好的根 CA | 每一把单独的主机密钥 / 用户密钥 | 一个 SSH CA 公钥：`known_hosts` 里的 `@cert-authority`；`sshd_config` 里的 `TrustedUserCAKeys` |
| 证书链 | 根 → 中间 → 叶 | 无 | 无：只有一级 CA |
| 过期 | `notAfter` | 默认没有；可以用 `expiry-time=` 选项 | 一个有起止时间的有效期（`-V`），用户证书通常是几小时或几天 |
| 吊销 | CRL / OCSP | 删掉那一行 | **KRL**（`sshd_config` 里的 `RevokedKeys`） |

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

只有 `@cert-authority` 这一行的客户端，可以用用户证书登录一台出示主机证书的服务器；服务器日志里记着 `Accepted certificate ID "cluster-user-cert" … signed by ED25519 CA`。

SSH 证书让你不用分发每一把主机密钥和用户密钥。但它们**不能**取代账户权限（principal 必须与账户匹配），也不能免去对 CA 密钥的保护（用户 CA 一旦被盗，攻击者就能为每个 principal 伪造登录凭据），也不能免去吊销证书的计划。

## 10. SSH 与 TLS 对照

SSH 和 [[tls-handshake-and-verification_zh|VI-B-01 TLS]] 用同样的三种零件保护连接：一次性密钥交换让双方得到一个共享秘密，签名证明服务器持有自己的私钥，之后的数据由快速的共享密钥加密来保护。两者的区别在于客户端怎样决定信任哪把服务器密钥，以及由谁来让用户登录。

| 问题 | SSH | 使用服务器证书的 TLS |
|---|---|---|
| 客户端信任哪把服务器密钥？ | 存在 `known_hosts` 里的那把，最好是你核对过指纹的（第 3 节） | 服务器证书里的那把，前提是证书上写着这台服务器的名字，并且能追溯到客户端信任的 CA |
| 服务器怎样证明自己持有私钥？ | 用主机私钥对交换哈希 `H` 签名 | 用和证书配对的私钥对握手记录签名（`CertificateVerify`） |
| 会话密钥从哪里来？ | 一次性密钥交换，比如 `mlkem768x25519-sha256` | 一次性密钥交换，比如 `X25519MLKEM768` |
| 之后的数据由什么保护？ | 带防篡改检查的共享密钥加密，比如 ChaCha20-Poly1305 或 AES-GCM | 一样 |
| 用户怎样登录？ | 在 SSH 里完成：用 `authorized_keys` 里列出的密钥、密码或 Kerberos | 通常在应用里完成：用密码、令牌或 LDAP 绑定。双向 TLS 时，客户端也要出示证书 |

SSH 证书（第 9 节）让 SSH 更接近 TLS 的做法：客户端信任一个签发者，而不是逐个信任主机密钥。

## 11. 小结

```text
SSH 主机密钥   = 服务器身份            → 客户端的 known_hosts / @cert-authority / 经 SSSD 从 IdM 获取
SSH 用户密钥   = 用户登录身份          → 服务器的 authorized_keys（带选项）/ 经 SSSD 从 IdM 获取
握手           = 临时交换 + 主机密钥对交换哈希签名 → 会话密钥
用户认证       = 用户密钥对会话标识签名（不可重放）；或密码、OTP、Kerberos
基于主机的认证 = 客户端机器的主机密钥认证用户（HPC 的例外情况）
SSH 证书       = SSH CA 签名的密钥，带 principal 和有效期；取代逐个分发密钥
```
