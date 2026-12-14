---
title: "VII.F.04 Blurry Text and Wrong Keys in Wayland Apps"
permalink: notes/linux_handbook/gnome_wayland_app_fixes_en
---

[[gnome-wayland-app-fixes_zh|VII.F.04 中文版]] · [[systems/linux/gnome/index|VII.F.00 GNOME desktop]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

Why some applications look fuzzy and get German keys wrong on GNOME Wayland while native GNOME apps are fine, and how running them natively on Wayland fixes it: Emacs through its PGTK build, Electron/Chromium apps through a command-line flag made permanent in their launcher. Fcitx5 itself is set up in [[ubuntu-chinese-language-support_en#2. Chinese input with Fcitx5|VII.F.02 Chinese Language Support §2]].

## 1. Symptom and cause

Check the session type with `echo $XDG_SESSION_TYPE` (`wayland` or `x11`).

**Symptom (on a ThinkPad, Ubuntu GNOME Wayland):** fuzzy text and wrong German key mapping in Emacs and in an Electron app launched as `chatgpt`, while native GNOME apps were fine. Running each app **natively on Wayland** instead of through XWayland fixed both.

```mermaid
flowchart LR
  subgraph X["X11-only app"]
    A1["App"] --> XW["XWayland<br/>render small, then stretch;<br/>extra keyboard translation"]
  end
  subgraph W["Native Wayland app"]
    A2["App"]
  end
  XW --> GS["GNOME Shell (Wayland compositor)"]
  A2 --> GS
  GS --> SCR["Screen: X11 path blurry with fractional scaling,<br/>native path sharp"]
```

Why: apps that only speak X11 run through the **XWayland** compatibility layer. With fractional scaling, XWayland windows are rendered small and then stretched (→ blur), and keyboard layout handling goes through an extra translation layer. Native Wayland apps avoid both.

## 2. Emacs: use the PGTK build

```bash
sudo apt install emacs-pgtk
```

Quit the old Emacs completely (including a running `emacs --daemon`), start the new one, and evaluate `window-system` in a graphical frame: `pgtk` means native Wayland. See [Emacs PGTK](https://www.gnu.org/software/emacs/manual/html_node/efaq/New-in-Emacs-29.html).

## 3. Electron and Chromium apps

Chromium-based apps choose X11 or Wayland with `--ozone-platform=wayland` (or `--ozone-platform-hint=auto`, which picks Wayland in a Wayland session). See [Chromium Ozone](https://chromium.googlesource.com/chromium/src.git/+/HEAD/docs/ozone_overview.md).

Many Electron apps are **single-instance**: a second launch just hands off to the running process and ignores new flags ([Electron single-instance API](https://www.electronjs.org/docs/latest/api/app#apprequestsingleinstancelockadditionaldata)). So quit the app fully first:

```bash
command -v chatgpt                          # which launcher is used
pgrep -af '^/usr/lib/chatgpt/ChatGPT'       # is an instance still running?
# Prefer the app's own Quit. If it keeps running, terminate it:
pkill -x ChatGPT

chatgpt --ozone-platform=wayland            # test: sharp text? Y/Z, @, €, ä ö ü ß correct?
```

If **Fcitx5 typing** (Pinyin) stops working in the app after the switch, add Wayland IME support. GNOME's compositor speaks *text-input-v3*, which needs a recent Chromium/Electron (per the [Fcitx5 Wayland guide](https://fcitx-im.org/wiki/Using_Fcitx_5_on_Wayland)):

```bash
chatgpt --ozone-platform=wayland --enable-wayland-ime --wayland-text-input-version=3
```

(The package at `/usr/lib/chatgpt/ChatGPT` was not identified: it may be a third-party wrapper, not an official OpenAI app.)

## 4. Make the flag permanent

Override the system launcher as described in [[gnome-desktop-entries_en#4. Override a system launcher|VII.F.03 Desktop Entries §4]]:

```bash
mkdir -p ~/.local/share/applications
cp -i /usr/share/applications/chatgpt.desktop ~/.local/share/applications/
```

Then change the `Exec` line in the copy, keeping its existing arguments and field codes. For example, `Exec=chatgpt %U` becomes:

```ini
Exec=chatgpt --ozone-platform=wayland %U
```

Update `[Desktop Action …]` lines too, run `update-desktop-database ~/.local/share/applications`, and delete the copy to undo.
