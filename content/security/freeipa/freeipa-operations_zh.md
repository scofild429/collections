---
title: "VI-E-10 FreeIPA 运维"
unlisted: true
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_operations_zh
---

[[freeipa-operations_en|VI-E-10 English]] · [[security/freeipa/index|VI-E FreeIPA]] · [[identity-and-pki-overview_zh|VI-A-01 身份与 PKI 总览]]

这一篇讲 `idm.example.com` 的 IdM 服务器装好之后的日常运行：启动和停止服务、打开网页界面、备份和恢复、监控各项状态、安装更新、用 Ansible 自动化，以及排查问题。和证书有关的工作（续期、`ipa-cert-fix`、监控到期日）见[[freeipa-certificate-authority_zh|VI-E-08 证书颁发机构]]；添加和移除服务器见[[freeipa-replicas-and-topology_zh|VI-E-04 副本与拓扑]]。

## 1. 服务：启动、停止、状态

通过 systemd 单元 `ipa` 控制整台服务器，它会按正确的顺序启动和停止各个部分，并执行还没做的设置升级。用 `ipactl` 来**查看**它。

```bash
sudo systemctl restart ipa          # 整台服务器，顺序正确（也可以 start / stop）
sudo ipactl status                  # 各组件状态
```

```text
Directory Service: RUNNING
krb5kdc Service: RUNNING
kadmin Service: RUNNING
named Service: RUNNING            （仅集成 DNS）
httpd Service: RUNNING
ipa-custodia Service: RUNNING
pki-tomcatd Service: RUNNING      （仅 CA 服务器）
smb Service / winbind Service     （仅 AD 信任）
ipa-otpd Service: RUNNING
ipa-dnskeysyncd Service: RUNNING  （仅集成 DNS）
```

只有手动改了某个部分的设置之后，才单独重启那一个部分：

```bash
sudo systemctl restart dirsrv@IDM-EXAMPLE-COM.service
sudo systemctl restart pki-tomcatd@pki-tomcat.service
sudo systemctl restart sssd.service       # SSSD 不会自己重新读取 sssd.conf
```

- 改了影响 ID 范围的东西之后，重启服务器。
- 应急开关：`ipactl start --ignore-service-failures`（能启动的先启动，比如 CA 坏了时先把 LDAP 启动起来）和 `ipactl restart --force`。

## 2. 命令行与 Web UI

### 2.1 `ipa` 命令

```bash
ipa help topics              # 主题列表（user、group、cert、dns、hbac 等）
ipa help user                # 某个主题下的命令
ipa user-add --help          # 某个命令的选项
ipa user-find --all --raw    # 所有属性，并显示其 LDAP 名称
ipa -v user-show alice       # -v / -vv：显示哪台服务器响应以及 RPC 调用
ipa --force-server=ipa02.idm.example.com user-find   # 与指定的一台服务器通信
```

默认情况下，搜索最多返回 100 条，2 秒后停止：

```bash
ipa config-show | grep -i 'search'
ipa config-mod --searchrecordslimit=500 --searchtimelimit=5     # 全局
ipa user-find --sizelimit=2000 --timelimit=30                   # 单次查询
```

每个用户运行 `ipa` 命令时出的错，记录在 `~/.ipa/log/cli.log` 里。

### 2.2 访问 Web UI

**URL：**`https://ipa01.idm.example.com/ipa/ui/`（或 `ipa02`、`ipa03`：每台服务器显示的数据都一样）。

| 你需要什么 | 怎样检查 |
|---|---|
| 名字能查到 | `dig +short ipa01.idm.example.com` |
| 443 端口连得上（你的网络在防火墙的 `idm` 区域里） | `curl -sS -o /dev/null -w '%{http_code}\n' https://ipa01.idm.example.com/ipa/ui/` 返回 `200` |
| 浏览器信任 IdM 根 CA | 加入域的机器整机都信任它；Firefox 可能需要你手动导入（见下文） |
| 你用的是服务器的**完整名字（FQDN）和 443 端口** | 不用 IP 地址、不用别名、不用其他端口 |

必须用完整名字，原因有三个：服务器会把其他主机名重定向到它的完整名字上；API 会拒绝 `Referer` 头不以 `https://<服务器 FQDN>/ipa` 开头的请求（为了防止伪造请求，也就是 CSRF）；TLS 证书里也只写了完整名字。

**登录：**

- **密码表单：**`alice-adm`（或 `admin`）加密码，打开了双因素时再加一次性验证码。普通用户看到的是自己的页面（密码、SSH 密钥、一次性验证码令牌）。
- **Kerberos 单点登录：**先 `kinit alice-adm`，然后在 Firefox 的 `about:config` 里设置 `network.negotiate-auth.trusted-uris` = `.idm.example.com`；Chrome/Chromium 则用 `--auth-server-allowlist="*.idm.example.com"` 启动。如果被 snap 沙箱挡住了，就用密码表单。
- **把根 CA 导入 Firefox：**先核对指纹（[[freeipa-certificate-authority_zh#5. 建立对 IdM CA 的初始信任|VI-E-08 建立初始信任]]），然后 设置 → 隐私与安全 → 证书 → 查看证书 → 证书颁发机构 → 导入，并勾选“信任由此证书颁发机构来标识网站”。

**从服务器网络外面访问**时，通过跳板机（网关机器）用 SOCKS 代理。这样浏览器仍然通过 443 端口连接服务器真正的完整名字：

```bash
ssh -D 1080 -N you@bastion.example.com
# Firefox：设置 -> 网络设置 -> 手动代理：SOCKS 主机 127.0.0.1，端口 1080，
#          SOCKS v5，并勾选“使用 SOCKS v5 时代理 DNS 查询”
```

`ssh -L 8443:ipa01.idm.example.com:443` 这样的端口转发**不行**：API 会拒绝 `https://…:8443` 这个 Referer。

## 3. 备份

### 3.1 策略

| 层次 | 防的是什么 | 我们的设置 |
|---|---|---|
| 三台服务器都带 CA（互为副本） | 少了一台服务器 | 第一道防线：少掉的服务器**用一个新副本替换**，绝不恢复 |
| `ipa-backup --data --online` | 一个错误的修改被复制到了所有地方（删了用户、规则坏了） | `ipa03`，每晚 02:30，加密 |
| `ipa-backup`（完整） | 失去所有 CA 服务器 | `ipa03`，每周日 01:00，加密；备份时 `ipa03` 上的 IdM 会停几分钟，这期间客户端会换到其他服务器 |
| 存在别处的副本 | 失去 `ipa03` 或它的存储 | `rsync` 到 `backup01`；本地保留 14 天 |
| `ipa03` 的 Proxmox 备份（stop 模式） | 失去一切 | 每周 |
| 恢复测试 | 从来没测过的备份 | 每三个月一次，在一个隔开的网络里 |

如果**失去了一切**，也就是所有 CA 服务器都已丢失，又没有快照或备份，就没法恢复。一个不带 CA 的副本的快照，没法重建 CA。

### 3.2 `ipa-backup`

| 类型 | 命令 | 服务 | 内容 |
|---|---|---|---|
| 完整，离线 | `sudo ipa-backup` | 备份期间停止 | 所有 IdM 设置文件、keytab、Custodia 密钥、`/root/cacert.p12`（根 CA 密钥）+ LDAP 数据 |
| 数据，离线 | `sudo ipa-backup --data` | 停止 | LDAP 数据 + 用于复制的修改记录（changelog） |
| 数据，在线 | `sudo ipa-backup --data --online` | 运行 | 同上 |
| + 日志 | `--logs` | | 加上 IdM 日志文件 |
| 加密 | `--gpg` | | `ipa-full.tar.gpg`（密钥在 root 的密钥环或 `$GNUPGHOME` 里） |

- 备份写到 `/var/lib/ipa/backup/ipa-full-YYYY-MM-DD-HH-MM-SS/`（或 `ipa-data-…`），时间是 GMT。日志：`/var/log/ipabackup.log`。
- 备份只能在**主机名、IP 地址和 FreeIPA 版本都相同**的机器上恢复：每次更新 IdM 软件包之后，都要做一次新的完整备份。
- 如果一台服务器缺了域里用到的某个角色（CA、DNS、KRA），`ipa-backup` 会拒绝运行，因为这样的备份恢复不了整个域。我们的三台服务器每台都有全部角色；如果以后装了 KRA，也要把它加到备份机上。
- **完整**备份和 CA 本身一样敏感：一定要加密，并限制谁能拿到。
- 一个带全部角色、只用来做备份的**隐藏副本**是很好的备份机，因为停掉它的服务不影响任何客户端（[[freeipa-replicas-and-topology_zh#4.1 副本的各种形式|VI-E-04 隐藏副本]]）。
- 如果 `/tmp` 太小：以 root 身份运行 `TMPDIR=/srv/ipa-backup-tmp ipa-backup`。卸载 IdM 不会删掉备份。

### 3.3 在 ipa03 上的一次性设置：加密密钥

`ipa-backup` 用这把密钥锁住备份，这一步不需要口令；恢复时密钥和口令都需要。

```bash
sudo -i
export GNUPGHOME=/root/ipa-backup-gnupg GPG_TTY=$(tty)
install -d -m 0700 "$GNUPGHOME"
gpg --quick-generate-key "IdM backup <root@ipa03.idm.example.com>" default default never   # 设置口令
gpg --list-secret-keys
gpg --armor --export-secret-keys > /root/idm-backup-secret-key.asc
exit
```

把 `/root/idm-backup-secret-key.asc` 和口令放在一起保存（密码管理器或离线介质：[[freeipa-overview-and-planning_zh#5.2 管理账户与密码|VI-E-01 参数表]]第 6 行），然后从服务器上删掉：`sudo shred -u /root/idm-backup-secret-key.asc`。

### 3.4 在另一台服务器上存一份副本

在 `ipa03` 上为 root 建一把 SSH 密钥（`sudo ssh-keygen -t ed25519`），在 `backup01` 上把它授权给一个权限有限的用户，然后装上复制脚本：

```bash
sudo tee /usr/local/sbin/ipa-backup-offsite >/dev/null <<'EOF'
#!/bin/bash
# 把 IdM 备份复制到备份服务器，本地保留 14 天。
set -euo pipefail
rsync -a /var/lib/ipa/backup/ "ipabackup@backup01.example.com:/srv/backup/idm/$(hostname -s)/"
find /var/lib/ipa/backup -mindepth 1 -maxdepth 1 -type d -name 'ipa-*' -mtime +14 -exec rm -rf {} +
EOF
sudo chmod 0700 /usr/local/sbin/ipa-backup-offsite
```

### 3.5 定时运行备份

下面的 systemd 单元每天夜里做一次数据备份，每周日做一次完整备份：

```ini
# /etc/systemd/system/ipa-backup-data.service
[Unit]
Description=IdM online data backup (encrypted)
After=ipa.service

[Service]
Type=oneshot
Environment=GNUPGHOME=/root/ipa-backup-gnupg
ExecStart=/usr/sbin/ipa-backup --data --online --gpg
ExecStartPost=/usr/local/sbin/ipa-backup-offsite
```

```ini
# /etc/systemd/system/ipa-backup-full.service
[Unit]
Description=IdM full backup (encrypted; stops IdM on this server for a few minutes)
After=ipa.service

[Service]
Type=oneshot
Environment=GNUPGHOME=/root/ipa-backup-gnupg
ExecStart=/usr/sbin/ipa-backup --gpg
ExecStartPost=/usr/local/sbin/ipa-backup-offsite
```

```ini
# /etc/systemd/system/ipa-backup-data.timer
[Unit]
Description=Nightly IdM data backup

[Timer]
OnCalendar=*-*-* 02:30:00
Persistent=true

[Install]
WantedBy=timers.target
```

```ini
# /etc/systemd/system/ipa-backup-full.timer
[Unit]
Description=Weekly IdM full backup

[Timer]
OnCalendar=Sun *-*-* 01:00:00
Persistent=true

[Install]
WantedBy=timers.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now ipa-backup-data.timer ipa-backup-full.timer
sudo systemctl start ipa-backup-full.service        # 立即做第一次完整备份
sudo ls -l /var/lib/ipa/backup/                     # ipa-full-YYYY-MM-DD-HH-MM-SS（GMT）
sudo tail /var/log/ipabackup.log
systemctl list-timers 'ipa-*'
```

做有风险的修改之前，先手动备份：`sudo -i`，然后 `GNUPGHOME=/root/ipa-backup-gnupg ipa-backup --gpg`。

### 3.6 Proxmox 虚拟机镜像

每周用 stop 模式备份 `ipa03` 虚拟机（`vzdump VMID --mode stop --storage STORAGE`）。这个镜像只在失去一切时使用，否则要从一台健康的服务器刷新它。如果一份旧副本在其他正在运行的服务器之间启动起来，可能会把旧数据推回去。

## 4. 恢复与灾难恢复

| 情况 | 怎么办 |
|---|---|
| 一台服务器丢了或坏了 | **不要**恢复。在一台健康的服务器上 `ipa server-del HOST`；把它重装成一个新副本；重新发布 DNS（[[freeipa-replicas-and-topology_zh\|VI-E-04 副本]]） |
| CA 续期服务器丢了 | 让另一台 CA 服务器当续期服务器和 CRL 发布者（[[freeipa-certificate-authority_zh#4. CA 续期服务器与 CRL 发布者\|VI-E-08 CA 第 4 节]]），`ipa server-del`，装一个替代的 CA 副本 |
| 丢了好几台服务器 | 如果续期服务器还在，按任意顺序替换其他服务器；否则先让一台幸存的 CA 服务器当续期服务器 |
| 一个错误的修改被复制到了所有地方 | 在 `ipa03` 上做数据恢复，然后从它刷新其他服务器 |
| 失去所有服务器（或所有 CA 服务器） | 重建 `ipa03`（相同的名字、IP 和软件包版本），完整恢复，然后从它安装新副本 |

```bash
# 在 ipa03 上（重建的主机：Rocky 10，名字和 IP 相同，ipa-server 软件包版本与
# /var/lib/ipa/backup/BACKUP/header 中记录的一致，备份密钥已用 gpg --import idm-backup-secret-key.asc 导入）
sudo -i
export GNUPGHOME=/root/ipa-backup-gnupg GPG_TTY=$(tty)
ipa-restore --data ipa-data-2026-12-06-02-30-00     # “错误变更”：仅数据
# ipa-restore ipa-full-2026-12-06-01-00-00          # “全部丢失”：全部内容
#   会提示输入 Directory Manager 密码和 GPG 口令
```

- 备份必须在 `/var/lib/ipa/backup/` 下面（或者给出完整路径的其他位置），绝不能在 `/tmp` 或 `/var/tmp` 下面（Directory Server 用的是它自己私有的 `/tmp`）。
- `ipa-restore` 会**在它连得到的每台服务器上关掉复制**。恢复好的服务器现在是你唯一信任的数据来源。沿着复制连接由近及远（先刷新它的邻居），**从它**刷新其他服务器。

```bash
# 先在 ipa02、再在 ipa01 上：以 root 身份，使用 root 自己的 admin 票据
sudo -i
kinit admin
ipa-replica-manage re-initialize --from=ipa03.idm.example.com      # 域数据
ipa-csreplica-manage re-initialize --from=ipa03.idm.example.com    # CA 数据（CA 服务器）
exit
# 之后在每台服务器和客户端上
sudo sss_cache -E
```

- 恢复期间关着机的服务器，或者在备份之后才装的服务器，必须**重装**，而不是刷新：它可能把你刚刚撤销的那些修改又推回来。
- **恢复期间的客户端**会自动按 DNS SRV 记录找服务器。把所有手写进去的服务器名改好（用 `--server` 加入的客户端、`/etc/hosts`），然后用 `sudo sss_cache -E` 清掉旧的缓存数据。

## 5. 监控、健康检查与日志

### 5.1 IdM Healthcheck

```bash
sudo ipa-healthcheck --failures-only --output-type human   # 所有不是 SUCCESS 的项
sudo ipa-healthcheck --list-sources
sudo ipa-healthcheck --source ipahealthcheck.ipa.certs --output-type human
sudo ipa-healthcheck --source ipahealthcheck.ds.replication --output-type human
sudo systemctl enable --now ipa-healthcheck.timer          # 每天 04:00，JSON 结果
sudo ls /var/log/ipa/healthcheck/
```

它不需要 Kerberos 票据。它检查服务、服务器之间的复制、证书日期和跟踪、CA 设置、DNS 记录、AD 信任、文件权限和磁盘空间。结果是 SUCCESS、WARNING、ERROR 或 CRITICAL；`[]`（JSON）表示一切健康。在 Rocky 10 上，它还会在你自己提供的 HTTP、LDAP 和 PKINIT 证书到期前 28 天发出警告。

### 5.2 需要关注的信号

| 信号 | 命令 / 来源 | 什么时候告警 |
|---|---|---|
| 服务状态 | `ipactl status`、systemd | 任何部分没在运行 |
| 证书跟踪 | `getcert list` | 任何不是 `MONITORING` 的状态；30 天内到期（[[freeipa-certificate-authority_zh#14. 监控到期时间\|VI-E-08 CA 第 14 节]]） |
| 服务器之间的复制 | Healthcheck（`ds.replication`）、`ipa-replica-manage list -v`、`dsconf … replication monitor` | 连接出错；延迟越来越长 |
| 服务器之间的连接 | `ipa topologysuffix-verify domain` 和 `ca` | 有服务器被切断 |
| CA 角色 | `ipa config-show`、`ipa-crlgen-manage status` | 没有续期服务器；CRL 发布者不是恰好一台 |
| 磁盘 | `/var/lib/dirsrv`、`/var/lib/ipa/backup`、`/var/log` | 剩余空间低于约 20% |
| 时间 | `chronyc tracking` | 时钟偏差接近分钟级 |
| 备份 | `systemctl list-timers 'ipa-*'`、`/var/log/ipabackup.log` | 漏跑或失败 |

### 5.3 日志文件

| 日志 | 位置 |
|---|---|
| 服务器 / 副本 / 客户端安装 | `/var/log/ipaserver-install.log`、`/var/log/ipareplica-install.log`、`/var/log/ipaclient-install.log` |
| 升级 | `/var/log/ipaupgrade.log` |
| Directory Server | `/var/log/dirsrv/slapd-IDM-EXAMPLE-COM/{access,errors,audit}`（见 [[freeipa-ldap-and-kerberos_zh#9. 日志、审计与 389-ds 工具\|VI-E-07 LDAP 第 9 节]]） |
| Kerberos | `/var/log/krb5kdc.log`、`/var/log/kadmind.log` |
| 网页界面 / API | `/var/log/httpd/error_log`、`/var/log/httpd/access_log` |
| CA（Dogtag） | `/var/log/pki/pki-tomcat/ca/`（`debug.*`、`transactions`、`system`）；ACME 在 `/var/log/pki/pki-tomcat/acme/` |
| CA 安装 | `/var/log/pki/pki-ca-spawn.*.log` |
| DNS（集成） | `journalctl -u named` |
| SSSD（客户端和服务器） | `/var/log/sssd/`（用 `sudo sssctl debug-level 6` 调高级别） |
| Custodia | `/var/log/ipa-custodia.audit.log` |
| 备份 | `/var/log/ipabackup.log` |
| 每个用户的 `ipa` 命令错误 | `~/.ipa/log/cli.log` |
| Healthcheck | `/var/log/ipa/healthcheck/` |

## 6. 更新

```bash
sudo dnf upgrade --refresh          # 整个系统（推荐）
# 或只更新 IdM 软件包（会跳过其他安全修复）：
sudo dnf upgrade 'ipa-*' '389-ds-*'
sudo ipactl status && sudo ipa-healthcheck --failures-only --output-type human
```

- 模式（schema）和设置升级会自动运行（`ipa-server-upgrade`，日志在 `/var/log/ipaupgrade.log`）。
- **一次更新一台**服务器，两台之间**至少等 10 分钟**。这样，升级做出的修改会在下一台服务器改数据之前先复制到各处。之后做一次新的完整备份（第 3.2 节）。
- Red Hat 只支持从上一个小版本更新 IdM（比如 10.2 → 10.3）。让服务器保持最新；如果某台落后得更多，就一步步经过中间的版本（Rocky 把旧的小版本放在 `dl.rockylinux.org/vault/rocky/`），或者用一个新副本替换它。
- **不支持退回到更旧的 IdM 版本。**先做快照或备份。
- IdM 服务器没法原地升级到新的大版本。要换到将来的大版本，**要通过添加副本来迁移**：在新版本上加副本，把 CA 续期和 CRL 角色挪到其中一台，把所有写死了服务器名的地方改指向新服务器，再移除旧服务器（[[freeipa-replicas-and-topology_zh#7. 移除或替换服务器|VI-E-04 替换服务器]]）。
- 要在彼此独立的部署之间复制 IdM 数据（比如从测试环境到正式环境），用 `ipa-migrate`（`man ipa-migrate`）。
- Rocky 10 和旧资料不一样的地方（LMDB、没有 NIS、不能列出全部用户、只支持 DH 的 PKINIT、RSNv3）列在[[freeipa-overview-and-planning_zh#2. Rocky Linux 10 提供的版本|VI-E-01 总览第 2 节]]。

## 7. 用 Ansible 自动化

`ansible-freeipa` 集合能安装服务器、副本和客户端，并把日常设置当作代码来管理。

```bash
# 在 Ansible 控制机上
sudo dnf install ansible-core ansible-freeipa      # 或：ansible-galaxy collection install freeipa.ansible_freeipa
ls /usr/share/ansible/collections/ansible_collections/freeipa/ansible_freeipa/
ls /usr/share/doc/ansible-freeipa/playbooks/        # install-server.yml、install-replica.yml 等
```

要用完整的名字（`freeipa.ansible_freeipa.ipaserver`、`freeipa.ansible_freeipa.ipauser` 等），因为在 Rocky 10 上这个软件包只安装集合。

`inventory/idm.yml`（服务器变量就是[[freeipa-overview-and-planning_zh#5.3 对应的 Ansible 变量|VI-E-01 总览第 5.3 节]]中的那些，放在 `group_vars/ipaserver.yml`）：

```yaml
all:
  children:
    ipaserver:
      hosts:
        ipa01.idm.example.com:
    ipareplicas:
      hosts:
        ipa02.idm.example.com:
        ipa03.idm.example.com:
      vars:
        ipareplica_setup_ca: true
        ipareplica_firewalld_zone: idm        # 该来源区域必须已经存在
    ipa:
      children:
        ipaserver:
        ipareplicas:
      vars:
        ipaserver_domain: idm.example.com
        ipaserver_realm: IDM.EXAMPLE.COM
        ipaserver_firewalld_zone: idm
```

`install-idm.yml`（密码来自 vault 文件）：

```yaml
---
- name: IdM first server
  hosts: ipaserver
  become: true
  vars_files: [vault/idm.yml]       # ipaadmin_password、ipadm_password（ansible-vault 加密）
  roles:
    - role: freeipa.ansible_freeipa.ipaserver
      state: present

- name: IdM replicas
  hosts: ipareplicas
  become: true
  serial: 1                         # 一次一个副本
  vars_files: [vault/idm.yml]
  roles:
    - role: freeipa.ansible_freeipa.ipareplica
      state: present
```

```bash
ansible-vault create vault/idm.yml
ansible-playbook -i inventory/idm.yml install-idm.yml --ask-vault-pass
```

- 和 `ipa-server-install` 不同，`ipaserver` 角色会自己打开防火墙服务（在 `ipaserver_firewalld_zone` 里）。
- 用外部 DNS 时，playbook 不会发布 SRV/TXT/`ipa-ca` 记录：之后运行 `ipa dns-update-system-records --dry-run` 并把它们发布出去（[[freeipa-dns-records_zh|VI-E-02 DNS 记录]]）。
- 客户端用 `ipaclient` 角色加入域：见[[freeipa-client-enrollment_zh#3.4 方式 A：用 Ansible 一次注册所有节点|VI-E-05 客户端注册第 3.4 节]]。
- `ipauser`、`ipagroup`、`ipahbacrule`、`ipasudorule`、`ipadnsrecord`、`ipacert` 这些模块管理日常设置；Rocky 10.3 给 `ipauser` 和 `ipagroup` 加了一个只读的 `query` 状态。`ipabackup` 角色负责创建、复制和恢复备份。

## 8. 故障排查

| 现象 | 可能的原因 | 检查 / 修复 |
|---|---|---|
| 安装程序：主机名指向 `127.x` 或别的 IP | `/etc/hosts` 或 DNS 错了 | [[freeipa-server-installation_zh#1.2 操作系统检查清单\|VI-E-03 操作系统检查清单]] |
| 安装程序：CLDAP 或 Directory Server 启动不了 | 内核里关掉了 IPv6 | 去掉 `ipv6.disable=1`；`sysctl net.ipv6.conf.all.disable_ipv6=0` |
| 安装程序警告 umask；之后副本安装失败 | umask ≠ 0022 | `umask 0022`，重装 |
| 安装程序在 CA 这一步失败 | FUTURE 加密策略、fapolicyd 挡住了 Java、`*_proxy` 变量、内存不够 | `update-crypto-policies --set DEFAULT`；fapolicyd 规则；去掉代理变量并清理（见 [[freeipa-server-installation_zh#8.3 由外部 CA 签名的集成 CA\|VI-E-03 pkispawn 清理]]） |
| `IPA server is already configured` | 上次失败留下的东西 | `ipa-server-install --uninstall`；一直失败就重装操作系统 |
| `Clock skew too great` | 各台机器的时钟不一致 | `chronyc tracking`；检查时间服务器能不能连上 |
| 副本安装：端口检查失败 | 服务器之间的防火墙 | 看 `ipa-replica-conncheck` 的输出；两个方向都打开端口 |
| 改了 DNS 之后副本安装失败 | 有一条 `ipa-ca` 的 PTR 记录 | 删掉它 |
| 客户端找不到域 | 缺 SRV 记录、客户端不在域里，或用的是别的 DNS 服务器 | `dig SRV _ldap._tcp.idm.example.com`；`--domain=`；`resolvectl status` |
| 能查到用户，但登录不了 | 没有 HBAC 规则允许 | `ipa hbactest …`；`sudo sssctl user-checks alice`；`/var/log/sssd/sssd_idm.example.com.log` |
| `sudo` 规则被忽略 | HBAC 里没有 `sudo` 服务，或者缓存的数据旧了 | 在一条 HBAC 规则里加上 `sudo`/`sudo-i`；`sudo sss_cache -E` |
| 另一台服务器上看不到某个修改 | 服务器之间的复制 | `ipa-healthcheck --source ipahealthcheck.ds.replication`；`ipa-replica-manage list -v`；Directory Server 的 `errors` 日志 |
| 关机很久之后 IdM 启动不了；证书错误 | 系统证书过期了 | `ipa-cert-fix`（[[freeipa-certificate-authority_zh#13. 证书过期后的恢复\|VI-E-08 CA 第 13 节]]） |
| `getcert list` 显示 `CA_UNREACHABLE` / `NEED_CA` | CA 停了，或者添加跟踪时没加 `-c IPA` | 检查 `pki-tomcatd`；用 `-c IPA` 重新添加跟踪 |
| 客户端不信任新的 CA 证书 | 没跑 `ipa-certupdate` | 先在服务器、再在客户端上运行它；更新应用的信任名单 |
| 网页界面：Referer 错误或被重定向 | 没用服务器的完整名字和 443 端口 | 第 2.2 节 |
| 浏览器证书警告 | 浏览器不信任根 CA | 导入它（第 2.2 节） |
| `ipa: ERROR: … Insufficient access` | 缺角色或特权，或者票据不对 | `klist`；`ipa user-show alice --all \| grep -i role`；[[freeipa-users-groups-and-policy_zh#8. 委派管理（RBAC）\|VI-E-06 RBAC]] |
| `--users=a,b` 报 "no such entry" | 用逗号隔开了多个值 | 重复这个选项 |
| 限制匿名访问之后应用出错 | 它们依赖匿名登录 | 系统账户；SSSD 的 `ldap_read_rootdse`（见 [[freeipa-ldap-and-kerberos_zh#7. 限制匿名访问\|VI-E-07 LDAP 第 7 节]]） |
| 丢失 Directory Manager 密码 | – | [[freeipa-ldap-and-kerberos_zh#6. Directory Manager\|VI-E-07 LDAP 第 6 节]]（在每台服务器上用 `pwdhash` + `dse.ldif`） |

**排查问题时常用的选项：**`ipa -vv COMMAND`、`ipa-client-install -d`、`KRB5_TRACE=/dev/stderr kinit alice`、`sudo sssctl debug-level 9`（重现问题，然后看 `/var/log/sssd/`）、`sudo sss_cache -E`。

## 9. 命令速查表

| 任务 | 命令 |
|---|---|
| 服务器状态 / 重启 | `sudo ipactl status` / `sudo systemctl restart ipa` |
| 健康检查 | `sudo ipa-healthcheck --failures-only --output-type human` |
| 票据 | `kinit alice-adm` · `klist` · `kdestroy -A` |
| 服务器角色 | `ipa server-role-find --status=enabled` |
| CA 续期服务器 / CRL 发布者 | `ipa config-show \| grep 'CA renewal'` · `sudo ipa-crlgen-manage status` |
| certmonger 跟踪的证书 | `sudo getcert list` |
| 申请服务证书 | `sudo ipa-getcert request -K HTTP/host -k key -f crt -D host` |
| 签署 CSR | `ipa cert-request x.csr --principal=HTTP/host --certificate-out=x.crt` |
| 吊销 | `ipa cert-revoke SERIAL --revocation-reason=N` |
| CA 证书变更之后 | `sudo ipa-certupdate`（先服务器，后客户端） |
| 系统证书过期 | `sudo ipa-cert-fix` |
| 外部 DNS 需要的记录 | `ipa dns-update-system-records --dry-run` |
| 拓扑 | `ipa topologysegment-find domain\|ca` · `ipa topologysuffix-verify domain` |
| 用户 / 组 / 主机 | `ipa user-*` · `ipa group-*` · `ipa host-*` · `ipa hostgroup-*` |
| 这次登录会被允许吗？ | `ipa hbactest --user=USER --host=FQDN --service=sshd` |
| 客户端缓存与检查 | `sudo sss_cache -E` · `sudo sssctl user-checks USER` |
| LDAP 搜索 | `ldapsearch -Y GSSAPI -H ldaps://ipa01.idm.example.com -b dc=idm,dc=example,dc=com '(uid=alice)'` |
| 应用的登录账户 | `ipa sysaccount-add NAME --random` |
| 副本 | `sudo ipa-replica-install --setup-ca` |
| 移除服务器 | `ipa server-del HOST`，然后在该主机上 `sudo ipa-server-install --uninstall` |
| 客户端 | `sudo ipa-client-install --mkhomedir` / `--uninstall` |
| 立即备份 | `sudo -i`，然后 `GNUPGHOME=/root/ipa-backup-gnupg ipa-backup --gpg` |
| 恢复 | `ipa-restore [--data] BACKUP` |
| 小版本更新 | `sudo dnf upgrade --refresh`，一次一台，间隔 10 分钟以上；之后做一次新的完整备份 |

## 10. 参考资料

- Red Hat Enterprise Linux 10 文档，身份管理（*Preparing for* 与 *Performing disaster recovery*、*Using IdM Healthcheck*、*Accessing Identity Management services*）：[docs.redhat.com，RHEL 10](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10)。
- FreeIPA 4.13 手册页：[ipa-backup(1)](https://github.com/freeipa/freeipa/blob/ipa-4-13/install/tools/man/ipa-backup.1)、[ipa-restore(1)](https://github.com/freeipa/freeipa/blob/ipa-4-13/install/tools/man/ipa-restore.1)；在服务器上还有 `ipa-healthcheck(8)`、`ipa-replica-manage(1)`、`ipa-csreplica-manage(1)`。
- ansible-freeipa：[代码仓库](https://github.com/freeipa/ansible-freeipa)，[ipaserver](https://github.com/freeipa/ansible-freeipa/blob/master/roles/ipaserver/README.md) 与 [ipaclient](https://github.com/freeipa/ansible-freeipa/blob/master/roles/ipaclient/README.md) 角色变量。
