---
title: "VII.G.02 Media Playback and Screen Recording"
permalink: notes/linux_handbook/linux_media_playback_and_recording_en
---

[[linux-media-playback-and-recording_zh|VII.G.02 中文版]] · [[systems/linux/applications/index|VII.G.00 Linux applications]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

Playing video with mpv and recording the screen on Ubuntu. Screen recorders differ mainly in whether they work under Wayland, GNOME's default session.

## 1. Play video with mpv

Install with `sudo apt install mpv`. The config lives in `~/.config/mpv/mpv.conf`:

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

See the [mpv manual](https://mpv.io/manual/stable/). To play the rest of a folder as a playlist, use the [autoload.lua](https://github.com/mpv-player/mpv/blob/master/TOOLS/lua/autoload.lua) script.

**KMPlayer** is no longer packaged in Ubuntu; use mpv or VLC.

## 2. Screen recording

| Recorder | Wayland | How |
|---|---|---|
| GNOME built-in | ✅ | `Ctrl+Shift+Alt+R` (or the Print Screen dialog → video mode) |
| **OBS Studio** (`obs-studio`) | ✅ through PipeWire | For anything more advanced |
| **SimpleScreenRecorder** (`simplescreenrecorder`) | ❌ X11 only | Can't capture a GNOME Wayland desktop |

**(personal)** On X11 I used `alias ssr='simplescreenrecorder'` and its configurable hotkey `Ctrl+Shift+Alt+V` to start/pause. Other X11-only tips are in [[linux-legacy-x11-tips_en|VII.F.05 Legacy X11 Tips]].
