---
title: "VI.E.10 FreeIPA 运维：服务、Web UI、备份、监控、更新与故障排查"
unlisted: true
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_operations_zh
---

[[freeipa-operations_en|VI.E.10 English]] · [[security/access/freeipa/index|VI.E.00 FreeIPA]] · [[identity-and-pki-overview_zh|VI.A.01 身份与 PKI 总览]]

`idm.example.com` 中 IdM 服务器的日常工作：控制服务、访问 Web UI、备份与恢复、监控、应用更新、用 Ansible 自动化，以及故障排查。与证书相关的运维（续期、`ipa-cert-fix`、到期监控）见[[freeipa-certificate-authority_zh|VI.E.08 证书颁发机构]]；添加和移除服务器见[[freeipa-replicas-and-topology_zh|VI.E.04 副本与拓扑]]。

## 1. 服务：启动、停止、状态

通过 systemd 单元 `ipa` 控制整台服务器，它会按正确的顺序启动和停止各组件，并执行待处理的配置升级。用 `ipactl` 来**查看**状态。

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

只有在手工修改了某个组件的配置之后，才单独重启该组件：

```bash
sudo systemctl restart dirsrv@IDM-EXAMPLE-COM.service
sudo systemctl restart pki-tomcatd@pki-tomcat.service
sudo systemctl restart sssd.service       # SSSD 不会自己重新读取 sssd.conf
```

- 修改了影响 ID 范围的设置后，重启服务器。
- 应急开关：`ipactl start --ignore-service-failures`（启动能启动的部分，例如 CA 损坏时先启动 LDAP）和 `ipactl restart --force`。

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

搜索默认最多返回 100 条，限时 2 秒：

```bash
ipa config-show | grep -i 'search'
ipa config-mod --searchrecordslimit=500 --searchtimelimit=5     # 全局
ipa user-find --sizelimit=2000 --timelimit=30                   # 单次查询
```

每个用户在客户端的 RPC 错误记录在 `~/.ipa/log/cli.log`。

### 2.2 访问 Web UI

**URL：** `https://ipa01.idm.example.com/ipa/ui/`（或 `ipa02`、`ipa03`：每台服务器提供相同的数据）。

| 要求 | 检查 |
|---|---|
| 名称能解析 | `dig +short ipa01.idm.example.com` |
| 443 端口可达（你的网络在防火墙 `idm` 区域中） | `curl -sS -o /dev/null -w '%{http_code}\n' https://ipa01.idm.example.com/ipa/ui/` 返回 `200` |
| 浏览器信任 IdM 根 CA | 已注册主机全系统信任它；Firefox 可能需要手工导入（见下文） |
| 使用服务器的 **FQDN 和 443 端口** | 不用 IP 地址、不用别名、不用其他端口 |

之所以要求 FQDN，是因为服务器会把其他主机名重定向到它的 FQDN，API 会拒绝 `Referer` 头不以 `https://<服务器 FQDN>/ipa` 开头的请求（CSRF 防护），而且 TLS 证书中只有 FQDN。

**登录：**

- **密码表单：** `alice-adm`（或 `admin`）加密码，启用了双因素时再加 OTP 码。普通用户会看到他们的自助服务页面（密码、SSH 密钥、OTP 令牌）。
- **Kerberos 单点登录：** 先 `kinit alice-adm`，然后在 Firefox 的 `about:config` 中设置 `network.negotiate-auth.trusted-uris` = `.idm.example.com`；Chrome/Chromium：以 `--auth-server-allowlist="*.idm.example.com"` 启动。如果 snap 沙箱阻止了它，就用密码表单。
- **把根 CA 导入 Firefox：** 先核对指纹（见[[freeipa-certificate-authority_zh#5. 建立对 IdM CA 的初始信任|VI.E.08 建立初始信任]]），然后 设置 → 隐私与安全 → 证书 → 查看证书 → 证书颁发机构 → 导入，并勾选“信任由此证书颁发机构来标识网站”。

**从基础设施网络之外访问**时，通过跳板机使用 SOCKS 代理，这样浏览器仍然通过 443 端口与真正的 FQDN 通信：

```bash
ssh -D 1080 -N you@bastion.example.com
# Firefox：设置 -> 网络设置 -> 手动代理：SOCKS 主机 127.0.0.1，端口 1080，
#          SOCKS v5，并勾选“使用 SOCKS v5 时代理 DNS 查询”
```

`ssh -L 8443:ipa01.idm.example.com:443` 这样的端口转发**不能**用：API 会拒绝 `https://…:8443` 的 Referer。

## 3. 备份

### 3.1 策略

| 层次 | 防范什么 | 我们的设置 |
|---|---|---|
| 三台服务器都带 CA（复制） | 失去一台服务器 | 第一道防线：失去的服务器**用新副本替换**，绝不恢复 |
| `ipa-backup --data --online` | 错误的变更已复制到所有服务器（删除了用户、策略损坏） | `ipa03`，每晚 02:30，加密 |
| `ipa-backup`（完整） | 失去所有 CA 服务器 | `ipa03`，每周日 01:00，加密；在 `ipa03` 上停止 IdM 几分钟，期间客户端自动切换 |
| 异地副本 | 失去 `ipa03` 或其存储 | `rsync` 到 `backup01`；本地保留 14 天 |
| `ipa03` 的 Proxmox 备份（stop 模式） | 全部丢失 | 每周 |
| 恢复演练 | 未经测试的备份 | 每季度一次，在隔离网络中 |

**全部丢失**，即所有 CA 服务器都没了且没有快照或备份，是无法恢复的。非 CA 副本的快照无法重建 CA。

### 3.2 `ipa-backup`

| 类型 | 命令 | 服务 | 内容 |
|---|---|---|---|
| 完整，离线 | `sudo ipa-backup` | 备份期间停止 | 所有 IdM 配置文件、keytab、Custodia 密钥、`/root/cacert.p12`（根 CA 私钥）+ LDAP 数据 |
| 数据，离线 | `sudo ipa-backup --data` | 停止 | LDAP 数据 + 复制变更日志 |
| 数据，在线 | `sudo ipa-backup --data --online` | 运行 | 同上 |
| 加日志 | `--logs` | | 加入 IdM 日志文件 |
| 加密 | `--gpg` | | `ipa-full.tar.gpg`（密钥在 root 的密钥环或 `$GNUPGHOME` 中） |

- 备份写入 `/var/lib/ipa/backup/ipa-full-YYYY-MM-DD-HH-MM-SS/`（或 `ipa-data-…`），时间为 GMT。日志：`/var/log/ipabackup.log`。
- 备份只能在**主机名、IP 地址和 FreeIPA 版本都相同**的主机上恢复：每次更新 IdM 软件包后都要做一次新的完整备份。
- 如果服务器缺少域中使用的某个角色（CA、DNS、KRA），`ipa-backup` 会拒绝运行，因为这样的备份无法恢复整个域。我们的三台服务器都拥有全部角色；如果之后安装 KRA，也要把它加到备份主机上。
- **完整**备份与 CA 本身一样敏感：始终加密并限制访问。
- 拥有全部角色的专用**隐藏副本**是很好的备份主机，因为停止它的服务不影响任何客户端（见[[freeipa-replicas-and-topology_zh#4.1 副本的各种形式|VI.E.04 隐藏副本]]）。
- 如果 `/tmp` 太小：以 root 运行 `TMPDIR=/srv/ipa-backup-tmp ipa-backup`。卸载 IdM 不会删除备份。

### 3.3 在 ipa03 上的一次性设置

**加密密钥。** `ipa-backup` 加密时不需要口令；恢复时需要密钥和口令两者。

```bash
sudo -i
export GNUPGHOME=/root/ipa-backup-gnupg GPG_TTY=$(tty)
install -d -m 0700 "$GNUPGHOME"
gpg --quick-generate-key "IdM backup <root@ipa03.idm.example.com>" default default never   # 设置口令
gpg --list-secret-keys
gpg --armor --export-secret-keys > /root/idm-backup-secret-key.asc
exit
```

把 `/root/idm-backup-secret-key.asc` 和口令一起保存（密码管理器或离线介质：见[[freeipa-overview-and-planning_zh#5.2 管理账户与密码|VI.E.01 参数表]]第 6 行），然后从服务器上删除：`sudo shred -u /root/idm-backup-secret-key.asc`。

**异地副本。** 在 `ipa03` 上为 root 创建 SSH 密钥（`sudo ssh-keygen -t ed25519`），在 `backup01` 上为一个受限用户授权它，然后安装复制脚本：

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

**systemd 单元：**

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

做有风险的修改前手工备份：`sudo -i`，然后 `GNUPGHOME=/root/ipa-backup-gnupg ipa-backup --gpg`。

**Proxmox：** 每周以 stop 模式备份 `ipa03` 虚拟机（`vzdump VMID --mode stop --storage STORAGE`）。这种镜像只用于全部丢失的情况，或者从健康的服务器重新初始化它：旧副本启动后接入正在运行的拓扑，可能重放陈旧的数据。

## 4. 恢复与灾难恢复

| 情况 | 应对 |
|---|---|
| 一台服务器丢失或损坏 | **不要**恢复。在一台健康的服务器上 `ipa server-del HOST`；把它重新安装为新副本；重新发布 DNS（见[[freeipa-replicas-and-topology_zh\|VI.E.04 副本]]） |
| CA 续期服务器丢失 | 让另一台 CA 服务器成为续期服务器和 CRL 发布者（见[[freeipa-certificate-authority_zh#4. CA 续期服务器与 CRL 发布者\|VI.E.08 CA 第 4 节]]），`ipa server-del`，安装一个替代的 CA 副本 |
| 多台服务器丢失 | 如果续期服务器还在，按任意顺序替换其他服务器；否则先把一台幸存的 CA 服务器提升为续期服务器 |
| 错误的变更已复制到所有服务器 | 在 `ipa03` 上做数据恢复，然后从它重新初始化其他服务器 |
| 所有服务器（或所有 CA 服务器）丢失 | 重建 `ipa03`（相同的名字、IP 和软件包版本），完整恢复，然后从它安装新副本 |

```bash
# 在 ipa03 上（重建的主机：Rocky 10，名字和 IP 相同，ipa-server 软件包版本与
# /var/lib/ipa/backup/BACKUP/header 中记录的一致，备份密钥已用 gpg --import idm-backup-secret-key.asc 导入）
sudo -i
export GNUPGHOME=/root/ipa-backup-gnupg GPG_TTY=$(tty)
ipa-restore --data ipa-data-2026-12-06-02-30-00     # “错误变更”：仅数据
# ipa-restore ipa-full-2026-12-06-01-00-00          # “全部丢失”：全部内容
#   会提示输入 Directory Manager 密码和 GPG 口令
```

- 备份必须位于 `/var/lib/ipa/backup/` 下（或给出完整的其他路径），绝不能在 `/tmp` 或 `/var/tmp` 下（Directory Server 使用私有的 `/tmp`）。
- `ipa-restore` 会**在所有可达的服务器上禁用复制**。恢复后的服务器成为唯一的事实来源：沿拓扑由近及远（先邻居）**从它**重新初始化其他服务器。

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

- 恢复期间处于停机状态的服务器，或在备份之后才安装的服务器，必须**重新安装**而不是重新初始化：它可能重放你刚刚回滚掉的变更。
- **恢复期间的客户端**会自动跟随 DNS SRV 记录。修正所有写死的服务器名（`--server` 注册、`/etc/hosts`），然后用 `sudo sss_cache -E` 清除陈旧缓存。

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

它不需要 Kerberos 票据。它检查服务、复制、证书有效期和跟踪、CA 配置、DNS 记录、AD 信任、文件权限和磁盘空间。结果为 SUCCESS、WARNING、ERROR 或 CRITICAL；`[]`（JSON）表示完全健康。在 Rocky 10 上，它还会在用户提供的 HTTP、LDAP 和 PKINIT 证书到期前 28 天发出警告。

### 5.2 需要关注的信号

| 信号 | 命令 / 来源 | 何时告警 |
|---|---|---|
| 服务状态 | `ipactl status`、systemd | 任何组件未运行 |
| 证书跟踪 | `getcert list` | 任何不是 `MONITORING` 的状态；30 天内到期（见[[freeipa-certificate-authority_zh#14. 监控到期时间\|VI.E.08 CA 第 14 节]]） |
| 复制 | Healthcheck（`ds.replication`）、`ipa-replica-manage list -v`、`dsconf … replication monitor` | 协议出错；延迟不断增大 |
| 拓扑 | `ipa topologysuffix-verify domain` 和 `ca` | 有服务器断开 |
| CA 角色 | `ipa config-show`、`ipa-crlgen-manage status` | 没有续期服务器；CRL 发布者不是恰好一台 |
| 磁盘 | `/var/lib/dirsrv`、`/var/lib/ipa/backup`、`/var/log` | 剩余空间低于约 20% |
| 时间 | `chronyc tracking` | 偏差接近分钟级 |
| 备份 | `systemctl list-timers 'ipa-*'`、`/var/log/ipabackup.log` | 缺失或失败的运行 |

### 5.3 日志文件

| 日志 | 位置 |
|---|---|
| 服务器 / 副本 / 客户端安装 | `/var/log/ipaserver-install.log`、`/var/log/ipareplica-install.log`、`/var/log/ipaclient-install.log` |
| 升级 | `/var/log/ipaupgrade.log` |
| Directory Server | `/var/log/dirsrv/slapd-IDM-EXAMPLE-COM/{access,errors,audit}`（见 [[freeipa-ldap-and-kerberos_zh#9. 日志、审计与 389-ds 工具\|VI.E.07 LDAP 第 9 节]]） |
| Kerberos | `/var/log/krb5kdc.log`、`/var/log/kadmind.log` |
| Web UI / API | `/var/log/httpd/error_log`、`/var/log/httpd/access_log` |
| CA（Dogtag） | `/var/log/pki/pki-tomcat/ca/`（`debug.*`、`transactions`、`system`）；ACME 在 `/var/log/pki/pki-tomcat/acme/` |
| CA 安装 | `/var/log/pki/pki-ca-spawn.*.log` |
| DNS（集成） | `journalctl -u named` |
| SSSD（客户端和服务器） | `/var/log/sssd/`（用 `sudo sssctl debug-level 6` 提高级别） |
| Custodia | `/var/log/ipa-custodia.audit.log` |
| 备份 | `/var/log/ipabackup.log` |
| 每个用户的命令行错误 | `~/.ipa/log/cli.log` |
| Healthcheck | `/var/log/ipa/healthcheck/` |

## 6. 更新

```bash
sudo dnf upgrade --refresh          # 整个系统（推荐）
# 或只更新 IdM 软件包（会跳过其他安全修复）：
sudo dnf upgrade 'ipa-*' '389-ds-*'
sudo ipactl status && sudo ipa-healthcheck --failures-only --output-type human
```

- 模式（schema）和配置升级会自动运行（`ipa-server-upgrade`，日志在 `/var/log/ipaupgrade.log`）。
- **一次更新一台**服务器，服务器之间**至少等待 10 分钟**，让升级后的变更在下一台服务器修改数据之前复制完毕。之后做一次新的完整备份（见第 3.2 节）。
- Red Hat 只支持从上一个小版本更新 IdM（例如 10.2 → 10.3）。保持服务器为最新；如果某台落后更多，就逐个经过中间版本（Rocky 把旧的小版本保存在 `dl.rockylinux.org/vault/rocky/`），或用新的副本替换它。
- **不支持降级 IdM。** 先做快照或备份。
- IdM 服务器没有原地的大版本升级。将来的大版本**通过复制**来采用：在新版本上添加副本，把 CA 续期和 CRL 角色迁移到其中一台，修改所有写死的配置，再移除旧服务器（见[[freeipa-replicas-and-topology_zh#7. 移除或替换服务器|VI.E.04 替换服务器]]）。
- 在彼此独立的部署之间复制 IdM 数据（例如从预发布环境到生产环境），使用 `ipa-migrate`（`man ipa-migrate`）。
- 与旧资料不同的 Rocky 10 行为（LMDB、没有 NIS、没有枚举、只支持 DH 的 PKINIT、RSNv3）列在[[freeipa-overview-and-planning_zh#2. Rocky Linux 10 提供的版本|VI.E.01 总览第 2 节]]。

## 7. 用 Ansible 自动化

`ansible-freeipa` 集合可以安装服务器、副本和客户端，并以代码形式管理日常配置。

```bash
# 在 Ansible 控制机上
sudo dnf install ansible-core ansible-freeipa      # 或：ansible-galaxy collection install freeipa.ansible_freeipa
ls /usr/share/ansible/collections/ansible_collections/freeipa/ansible_freeipa/
ls /usr/share/doc/ansible-freeipa/playbooks/        # install-server.yml、install-replica.yml 等
```

使用完全限定名称（`freeipa.ansible_freeipa.ipaserver`、`freeipa.ansible_freeipa.ipauser` 等）：在 Rocky 10 上该软件包只安装集合。

`inventory/idm.yml`（服务器变量就是[[freeipa-overview-and-planning_zh#5.3 对应的 Ansible 变量|VI.E.01 总览第 5.3 节]]中的那些，放在 `group_vars/ipaserver.yml`）：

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

- 与 `ipa-server-install` 不同，`ipaserver` 角色会自己开放防火墙服务（在 `ipaserver_firewalld_zone` 中）。
- 使用外部 DNS 时，playbook 不会发布 SRV/TXT/`ipa-ca` 记录：之后运行 `ipa dns-update-system-records --dry-run` 并发布它们（见 [[freeipa-dns-records_zh|VI.E.02 DNS 记录]]）。
- 客户端用 `ipaclient` 角色注册：见[[freeipa-client-enrollment_zh#3.4 方式 A：用 Ansible 一次注册所有节点|VI.E.05 客户端注册第 3.4 节]]。
- `ipauser`、`ipagroup`、`ipahbacrule`、`ipasudorule`、`ipadnsrecord`、`ipacert` 等模块管理日常配置；Rocky 10.3 为 `ipauser` 和 `ipagroup` 增加了只读的 `query` 状态。`ipabackup` 角色用于创建、复制和恢复备份。

## 8. 故障排查

| 症状 | 可能原因 | 检查 / 修复 |
|---|---|---|
| 安装程序：主机名解析为 `127.x` 或其他 IP | `/etc/hosts` 或 DNS 错误 | [[freeipa-server-installation_zh#1.2 操作系统检查清单\|VI.E.03 操作系统检查清单]] |
| 安装程序：CLDAP 或 Directory Server 无法启动 | 内核中禁用了 IPv6 | 去掉 `ipv6.disable=1`；`sysctl net.ipv6.conf.all.disable_ipv6=0` |
| 安装程序警告 umask；之后副本安装失败 | umask ≠ 0022 | `umask 0022`，重新安装 |
| 安装程序在 CA 步骤失败 | FUTURE 加密策略、fapolicyd 拦截 Java、`*_proxy` 变量、内存不足 | `update-crypto-policies --set DEFAULT`；fapolicyd 规则；取消代理变量并清理（见 [[freeipa-server-installation_zh#8.3 由外部 CA 签名的集成 CA\|VI.E.03 pkispawn 清理]]） |
| `IPA server is already configured` | 上次失败尝试的残留 | `ipa-server-install --uninstall`；反复失败就重装操作系统 |
| `Clock skew too great` | 时间漂移 | `chronyc tracking`；NTP 是否可达 |
| 副本安装：端口检查失败 | 服务器之间的防火墙 | 看 `ipa-replica-conncheck` 的输出；双向开放端口 |
| 修改 DNS 后副本安装失败 | 存在 `ipa-ca` 的 PTR 记录 | 删除它 |
| 客户端发现不了域 | 缺少 SRV 记录、客户端不在域内，或使用了其他解析器 | `dig SRV _ldap._tcp.idm.example.com`；`--domain=`；`resolvectl status` |
| 用户能解析但无法登录 | 没有允许的 HBAC 规则 | `ipa hbactest …`；`sudo sssctl user-checks alice`；`/var/log/sssd/sssd_idm.example.com.log` |
| `sudo` 规则被忽略 | HBAC 中缺少 `sudo` 服务，或缓存陈旧 | 在 HBAC 规则中加入 `sudo`/`sudo-i`；`sudo sss_cache -E` |
| 另一台服务器上看不到修改 | 复制问题 | `ipa-healthcheck --source ipahealthcheck.ds.replication`；`ipa-replica-manage list -v`；Directory Server 的 `errors` 日志 |
| 长时间停机后 IdM 无法启动；证书错误 | 系统证书过期 | `ipa-cert-fix`（见[[freeipa-certificate-authority_zh#13. 证书过期后的恢复\|VI.E.08 CA 第 13 节]]） |
| `getcert list` 显示 `CA_UNREACHABLE` / `NEED_CA` | CA 停止，或添加跟踪时没有 `-c IPA` | 检查 `pki-tomcatd`；用 `-c IPA` 重新添加跟踪 |
| 客户端不信任新的 CA 证书 | 没有运行 `ipa-certupdate` | 先在服务器、再在客户端上运行它；更新应用的信任库 |
| Web UI：Referer 错误或被重定向 | 没有使用服务器 FQDN 和 443 端口 | 第 2.2 节 |
| 浏览器证书警告 | 浏览器不信任根 CA | 导入它（第 2.2 节） |
| `ipa: ERROR: … Insufficient access` | 缺少角色或特权，或票据不对 | `klist`；`ipa user-show alice --all \| grep -i role`；[[freeipa-users-groups-and-policy_zh#8. 委派管理（RBAC）\|VI.E.06 RBAC]] |
| `--users=a,b` 报 "no such entry" | 用逗号分隔了多个值 | 重复该选项 |
| 限制匿名访问后应用失败 | 它们依赖匿名绑定 | 系统账户；SSSD 的 `ldap_read_rootdse`（见 [[freeipa-ldap-and-kerberos_zh#7. 限制匿名访问\|VI.E.07 LDAP 第 7 节]]） |
| 丢失 Directory Manager 密码 | – | [[freeipa-ldap-and-kerberos_zh#6. Directory Manager\|VI.E.07 LDAP 第 6 节]]（在每台服务器上用 `pwdhash` + `dse.ldif`） |

**调试开关：** `ipa -vv COMMAND`、`ipa-client-install -d`、`KRB5_TRACE=/dev/stderr kinit alice`、`sudo sssctl debug-level 9`（复现问题后阅读 `/var/log/sssd/`）、`sudo sss_cache -E`。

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
| 外部 DNS 所需的记录 | `ipa dns-update-system-records --dry-run` |
| 拓扑 | `ipa topologysegment-find domain\|ca` · `ipa topologysuffix-verify domain` |
| 用户 / 组 / 主机 | `ipa user-*` · `ipa group-*` · `ipa host-*` · `ipa hostgroup-*` |
| 这次登录会被允许吗？ | `ipa hbactest --user=USER --host=FQDN --service=sshd` |
| 客户端缓存与检查 | `sudo sss_cache -E` · `sudo sssctl user-checks USER` |
| LDAP 搜索 | `ldapsearch -Y GSSAPI -H ldaps://ipa01.idm.example.com -b dc=idm,dc=example,dc=com '(uid=alice)'` |
| 应用绑定账户 | `ipa sysaccount-add NAME --random` |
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
