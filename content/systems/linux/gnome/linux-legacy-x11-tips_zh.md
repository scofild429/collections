---
title: "VII.F.05 旧版 X11 技巧"
unlisted: true
permalink: notes/linux_handbook/linux_legacy_x11_tips_zh
---

[[linux-legacy-x11-tips_en|VII.F.05 English]] · [[systems/linux/gnome/index|VII.F.00 GNOME 桌面]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

只在 **X11 会话**中有效的工具和技巧：适用于 Ubuntu 24.04 等较旧版本，或其他 X11 桌面。它们对本机使用的 GNOME Wayland 不起作用；每节都给出了 Wayland 下对应做法的链接。

## 1. 适用范围

| 会话 | 使用 |
|---|---|
| GNOME Wayland（Ubuntu 26.04 没有 Xorg 会话） | `gsettings`，见 [[gnome-keyboard-and-touchpad_zh\|VII.F.01 键盘与触控板]] |
| X11（较旧版本、其他桌面） | 本篇 |

用 `echo $XDG_SESSION_TYPE` 检查。

## 2. 用 xinput 和 setxkbmap 设置触控板与键盘

```bash
# 用 xinput 开关触控板
xinput list                                         # 找到触控板的 NAME
xinput set-prop 'SYNA1D31:00 06CB:CD48 Touchpad' 'Device Enabled' 0   # （个人）我的触控板

# 在当前 X 会话中把 Caps Lock 当作 Ctrl（GNOME 会覆盖它；在 GNOME 中请用 gsettings）
setxkbmap -option ctrl:nocaps
```

要在登录时运行 `xinput`，把它放进自启动条目（[[gnome-desktop-entries_zh#1. 桌面文件放在哪里|VII.F.03 桌面条目 §1]]）：`Exec=xinput set-prop "NAME" "Device Enabled" 0`。注意 `Exec` 中必须使用**双引号**。

## 3. 强制使用 Xorg 会话

在较旧的 Ubuntu 版本上，在 `/etc/gdm3/custom.conf` 的 `[daemon]` 下设置 `WaylandEnable=false`，或在登录界面选择 “Ubuntu on Xorg”。

## 4. 屏保：gluqlo 翻页时钟

[gluqlo](https://github.com/alexanderk23/gluqlo) 是 XScreenSaver 的一个屏保模块，需要从源码编译。

1. 安装 `xscreensaver xscreensaver-data-extra xscreensaver-gl-extra`。
2. 在 `~/.xscreensaver` 的 `programs:` 列表中加入 `gluqlo -root \n\`。
3. 把它选为唯一的屏保。
4. 设置开机自启动 `xscreensaver -nosplash`。
5. 把 `xscreensaver-command -lock` 绑定到一个按键。

XScreenSaver 无法锁定 Wayland 会话，两个锁屏程序同时使用会冲突。
