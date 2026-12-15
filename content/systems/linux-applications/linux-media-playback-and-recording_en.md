---
title: "VII-G-02 Media and Recording"
permalink: notes/linux_handbook/linux_media_playback_and_recording_en
---

[[linux-media-playback-and-recording_zh|VII-G-02 中文版]] · [[systems/linux-applications/index|VII-G Linux applications]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

This page covers playing video with mpv and recording the screen on Ubuntu. The main difference between screen recorders is whether they work under **Wayland**, the newer display system that GNOME uses by default.

## 1. Play video with mpv

Install it with `sudo apt install mpv`. Its settings live in `~/.config/mpv/mpv.conf`:

```conf
no-osd-bar               # hide the on-screen seek bar
save-position-on-quit    # resume where you stopped
no-border                # borderless window
hwdec=auto-safe          # hardware decoding where known to be reliable
autofit-larger=92%       # never open larger than 92% of the screen
sub-auto=fuzzy           # load subtitles whose names roughly match
sub-font-size=40
screenshot-format=png
```

See the [mpv manual](https://mpv.io/manual/stable/). To keep playing the other videos in the same folder as a playlist, add the [autoload.lua](https://github.com/mpv-player/mpv/blob/master/TOOLS/lua/autoload.lua) script.

Ubuntu no longer offers **KMPlayer**. Use mpv or VLC instead.

## 2. Screen recording

| Recorder | Wayland | How |
|---|---|---|
| GNOME built-in | ✅ | `Ctrl+Shift+Alt+R` (or the Print Screen dialog → video mode) |
| **OBS Studio** (`obs-studio`) | ✅ through PipeWire | For anything more advanced |
| **SimpleScreenRecorder** (`simplescreenrecorder`) | ❌ X11 only | Can't record a GNOME desktop running on Wayland |

**(personal)** On X11, the older display system, I used `alias ssr='simplescreenrecorder'` and set its hotkey to `Ctrl+Shift+Alt+V` to start and pause. Other tips that only apply to X11 are in [[linux-legacy-x11-tips_en|VII-F-05 Legacy X11 Tips]].
