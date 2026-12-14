---
title: "VII.G.03 桌面小工具"
unlisted: true
permalink: notes/linux_handbook/linux_desktop_utilities_zh
---

[[linux-desktop-utilities_en|VII.G.03 English]] · [[systems/linux/applications/index|VII.G.00 Linux 桌面应用]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

Ubuntu 桌面上的日常小程序：离线词典、Thunderbird、用 KDE Connect 连接手机与电脑、Graphviz、几个单一用途的工具，以及我的 Warp 终端按键。PDF 和媒体程序各有单独的笔记：[[linux-pdf-tools_zh|VII.G.01 PDF 工具]] 和 [[linux-media-playback-and-recording_zh|VII.G.02 媒体]]。

## 1. 词典（StarDict 格式）

```bash
sudo apt install goldendict-ng           # 图形界面；可读 StarDict、DSL、MDX 词典
sudo apt install sdcv                    # 命令行 StarDict 查询
mkdir -p ~/.stardict/dic
tar -tjf dictionary.tar.bz2              # 先查看压缩包内容
tar -xjf dictionary.tar.bz2 -C ~/.stardict/dic
```

- `tar -j` 本身就能处理 bzip2，所以不要先运行 `bunzip2`。
- 系统范围的词典放在 `/usr/share/stardict/dic/`。
- 经典的 StarDict 词典合集曾位于 `http://download.huzheng.org/`；请检查每部词典的许可证。
- 原版 `stardict` 图形程序也仍有软件包。

## 2. 邮件：Thunderbird

- 按 `Alt` 显示菜单栏。
- 过滤规则文件：`PROFILE/ImapMail/imap.gmail.com/msgFilterRules.dat`，其中 `PROFILE` 位于：

  | 安装方式 | 配置文件目录 |
  |---|---|
  | Deb / 压缩包 | `~/.thunderbird/` |
  | Snap（Ubuntu 默认） | `~/snap/thunderbird/common/.thunderbird/` |

- 用证书签名和加密邮件（S/MIME），包括为什么要先收到对方的签名邮件，才能给对方发加密邮件：[[smime-email-encryption_zh#6. 在 Thunderbird 中使用大学邮件证书|VI.A.06 S/MIME §6]]。

## 3. 手机 ↔ 电脑：KDE Connect / GSConnect

```mermaid
flowchart LR
  P["手机：KDE Connect 应用"] <-->|"同一网络，<br/>端口 1714–1764 UDP/TCP"| D["电脑：GSConnect（GNOME）<br/>或 KDE Connect（KDE）"]
```

1. 在手机上安装 **KDE Connect**。
2. 在 GNOME 上安装 **GSConnect**（`gnome-shell-extension-gsconnect`，同一协议的 GNOME 实现），在 KDE 上安装 KDE Connect。
3. 在同一网络中配对。
4. 如果它们找不到对方，打开端口（UFW 本身见 [[linux-firewall-ufw-and-firewalld_zh#2. UFW|IV.G.02 防火墙 §2]]），或检查 VPN / 访客 Wi-Fi 的客户端隔离：

   ```bash
   sudo ufw allow 1714:1764/udp
   sudo ufw allow 1714:1764/tcp
   ```

收到的文件通常位于 `~/Downloads/`。

## 4. Graphviz

```bash
dot -Tpng -O graph.dot                   # 生成 graph.dot.png
dot -Tsvg graph.dot -o graph.svg         # 指定输出文件名
```

## 5. 小工具

| 工具 | 安装 / 运行 | 说明 |
|---|---|---|
| ranger | `sudo apt install ranger` | 使用 vim 按键的终端文件管理器 |
| 图片查看器 | `loupe image.png` 或 `eog image.png` | Loupe 是 GNOME 较新的查看器；Eye of GNOME（`eog`）是经典的那个 |
| Photopea | photopea.com（浏览器） | 见下面的技巧 |

Photopea 技巧：

| 目的 | 步骤 |
|---|---|
| 把扫描件背景变白 | 图像 → 调整 → 色阶 → 用白色吸管点击背景 |
| 去除纯色背景 | 魔棒工具，关闭*连续* → 删除 |

## 6. Warp 终端按键（个人）

**（个人）** 请在已安装的版本中确认：

| 按键 | 操作 |
|---|---|
| `Ctrl+F` | 接受自动建议（取决于上下文） |
| `Ctrl+N` / `Ctrl+P` | 下一个 / 上一个块 |
