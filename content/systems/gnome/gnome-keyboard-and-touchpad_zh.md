---
title: "VII-F-01 键盘与触控板"
unlisted: true
permalink: notes/linux_handbook/gnome_keyboard_and_touchpad_zh
---

[[gnome-keyboard-and-touchpad_en|VII-F-01 English]] · [[systems/gnome/index|VII-F GNOME 桌面]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

这一篇讲 GNOME + Wayland 上的键盘和触控板设置：怎样对调 Caps Lock、Ctrl、Alt 和 Super（Windows 键）这些键，怎样让键盘布局不在每次登录时被重置，我的快捷键，以及触控板选项。用 Fcitx5 输入中文见 [[ubuntu-chinese-language-support_zh#2. 用 Fcitx5 输入中文|VII-F-02 中文支持 §2]]。在较老的 X11 上做同样事情的工具（`setxkbmap`、`xinput`）见 [[linux-legacy-x11-tips_zh|VII-F-06 旧版 X11 技巧]]。

## 1. 重新映射修饰键

Ctrl、Alt、Shift 和 Super 都是 **修饰键**（modifier key）：按住它们，可以改变另一个键的作用。GNOME 有自己的一套键盘选项，用 `gsettings` 命令来改。每次 `set` 都会**替换整个选项列表**，所以下面只选一行：

```bash
gsettings set org.gnome.desktop.input-sources xkb-options "['altwin:swap_alt_win', 'ctrl:swapcaps']"
gsettings set org.gnome.desktop.input-sources xkb-options "['altwin:swap_lalt_lwin', 'ctrl:swapcaps']"
gsettings set org.gnome.desktop.input-sources xkb-options "['ctrl:nocaps']"
gsettings reset org.gnome.desktop.input-sources xkb-options     # 恢复默认
```

| 选项 | 效果 |
|---|---|
| `altwin:swap_alt_win` | 对调 Alt 和 Super（Windows 键），左右两边都对调 |
| `altwin:swap_lalt_lwin` | 只对调**左边的** Alt 和**左边的** Super |
| `ctrl:swapcaps` | 对调 Caps Lock 和左 Ctrl |
| `ctrl:nocaps` | Caps Lock 变成第二个 Ctrl 键（不是对调，所以不再有 Caps Lock） |

- 在 Apple 键盘上，Option = Alt，Command = Super。
- 列出所有选项：`grep -E '^ +(ctrl|altwin|caps):' /usr/share/X11/xkb/rules/evdev.lst`。GNOME Tweaks 应用的 **键盘 → 其他布局选项** 里也有同样的选项。
- 文字控制台和登录界面不读这些设置，它们用的是 `/etc/default/keyboard` 里的 `XKBOPTIONS="ctrl:nocaps"`。

## 2. 把键盘布局锁定为德语

<!-- 2026-09-27 从 Craft 导入：craftdocs://open?spaceId=f0e27734-d8b8-47ce-be9d-9b35def0cb70&blockId=795D0A6D-0158-46B8-ABC0-FF714C0CC66D -->

**环境：** Ubuntu · GNOME · Wayland · Fcitx5

### 2.1 现象

我把键盘设成了德语（`de`），但每次注销再登录，GNOME 都把它改回英语（`us`）。在 AccountsService（GNOME 存放账户信息的地方）里修改也没用。登录过程中总有某个程序把它覆盖掉。

先查看当前的值：

```bash
gsettings get org.gnome.desktop.input-sources sources     # GNOME 会话的布局
localectl status                                          # 系统 / 登录界面的布局
```

### 2.2 设置全系统的默认值并锁定

GNOME 把设置存在一个叫 **dconf** 的数据库里。管理员可以在里面设置一个默认值并锁定，这样你的会话里谁也改不了它，包括之前一直在覆盖它的那个程序。（锁定只是消除了症状，并不能告诉你到底是哪个程序在覆盖。）

```mermaid
flowchart LR
  P["/etc/dconf/profile/user<br/>user-db:user + system-db:local"] --> DB["/etc/dconf/db/local.d/00-keyboard<br/>sources = de"]
  DB --> L["locks/00-keyboard<br/>锁定该键"]
  L --> U["sudo dconf update"]
  U --> S["会话：布局保持 de，<br/>gsettings writable = false"]
```

1. 创建目录：

   ```bash
   sudo mkdir -p /etc/dconf/profile /etc/dconf/db/local.d/locks
   ```

2. 确保 `/etc/dconf/profile/user` 里有下面两行（其他行保持不动）：

   ```text
   user-db:user
   system-db:local
   ```

3. 在 `/etc/dconf/db/local.d/00-keyboard` 里把德语设为默认：

   ```text
   [org/gnome/desktop/input-sources]
   sources=[('xkb', 'de')]
   ```

4. 在 `/etc/dconf/db/local.d/locks/00-keyboard` 里把它锁住：

   ```text
   /org/gnome/desktop/input-sources/sources
   ```

5. 重建数据库，注销，重新登录，然后检查：

   ```bash
   sudo dconf update
   # 重新登录之后：
   gsettings get org.gnome.desktop.input-sources sources        # 应为 [('xkb', 'de')]
   gsettings writable org.gnome.desktop.input-sources sources   # 应为 false = 已锁定
   ```

### 2.3 结果与撤销方法

在本机上，登录后 GNOME 一直保持德语 QWERTZ 布局，拼音由 Fcitx5 负责：

```text
GNOME 输入源：  德语（de，QWERTZ）   ← 由 dconf 锁定
Fcitx5 输入法：
├── 键盘 - 德语
├── 拼音
└── 其他
```

**副作用：** 锁定期间，你无法在 GNOME 设置里添加或切换键盘布局。

**撤销方法：** 从锁定文件里删掉那一行，运行 `sudo dconf update`，然后重新登录。参见 [GNOME dconf 锁定指南](https://help.gnome.org/system-admin-guide/dconf-lockdown.html)。

## 3. 键盘快捷键

在这张表里，`C` 表示 Ctrl，`M` 表示 Alt（也叫 Meta），`S` 表示 Shift，`SPC` 表示空格键。

| 快捷键 | 动作 | 来源 |
|---|---|---|
| `C-M-t` | 终端 | Ubuntu 默认 |
| `C-M-Del` | 注销 | GNOME 默认 |
| `Alt+Tab` | 切换应用 | **（个人）**：默认是切换窗口；`Super+Tab` 才是切换应用 |
| `Alt+SPC` | 切换窗口 | **（个人）**：默认是打开窗口菜单 |
| `C-M-p` | Thunderbird | **（个人）** |
| `C-M-e` | Emacs | **（个人）** |
| `C-M-f` | Firefox | **（个人）** |
| `C-M-j` | Emacs 窗口 | **（个人）** |
| `C-M-w` | Emacs 词典（Wörterbuch） | **（个人）** |

要添加你自己的快捷键，打开 **设置 → 键盘 → 查看及自定义快捷键 → 自定义快捷键**。

## 4. 触控板

下面这些设置在 GNOME 上，不管是 Wayland 还是 X11 都有效：

```bash
# 右键：'areas' = 按右下角，'fingers' = 双指点按
gsettings set org.gnome.desktop.peripherals.touchpad click-method areas

# 关闭触控板 / 打开 / 仅在插入鼠标时关闭
gsettings set org.gnome.desktop.peripherals.touchpad send-events disabled
gsettings set org.gnome.desktop.peripherals.touchpad send-events enabled
gsettings set org.gnome.desktop.peripherals.touchpad send-events disabled-on-external-mouse
```

**（个人）** 放在 `~/.bashrc` 里的几个简短命令（别名），用来快速关掉和打开触控板：

```bash
alias tpOff='gsettings set org.gnome.desktop.peripherals.touchpad send-events disabled'
alias tpOn='gsettings set org.gnome.desktop.peripherals.touchpad send-events enabled'
```
