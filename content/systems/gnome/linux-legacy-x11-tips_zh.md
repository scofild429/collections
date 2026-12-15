---
title: "VII-F-05 旧版 X11 技巧"
unlisted: true
permalink: notes/linux_handbook/linux_legacy_x11_tips_zh
---

[[linux-legacy-x11-tips_en|VII-F-05 English]] · [[systems/gnome/index|VII-F GNOME 桌面]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

Linux 有两套在屏幕上绘制窗口的显示系统：较老的 **X11** 和较新的 **Wayland**。这一篇里的工具只在 **X11 会话**里有用，比如 Ubuntu 24.04 这样的较老版本，或者 GNOME 以外的桌面。在本机用的 GNOME + Wayland 上，它们不起作用。每一节都附有链接，指向在 Wayland 下完成同一件事的方法。

## 1. 适用范围

| 会话 | 用什么 |
|---|---|
| GNOME Wayland（Ubuntu 26.04 没有 Xorg 会话） | `gsettings`，见 [[gnome-keyboard-and-touchpad_zh\|VII-F-01 键盘与触控板]] |
| X11（较老版本、其他桌面） | 这一篇 |

想知道自己用的是哪一种，输入 `echo $XDG_SESSION_TYPE`。

## 2. 用 xinput 和 setxkbmap 设置触控板与键盘

```bash
# 用 xinput 开关触控板
xinput list                                         # 找到触控板的 NAME
xinput set-prop 'SYNA1D31:00 06CB:CD48 Touchpad' 'Device Enabled' 0   # （个人）我的触控板

# 在当前 X 会话中把 Caps Lock 当作 Ctrl（GNOME 会覆盖它；在 GNOME 中请用 gsettings）
setxkbmap -option ctrl:nocaps
```

要让 `xinput` 在每次登录时都运行，把它放进一个自启动条目（[[gnome-desktop-entries_zh#1. 桌面文件放在哪里|VII-F-03 桌面条目 §1]]）：`Exec=xinput set-prop "NAME" "Device Enabled" 0`。`Exec` 这一行要用**双引号**，不能用单引号。

## 3. 强制使用 Xorg 会话

在较老的 Ubuntu 版本上，你可以禁用 Wayland：在 `/etc/gdm3/custom.conf` 的 `[daemon]` 下设置 `WaylandEnable=false`，或者在登录界面选 “Ubuntu on Xorg”。

## 4. 屏保：gluqlo 翻页时钟

[gluqlo](https://github.com/alexanderk23/gluqlo) 是 XScreenSaver 的一个翻页时钟屏保，要从源代码自己编译。

1. 安装 `xscreensaver xscreensaver-data-extra xscreensaver-gl-extra`。
2. 在 `~/.xscreensaver` 的 `programs:` 列表中加入 `gluqlo -root \n\`。
3. 把它选为唯一的屏保。
4. 让 `xscreensaver -nosplash` 在登录时自动启动。
5. 把 `xscreensaver-command -lock` 绑到一个按键上。

XScreenSaver 锁不了 Wayland 会话，而且两个锁屏程序同时运行会互相冲突。
