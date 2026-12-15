---
title: "VII-G-02 媒体播放与录屏"
unlisted: true
permalink: notes/linux_handbook/linux_media_playback_and_recording_zh
---

[[linux-media-playback-and-recording_en|VII-G-02 English]] · [[systems/linux-applications/index|VII-G Linux 桌面应用]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

这一篇讲在 Ubuntu 上用 mpv 播放视频，以及怎么录屏。各种录屏工具最大的区别，是能不能在 **Wayland** 下工作。Wayland 是较新的显示系统，GNOME 默认就用它。

## 1. 用 mpv 播放视频

用 `sudo apt install mpv` 安装。它的设置放在 `~/.config/mpv/mpv.conf`：

```conf
no-osd-bar               # 隐藏屏幕上的进度条
save-position-on-quit    # 下次从停止处继续播放
no-border                # 无边框窗口
hwdec=auto-safe          # 在已知可靠的情况下使用硬件解码
autofit-larger=92%       # 打开时窗口绝不超过屏幕的 92%
sub-auto=fuzzy           # 加载文件名大致匹配的字幕
sub-font-size=40
screenshot-format=png
```

参见 [mpv 手册](https://mpv.io/manual/stable/)。想接着把同一文件夹里的其他视频当作播放列表一直放下去，就加上 [autoload.lua](https://github.com/mpv-player/mpv/blob/master/TOOLS/lua/autoload.lua) 脚本。

Ubuntu 已经不再提供 **KMPlayer**，改用 mpv 或 VLC 吧。

## 2. 录屏

| 录屏工具 | Wayland | 用法 |
|---|---|---|
| GNOME 自带 | ✅ | `Ctrl+Shift+Alt+R`（或者在截屏对话框里切到录像模式） |
| **OBS Studio**（`obs-studio`） | ✅ 通过 PipeWire | 需要更高级的功能时用它 |
| **SimpleScreenRecorder**（`simplescreenrecorder`） | ❌ 只支持 X11 | 录不了运行在 Wayland 上的 GNOME 桌面 |

**（个人）** 在较老的显示系统 X11 下，我用过 `alias ssr='simplescreenrecorder'`，并把它的快捷键设成 `Ctrl+Shift+Alt+V`，用来开始和暂停。其他只适用于 X11 的技巧见 [[linux-legacy-x11-tips_zh|VII-F-05 旧版 X11 技巧]]。
