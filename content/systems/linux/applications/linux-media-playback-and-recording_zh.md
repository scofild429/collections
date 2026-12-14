---
title: "VII.G.02 媒体播放与录屏"
unlisted: true
permalink: notes/linux_handbook/linux_media_playback_and_recording_zh
---

[[linux-media-playback-and-recording_en|VII.G.02 English]] · [[systems/linux/applications/index|VII.G.00 Linux 桌面应用]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

在 Ubuntu 上用 mpv 播放视频以及录制屏幕。各种录屏工具的主要区别在于能否在 Wayland（GNOME 的默认会话）下工作。

## 1. 用 mpv 播放视频

用 `sudo apt install mpv` 安装。配置文件位于 `~/.config/mpv/mpv.conf`：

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

参见 [mpv 手册](https://mpv.io/manual/stable/)。要把文件夹中其余的文件作为播放列表播放，使用 [autoload.lua](https://github.com/mpv-player/mpv/blob/master/TOOLS/lua/autoload.lua) 脚本。

**KMPlayer** 已不再收录在 Ubuntu 软件包中；请使用 mpv 或 VLC。

## 2. 录屏

| 录屏工具 | Wayland | 用法 |
|---|---|---|
| GNOME 内置 | ✅ | `Ctrl+Shift+Alt+R`（或在截屏对话框中切换到录像模式） |
| **OBS Studio**（`obs-studio`） | ✅ 通过 PipeWire | 用于更复杂的需求 |
| **SimpleScreenRecorder**（`simplescreenrecorder`） | ❌ 仅支持 X11 | 无法录制 GNOME 的 Wayland 桌面 |

**（个人）** 在 X11 下我用过 `alias ssr='simplescreenrecorder'`，并用它可配置的快捷键 `Ctrl+Shift+Alt+V` 开始/暂停。其他仅适用于 X11 的技巧见 [[linux-legacy-x11-tips_zh|VII.F.05 旧版 X11 技巧]]。
