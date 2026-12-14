---
title: "VII-F GNOME desktop"
cssclasses: [reading-index]
---

Set up input, language and application launchers on Ubuntu. The troubleshooting notes distinguish Wayland behavior from older X11 workarounds and cover laptop suspend with an external display.

- **[[gnome-keyboard-and-touchpad_en|VII-F-01 Keyboard, Touchpad]]** — Remap modifier keys, fix the layout to German and configure shortcuts and the touchpad.
- **[[ubuntu-chinese-language-support_en|VII-F-02 Chinese Support]]** — Set up locales, Fcitx5 input and fonts for Chinese text.
- **[[gnome-desktop-entries_en|VII-F-03 Desktop Entries]]** — Create `.desktop` files and choose where to put them for launchers or autostart. For tools that run on the desktop, see [[systems/linux-applications/index|VII-G Linux applications]].
- **[[gnome-wayland-app-fixes_en|VII-F-04 Wayland App Fixes]]** — Run Emacs and Electron apps natively on Wayland to address blurry text and key mapping issues.
- **[[linux-legacy-x11-tips_en|VII-F-05 Legacy X11 Tips]]** — Identify the workarounds that apply only to an X11 session.
- **[[ubuntu-lid-close-suspend-external-monitor_en|VII-F-06 Lid Close Suspend]]** — Use an `acpid` rule to suspend the laptop on lid close even when GNOME uses clamshell mode.
