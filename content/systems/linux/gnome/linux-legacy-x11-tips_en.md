---
title: "VII.F.05 Legacy X11 Tips"
permalink: notes/linux_handbook/linux_legacy_x11_tips_en
---

[[linux-legacy-x11-tips_zh|VII.F.05 中文版]] · [[systems/linux/gnome/index|VII.F.00 GNOME desktop]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

Tools and tricks that only work in an **X11 session**: older releases such as Ubuntu 24.04, or another X11 desktop. They have no effect on GNOME Wayland, which this machine uses; the Wayland way to do the same is linked in each section.

## 1. When these apply

| Session | Use |
|---|---|
| GNOME Wayland (Ubuntu 26.04 has no Xorg session) | `gsettings`, see [[gnome-keyboard-and-touchpad_en\|VII.F.01 Keyboard and Touchpad]] |
| X11 (older releases, other desktops) | This note |

Check with `echo $XDG_SESSION_TYPE`.

## 2. Touchpad and keyboard with xinput and setxkbmap

```bash
# Touchpad on/off with xinput
xinput list                                         # find the touchpad NAME
xinput set-prop 'SYNA1D31:00 06CB:CD48 Touchpad' 'Device Enabled' 0   # (personal) my touchpad

# Caps Lock as Ctrl for the current X session (GNOME overrides this; use gsettings there)
setxkbmap -option ctrl:nocaps
```

To run `xinput` at login, put it in an autostart entry ([[gnome-desktop-entries_en#1. Where a desktop file goes|VII.F.03 Desktop Entries §1]]): `Exec=xinput set-prop "NAME" "Device Enabled" 0`. Note the **double quotes** required in `Exec`.

## 3. Force an Xorg session

On older Ubuntu releases, set `WaylandEnable=false` under `[daemon]` in `/etc/gdm3/custom.conf`, or pick "Ubuntu on Xorg" at the login screen.

## 4. Screensaver: gluqlo flip clock

[gluqlo](https://github.com/alexanderk23/gluqlo) is a hack for XScreenSaver, built from source.

1. Install `xscreensaver xscreensaver-data-extra xscreensaver-gl-extra`.
2. Add `gluqlo -root \n\` to the `programs:` list in `~/.xscreensaver`.
3. Select it as the only screensaver.
4. Autostart `xscreensaver -nosplash`.
5. Bind `xscreensaver-command -lock` to a key.

XScreenSaver cannot lock a Wayland session, and two screen lockers conflict.
