---
title: "VI-D-02 SSH 客户端与服务器"
unlisted: true
permalink: notes/linux_handbook/linux_ssh_client_and_server_zh
---

[[linux-ssh-client-and-server_en|VI-D-02 English]] · [[security/ssh/index|VI-D SSH]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

**SSH** 让你通过网络登录另一台电脑，像坐在它面前一样在上面敲命令。这一篇讲 Ubuntu 上日常怎么用 SSH：用密钥代替密码登录、给服务器起简短的别名、记住你密钥的 agent、让 SSH 服务器（`sshd`）更安全，以及我当年怎样申请到一台 GWDG 云主机。SSH 为什么有主机密钥和用户密钥、SSH 证书怎样工作，见 [[ssh-host-and-user-keys_zh|VI-D-01 SSH 主机密钥与用户密钥]]。

## 1. 密钥与免密登录

```bash
ssh-keygen -t ed25519 -C "LABEL"         # 除非已有密钥，否则使用默认路径；设置口令
ssh-copy-id user@host                    # 把公钥追加到服务器的 authorized_keys
ssh user@host                            # 现在用密钥登录
```

- `ssh-copy-id localhost` 会装好你的密钥，让你以当前用户登录**你自己的机器**；那些用 SSH 连 `localhost` 的工具需要这样（比如 Hadoop、一些 MPI 环境）。
- 文件权限太松时，密钥登录会悄悄失败：`chmod 700 ~/.ssh`，以及 `chmod 600 ~/.ssh/authorized_keys ~/.ssh/id_ed25519`。
- 脚本里要用密钥配合 `ssh-agent`，千万别把密码写进脚本。
- 整个集群里每台机器都要能登录其他每一台时，按[[ssh-key-mesh-for-ansible-and-hpc_zh|VI-D-03 面向 Ansible 与 HPC 的 SSH 密钥网格]]用 Ansible 分发密钥。

## 2. 客户端配置：主机别名

`~/.ssh/config`：

```text
Host gwdg
    HostName 203.0.113.10
    User cloud
    IdentityFile ~/.ssh/id_ed25519
```

现在只要 `ssh gwdg` 就够了，`scp`/`rsync`/Git 也用同一个别名。

## 3. SSH agent

agent 替你拿着已经解锁的密钥，你就不用每次都输它的口令。GNOME 已经在跑一个了。其他地方：

```bash
eval "$(ssh-agent -s)"                   # 只有 `ssh-add -l` 连不上时才启动一个
ssh-add ~/.ssh/id_ed25519                # 每个会话解锁一次密钥
```

## 4. 服务器加固

把设置写进一个附加的小配置文件（drop-in），比如 `/etc/ssh/sshd_config.d/10-local.conf`：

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

- 每个设置都是**先读到的值算数**，而这些附加文件按名字顺序、在主文件之前读。给你的文件一个小编号，让它压过比如 `50-cloud-init.conf`。
- 用普通用户登录再用 `sudo`；很少需要用 root 直接 SSH 登录。`prohibit-password` 只让 root 用密钥进来；`no` 则完全不让。
- ⚠️ 应用前先测试，试新连接时**别关掉当前会话**，免得把自己锁在外面：

```bash
sudo sshd -t                              # 语法检查；没有输出 = 正常
sudo systemctl reload ssh
```

- Ubuntu 只在有人连接时才启动 sshd（**套接字激活**，socket activation，`ssh.socket`）。改了 `Port` 或 `ListenAddress` 后，运行 `sudo systemctl daemon-reload && sudo systemctl restart ssh.socket`。
- 如果用 UFW 防火墙，先放行 SSH 再打开它：[[linux-firewall-ufw-and-firewalld_zh#2. UFW|IV-H-02 防火墙 §2]]。

## 5. 示例：GWDG 云服务器（历史记录）

**（个人）**我当年怎样申请到一台 GWDG 云主机。我没有按 GWDG 现在的服务重新核对过；照做之前先找 GWDG 确认。

1. 用大学邮箱给 support@gwdg.de 发邮件，申请云服务器的使用权。
2. GWDG 网站 → Cloud Server → Self-service → Create Instance。
3. 打开 VNC 控制台激活账户；把密码存好。
4. 连接：`ssh cloud@IP`（或者用 §2 里的 `Host gwdg` 条目）。
