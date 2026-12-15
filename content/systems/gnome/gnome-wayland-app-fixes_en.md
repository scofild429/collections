---
title: "VII-F-04 Wayland App Fixes"
permalink: notes/linux_handbook/gnome_wayland_app_fixes_en
---

[[gnome-wayland-app-fixes_zh|VII-F-04 中文版]] · [[systems/gnome/index|VII-F GNOME desktop]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

On GNOME with Wayland, some apps look blurry and get German keys wrong, while GNOME's own apps look fine. This page explains why, and how to fix it by making those apps use Wayland directly. For Emacs that means installing its PGTK version. For apps built on Electron or Chromium, it means adding a startup option and saving it in their launcher. Setting up Fcitx5 itself is covered in [[ubuntu-chinese-language-support_en#2. Chinese input with Fcitx5|VII-F-02 Chinese Language Support §2]].

## 1. Symptom and cause

To see which display system you're using, type `echo $XDG_SESSION_TYPE`. It prints `wayland` or `x11`.

**What I saw (on a ThinkPad, Ubuntu GNOME Wayland):** blurry text and wrong German keys in Emacs and in an Electron app started as `chatgpt`. GNOME's own apps were fine. Running each app **directly on Wayland**, rather than through XWayland, fixed both problems.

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

Why it happens: apps that only understand the older X11 system run through **XWayland**, a go-between that translates for them. With **fractional scaling** (a screen zoom such as 125% or 150%), XWayland draws the window small and then stretches it, which blurs it. Key presses also pass through an extra translation step, and that's where the German layout goes wrong. Apps that speak Wayland directly skip both steps.

## 2. Emacs: use the PGTK build

```bash
sudo apt install emacs-pgtk
```

Close the old Emacs completely, including any `emacs --daemon` running in the background. Start the new one, and in a graphical window evaluate `window-system`. If it says `pgtk`, Emacs is running directly on Wayland. See [Emacs PGTK](https://www.gnu.org/software/emacs/manual/html_node/efaq/New-in-Emacs-29.html).

## 3. Electron and Chromium apps

Many desktop apps are built on Electron, which is based on the Chromium browser. They pick X11 or Wayland with the option `--ozone-platform=wayland`. You can also use `--ozone-platform-hint=auto`, which picks Wayland whenever you're in a Wayland session. See [Chromium Ozone](https://chromium.googlesource.com/chromium/src.git/+/HEAD/docs/ozone_overview.md).

Many Electron apps only allow **one copy at a time**. If one is already running, starting it again just passes the request to the running copy and ignores any new options ([Electron single-instance API](https://www.electronjs.org/docs/latest/api/app#apprequestsingleinstancelockadditionaldata)). So close the app completely first:

```bash
command -v chatgpt                          # which launcher is used
pgrep -af '^/usr/lib/chatgpt/ChatGPT'       # is an instance still running?
# Prefer the app's own Quit. If it keeps running, terminate it:
pkill -x ChatGPT

chatgpt --ozone-platform=wayland            # test: sharp text? Y/Z, @, €, ä ö ü ß correct?
```

If **typing Chinese with Fcitx5** (Pinyin) stops working in the app after the switch, turn on Wayland input-method support. GNOME uses a method called *text-input-v3*, which needs a recent version of Chromium or Electron (according to the [Fcitx5 Wayland guide](https://fcitx-im.org/wiki/Using_Fcitx_5_on_Wayland)):

```bash
chatgpt --ozone-platform=wayland --enable-wayland-ime --wayland-text-input-version=3
```

(I couldn't tell where the package at `/usr/lib/chatgpt/ChatGPT` came from. It may be a third-party wrapper rather than an official OpenAI app.)

## 4. Make the flag permanent

Make your own copy of the app's launcher, as described in [[gnome-desktop-entries_en#4. Override a system launcher|VII-F-03 Desktop Entries §4]]:

```bash
mkdir -p ~/.local/share/applications
cp -i /usr/share/applications/chatgpt.desktop ~/.local/share/applications/
```

Then change the `Exec` line in the copy. Keep what's already on the line and add the option. For example, `Exec=chatgpt %U` becomes:

```ini
Exec=chatgpt --ozone-platform=wayland %U
```

Change any `[Desktop Action …]` lines the same way, then run `update-desktop-database ~/.local/share/applications`. To undo, delete the copy.
