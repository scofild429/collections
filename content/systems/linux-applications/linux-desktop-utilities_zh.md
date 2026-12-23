---
title: "VII-G-03 桌面小工具"
unlisted: true
permalink: notes/linux_handbook/linux_desktop_utilities_zh
---

[[linux-desktop-utilities_en|VII-G-03 English]] · [[systems/linux-applications/index|VII-G Linux 桌面应用]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

这些是我每天在 Ubuntu 桌面上用的小程序：离线词典、收发邮件的 Thunderbird、把手机和电脑连起来的 KDE Connect、绘制图表的 Graphviz、几个功能单一的小工具，以及我的 Warp 终端快捷键。PDF 和媒体程序各有单独的一篇：[[linux-pdf-tools_zh|VII-G-01 PDF 工具]] 和 [[linux-media-playback-and-recording_zh|VII-G-02 媒体]]。

## 1. 词典（StarDict 格式）

StarDict 是离线词典常用的一种文件格式。下面这些程序都能读它：

```bash
sudo apt install goldendict-ng           # 图形界面；可读 StarDict、DSL、MDX 词典
sudo apt install sdcv                    # 命令行 StarDict 查询
mkdir -p ~/.stardict/dic
tar -tjf dictionary.tar.bz2              # 先查看压缩包内容
tar -xjf dictionary.tar.bz2 -C ~/.stardict/dic
```

- `tar -j` 自己就能解压 bzip2 文件，所以不用先运行 `bunzip2`。
- 供这台电脑上所有用户使用的词典，放在 `/usr/share/stardict/dic/`。
- 著名的 StarDict 词典合集以前在 `http://download.huzheng.org/`。使用之前先查看每部词典的许可证。
- 原版的 `stardict` 程序现在仍然可以安装。

## 2. 邮件：Thunderbird

- 按 `Alt` 显示菜单栏。
- 邮件过滤规则存在 `PROFILE/ImapMail/imap.gmail.com/msgFilterRules.dat`。`PROFILE` 是你的 Thunderbird 配置文件夹，在这里：

  | 安装方式 | 配置文件目录 |
  |---|---|
  | Deb / 压缩包 | `~/.thunderbird/` |
  | Snap（Ubuntu 默认） | `~/snap/thunderbird/common/.thunderbird/` |

- 用证书给邮件签名和加密（S/MIME），见下面的链接。那里也解释了为什么对方必须先给你发一封签名邮件，你才能给对方发加密邮件：[[smime-email-encryption_zh#6. 在 Thunderbird 中使用大学邮件证书|VI-A-06 S/MIME §6]]。

## 3. 手机 ↔ 电脑：KDE Connect / GSConnect

KDE Connect 通过本地网络把手机和电脑连起来。你可以在两边互传文件、共享剪贴板，还能在电脑上看到手机的通知。

```mermaid
flowchart LR
  P["手机：KDE Connect 应用"] <-->|"同一网络，<br/>端口 1714–1764 UDP/TCP"| D["电脑：GSConnect（GNOME）<br/>或 KDE Connect（KDE）"]
```

1. 在手机上安装 **KDE Connect**。
2. 在 GNOME 上安装 **GSConnect**（`gnome-shell-extension-gsconnect`），它是同一个应用的 GNOME 版本。在 KDE 上安装 KDE Connect。
3. 两边连接到同一个网络时进行配对。
4. 如果它们找不到对方，可能是被防火墙拦截了。打开下面的端口（UFW 防火墙的讲解见 [[linux-firewall-ufw-and-firewalld_zh#2. UFW|IV-F-02 防火墙 §2]]）。另外也检查一下，是不是 VPN 或访客 Wi-Fi 把设备隔开了：

   ```bash
   sudo ufw allow 1714:1764/udp
   sudo ufw allow 1714:1764/tcp
   ```

收到的文件通常放在 `~/Downloads/`。

## 4. Graphviz

Graphviz 根据一小段描述方框和箭头的文字，把图绘制出来：

```bash
dot -Tpng -O graph.dot                   # 生成 graph.dot.png
dot -Tsvg graph.dot -o graph.svg         # 指定输出文件名
```

## 5. 小工具

| 工具 | 安装 / 运行 | 说明 |
|---|---|---|
| ranger | `sudo apt install ranger` | 在终端里用的文件管理器，按键和 vim 一样 |
| 图片查看器 | `loupe image.png` 或 `eog image.png` | Loupe 是 GNOME 较新的查看器；Eye of GNOME（`eog`）是经典的那个 |
| Photopea | photopea.com（浏览器） | 在浏览器里使用的免费图片编辑器，类似 Photoshop。技巧见下面 |

Photopea 技巧：

| 目的 | 步骤 |
|---|---|
| 把扫描页的背景变白 | 图像 → 调整 → 色阶 → 用白色吸管点一下背景 |
| 去掉单一颜色的背景 | 魔棒工具，关掉*连续* → 删除 |

## 6. Warp 终端按键（个人）

**（个人）** 请在你安装的版本里确认一下：

| 按键 | 操作 |
|---|---|
| `Ctrl+F` | 接受建议的补全（视情况而定） |
| `Ctrl+N` / `Ctrl+P` | 下一个 / 上一个块 |
