---
title: "VI.D.02 SSH 客户端与服务器"
unlisted: true
permalink: notes/linux_handbook/linux_ssh_client_and_server_zh
---

[[linux-ssh-client-and-server_en|VI.D.02 English]] · [[security/access/ssh/index|VI.D.00 SSH]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

Ubuntu 上日常使用 SSH：密钥登录、简短的主机别名、agent、加固 `sshd`，以及我当年申请 GWDG 云主机的过程。SSH 为什么有主机密钥和用户密钥、SSH 证书如何工作，见 [[ssh-host-and-user-keys_zh|VI.D.01 SSH 主机密钥与用户密钥]]。

## 1. 密钥与免密登录

```bash
ssh-keygen -t ed25519 -C "LABEL"         # 除非已有密钥，否则使用默认路径；设置口令
ssh-copy-id user@host                    # 把公钥追加到服务器的 authorized_keys
ssh user@host                            # 现在用密钥登录
```

- `ssh-copy-id localhost` 会安装你的密钥，用于以当前用户登录**你自己的机器**；那些通过 SSH 连接 `localhost` 的工具需要它（例如 Hadoop、某些 MPI 环境）。
- 权限过于宽松时，密钥登录会无声无息地失败：`chmod 700 ~/.ssh`，以及 `chmod 600 ~/.ssh/authorized_keys ~/.ssh/id_ed25519`。
- 脚本中要配合 `ssh-agent` 使用密钥，绝不能写明文密码。
- 对整个集群，每个节点都要能登录其他每个节点时，按[[ssh-key-mesh-for-ansible-and-hpc_zh|VI.D.03 面向 Ansible 与 HPC 的 SSH 密钥网格]]用 Ansible 分发密钥。

## 2. 客户端配置：主机别名

`~/.ssh/config`：

```text
Host gwdg
    HostName 203.0.113.10
    User cloud
    IdentityFile ~/.ssh/id_ed25519
```

现在只要 `ssh gwdg` 就行，`scp`/`rsync`/Git 也使用同一个别名。

## 3. SSH agent

GNOME 已经运行了一个 agent。在其他环境中：

```bash
eval "$(ssh-agent -s)"                   # 只有 `ssh-add -l` 连不上时才启动一个
ssh-add ~/.ssh/id_ed25519                # 每个会话解锁一次密钥
```

## 4. 服务器加固

把设置写进一个 drop-in 文件，例如 `/etc/ssh/sshd_config.d/10-local.conf`：

```text
PasswordAuthentication no
PermitRootLogin prohibit-password
# AllowUsers alice bob        # 如果存在，只有这些用户可以登录
```

```mermaid
flowchart LR
  D1["sshd_config.d/10-local.conf"] --> D2["sshd_config.d/50-cloud-init.conf"] --> MAIN["/etc/ssh/sshd_config"]
  D1 -.->|"最先读到的值生效"| WIN["实际生效的设置"]
```

- 每个设置都是**最先读到的值生效**，而 drop-in 文件按名字顺序、在主配置文件之前读取。给你的文件起一个编号小的名字，让它优先于 `50-cloud-init.conf` 等文件。
- 以普通用户登录再用 `sudo`；很少需要 root 直接 SSH 登录。`prohibit-password` 只允许 root 用密钥登录；`no` 完全禁止。
- ⚠️ 应用前先测试，测试新连接时**保持当前会话不要关闭**：

```bash
sudo sshd -t                              # 语法检查；没有输出 = 正常
sudo systemctl reload ssh
```

- Ubuntu 通过**套接字激活**（`ssh.socket`）启动 sshd。修改 `Port` 或 `ListenAddress` 后，执行 `sudo systemctl daemon-reload && sudo systemctl restart ssh.socket`。
- 如果启用了 UFW，要先放行 SSH 再启用：[[linux-firewall-ufw-and-firewalld_zh#2. UFW|IV.G.02 防火墙 §2]]。

## 5. 示例：GWDG 云服务器（历史记录）

**（个人）** 我当年申请 GWDG 云主机的过程。未按 GWDG 当前的服务重新核对；照做之前请先向 GWDG 确认。

1. 用大学邮箱给 support@gwdg.de 发邮件，申请云服务器权限。
2. GWDG 网站 → Cloud Server → Self-service → Create Instance。
3. 打开 VNC 控制台激活账户；保存密码。
4. 连接：`ssh cloud@IP`（或使用第 2 节中的 `Host gwdg` 条目）。
