---
title: "VII-F-05 Legacy X11 Tips"
permalink: notes/linux_handbook/linux_legacy_x11_tips_en
---

[[linux-legacy-x11-tips_zh|VII-F-05 中文版]] · [[systems/gnome/index|VII-F GNOME desktop]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

Linux has two systems for drawing windows on the screen: the older **X11** and the newer **Wayland**. The tools on this page only work in an **X11 session**, such as on older releases like Ubuntu 24.04 or on a desktop other than GNOME. They do nothing on GNOME with Wayland, which is what this machine uses. Each section links to the Wayland way of doing the same thing.

## 1. When these apply

| Session | Use |
|---|---|
| GNOME Wayland (Ubuntu 26.04 has no Xorg session) | `gsettings`, see [[gnome-keyboard-and-touchpad_en\|VII-F-01 Keyboard and Touchpad]] |
| X11 (older releases, other desktops) | This note |

To see which one you're running, type `echo $XDG_SESSION_TYPE`.

## 2. Touchpad and keyboard with xinput and setxkbmap

```bash
# Touchpad on/off with xinput
xinput list                                         # find the touchpad NAME
xinput set-prop 'SYNA1D31:00 06CB:CD48 Touchpad' 'Device Enabled' 0   # (personal) my touchpad

# Caps Lock as Ctrl for the current X session (GNOME overrides this; use gsettings there)
setxkbmap -option ctrl:nocaps
```

To run `xinput` every time you log in, put it in an autostart entry ([[gnome-desktop-entries_en#1. Where a desktop file goes|VII-F-03 Desktop Entries §1]]): `Exec=xinput set-prop "NAME" "Device Enabled" 0`. The `Exec` line needs **double quotes**, not single ones.

## 3. Force an Xorg session

On older Ubuntu releases, you can turn Wayland off. Set `WaylandEnable=false` under `[daemon]` in `/etc/gdm3/custom.conf`, or choose "Ubuntu on Xorg" on the login screen.

## 4. Screensaver: gluqlo flip clock

[gluqlo](https://github.com/alexanderk23/gluqlo) is a flip-clock screensaver for XScreenSaver. You build it from its source code.

1. Install `xscreensaver xscreensaver-data-extra xscreensaver-gl-extra`.
2. Add `gluqlo -root \n\` to the `programs:` list in `~/.xscreensaver`.
3. Select it as the only screensaver.
4. Start `xscreensaver -nosplash` automatically at login.
5. Bind `xscreensaver-command -lock` to a key.

XScreenSaver can't lock a Wayland session, and running two screen lockers at once causes conflicts.
