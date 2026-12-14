---
title: "VII.F.01 GNOME 键盘与触控板"
unlisted: true
permalink: notes/linux_handbook/gnome_keyboard_and_touchpad_zh
---

[[gnome-keyboard-and-touchpad_en|VII.F.01 English]] · [[systems/linux/gnome/index|VII.F.00 GNOME 桌面]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

本篇介绍 GNOME（Wayland）上的输入设备设置：重新映射 Caps Lock、Ctrl、Alt 和 Super；锁定键盘布局，使其在登录后不被改掉；我的快捷键；以及触控板。中文输入（Fcitx5）见 [[ubuntu-chinese-language-support_zh#2. 用 Fcitx5 输入中文|VII.F.02 中文支持 §2]]；只适用于 X11 的对应方法（`setxkbmap`、`xinput`）见 [[linux-legacy-x11-tips_zh|VII.F.05 旧版 X11 技巧]]。

## 1. 重新映射修饰键

GNOME 自己管理键盘选项，用 `gsettings` 设置。每次 `set` 都会**替换整个列表**，所以只选其中一行：

```bash
gsettings set org.gnome.desktop.input-sources xkb-options "['altwin:swap_alt_win', 'ctrl:swapcaps']"
gsettings set org.gnome.desktop.input-sources xkb-options "['altwin:swap_lalt_lwin', 'ctrl:swapcaps']"
gsettings set org.gnome.desktop.input-sources xkb-options "['ctrl:nocaps']"
gsettings reset org.gnome.desktop.input-sources xkb-options     # 恢复默认
```

| 选项 | 效果 |
|---|---|
| `altwin:swap_alt_win` | 交换 Alt 和 Super（Windows 键），左右两侧都交换 |
| `altwin:swap_lalt_lwin` | 只交换**左** Alt 和**左** Super |
| `ctrl:swapcaps` | 交换 Caps Lock 和左 Ctrl |
| `ctrl:nocaps` | Caps Lock 变成另一个 Ctrl（不交换；Caps Lock 没有了） |

- 在 Apple 键盘上，Option = Alt，Command = Super。
- 列出所有选项：`grep -E '^ +(ctrl|altwin|caps):' /usr/share/X11/xkb/rules/evdev.lst`。GNOME Tweaks 的 **键盘 → 其他布局选项** 提供同样的设置。
- 控制台和登录界面改用 `/etc/default/keyboard` 中的 `XKBOPTIONS="ctrl:nocaps"`。

## 2. 把键盘布局锁定为德语

<!-- 2026-09-27 从 Craft 导入：craftdocs://open?spaceId=f0e27734-d8b8-47ce-be9d-9b35def0cb70&blockId=795D0A6D-0158-46B8-ABC0-FF714C0CC66D -->

**环境：** Ubuntu · GNOME · Wayland · Fcitx5

**问题。** 键盘已设为德语（`de`），但每次注销再登录后，GNOME 的输入源都被重置为英语（`us`）。修改 AccountsService 也没用；登录过程中有东西覆盖了这个设置。

先查看当前的值：

```bash
gsettings get org.gnome.desktop.input-sources sources     # GNOME 会话的布局
localectl status                                          # 系统 / 登录界面的布局
```

**解决方法：系统级 dconf 默认值加锁定。** 被锁定的键不能被用户会话修改，所以无论是谁在覆盖它，都无法再覆盖了。（锁定只消除了症状，并没有查明是哪个组件在覆盖。）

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

2. 确保 `/etc/dconf/profile/user` 中包含下面两行（其他行保留）：

   ```text
   user-db:user
   system-db:local
   ```

3. 在 `/etc/dconf/db/local.d/00-keyboard` 中把德语设为默认值：

   ```text
   [org/gnome/desktop/input-sources]
   sources=[('xkb', 'de')]
   ```

4. 在 `/etc/dconf/db/local.d/locks/00-keyboard` 中锁定它：

   ```text
   /org/gnome/desktop/input-sources/sources
   ```

5. 编译数据库，注销后重新登录，然后验证：

   ```bash
   sudo dconf update
   # 重新登录之后：
   gsettings get org.gnome.desktop.input-sources sources        # 应为 [('xkb', 'de')]
   gsettings writable org.gnome.desktop.input-sources sources   # 应为 false = 已锁定
   ```

**本机上的结果：** 登录后 GNOME 保持德语 QWERTZ 布局；拼音由 Fcitx5 处理：

```text
GNOME 输入源：  德语（de，QWERTZ）   ← 由 dconf 锁定
Fcitx5 输入法：
├── 键盘 - 德语
├── 拼音
└── 其他
```

**副作用：** 锁定期间，不能在 GNOME 设置中添加或切换输入源。**撤销方法：** 从锁定文件中删除那一行，执行 `sudo dconf update`，然后重新登录。参见 [GNOME dconf 锁定指南](https://help.gnome.org/system-admin-guide/dconf-lockdown.html)。

## 3. 键盘快捷键

`C` = Ctrl，`M` = Alt（Meta），`S` = Shift，`SPC` = 空格。

| 快捷键 | 动作 | 来源 |
|---|---|---|
| `C-M-t` | 终端 | Ubuntu 默认 |
| `C-M-Del` | 注销 | GNOME 默认 |
| `Alt+Tab` | 切换应用 | **（个人）**：默认是“切换窗口”；`Super+Tab` 切换应用 |
| `Alt+SPC` | 切换窗口 | **（个人）**：默认打开窗口菜单 |
| `C-M-p` | Thunderbird | **（个人）** |
| `C-M-e` | Emacs | **（个人）** |
| `C-M-f` | Firefox | **（个人）** |
| `C-M-j` | Emacs 窗口 | **（个人）** |
| `C-M-w` | Emacs 词典（Wörterbuch） | **（个人）** |

在 **设置 → 键盘 → 查看及自定义快捷键 → 自定义快捷键** 中添加自定义快捷键。

## 4. 触控板

以下设置在 GNOME 的 Wayland 和 X11 下都有效：

```bash
# 右键：'areas' = 按右下角，'fingers' = 双指点按
gsettings set org.gnome.desktop.peripherals.touchpad click-method areas

# 关闭触控板 / 打开 / 仅在插入鼠标时关闭
gsettings set org.gnome.desktop.peripherals.touchpad send-events disabled
gsettings set org.gnome.desktop.peripherals.touchpad send-events enabled
gsettings set org.gnome.desktop.peripherals.touchpad send-events disabled-on-external-mouse
```

**（个人）** 用于快速切换的 shell 别名，放在 `~/.bashrc` 中：

```bash
alias tpOff='gsettings set org.gnome.desktop.peripherals.touchpad send-events disabled'
alias tpOn='gsettings set org.gnome.desktop.peripherals.touchpad send-events enabled'
```
