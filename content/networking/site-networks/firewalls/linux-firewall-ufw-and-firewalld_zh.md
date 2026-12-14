---
title: "IV.G.02 防火墙：UFW 或 firewalld"
unlisted: true
permalink: notes/linux_handbook/linux_firewall_ufw_and_firewalld_zh
---

[[linux-firewall-ufw-and-firewalld_en|IV.G.02 English]] · [[networking/site-networks/firewalls/index|IV.G.00 防火墙]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

本篇介绍在 Linux 主机上用 UFW（Ubuntu 默认）或 firewalld（基于区域）开放和关闭端口、为什么 Docker 发布的端口会绕过 UFW，以及停止服务与禁用服务的区别。防火墙和 DMZ 在网络中的作用见 [[firewalls-and-dmz_zh|IV.G.01 防火墙与 DMZ]]。

## 1. 只用一个防火墙管理器

只使用**一个**防火墙管理器；两个管理器同时写规则会冲突。Ubuntu 自带 **UFW**（已安装，默认未启用）。

| 管理器 | 模型 | 默认使用于 |
|---|---|---|
| UFW | 简单的允许/拒绝规则 | Ubuntu |
| firewalld | 区域（每个接口属于一个区域） | Fedora/RHEL |

## 2. UFW

```bash
sudo ufw allow OpenSSH                    # ⚠️ 通过 SSH 操作时，必须在启用之前执行，否则会把自己锁在外面
sudo ufw enable
sudo ufw status verbose
sudo ufw allow 80/tcp
sudo ufw status numbered                  # 带编号的规则
sudo ufw delete allow 80/tcp              # 或：sudo ufw delete NUMBER
```

## 3. firewalld

```bash
sudo apt install firewalld
sudo systemctl enable --now firewalld
sudo firewall-cmd --get-active-zones                 # 每个接口属于哪个区域
sudo firewall-cmd --permanent --add-port=80/tcp      # 作用于默认区域；否则加 --zone=ZONE
sudo firewall-cmd --permanent --remove-port=80/tcp
sudo firewall-cmd --reload                           # --permanent 的更改要 reload 之后才生效
sudo firewall-cmd --list-all
```

## 4. Docker 会绕过 UFW

> [!warning] Docker 会绕过 UFW
> 用 `docker run -p 8080:80` 发布的端口**即使被 UFW 拒绝**也能从网络访问，因为 Docker 会把自己的 iptables 规则插在 UFW 的规则之前。只发布到本机地址（`-p 127.0.0.1:8080:80`），或在 `DOCKER-USER` 链中过滤。

```mermaid
flowchart LR
  PKT["发往 :8080 的入站数据包"] --> DK["Docker 的 iptables 规则<br/>（先被匹配）"]
  DK -->|"已发布的端口：接受并转发"| C["容器 :80"]
  DK -.->|"对该端口永远不会到达"| UFW["UFW 规则"]
```

端口发布的说明见 [[docker-images-and-dockerfiles_zh#3. Dockerfile 指令|III.B.01 Docker 镜像 §3]]。

## 5. 停止服务与禁用服务

| 命令 | 效果 |
|---|---|
| `systemctl stop` | 立即停止 |
| `systemctl disable` | 只是不在开机时启动 |
| `systemctl disable --now` | 两者都做 |
