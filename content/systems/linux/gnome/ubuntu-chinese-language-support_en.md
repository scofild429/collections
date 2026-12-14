---
title: "VII.F.02 Chinese Language Support on Ubuntu"
permalink: notes/linux_handbook/ubuntu_chinese_language_support_en
---

[[ubuntu-chinese-language-support_zh|VII.F.02 中文版]] · [[systems/linux/gnome/index|VII.F.00 GNOME desktop]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

The three separate pieces of working in Chinese on Ubuntu: locales (how characters are handled), an input method (how you type them), and fonts (how documents render them, shown with pandoc). The German keyboard layout that Fcitx5 runs alongside is in [[gnome-keyboard-and-touchpad_en#2. Lock the keyboard layout to German|VII.F.01 Keyboard §2]].

| Piece | Controls | Section |
|---|---|---|
| Locale (`LANG`, `LC_CTYPE`) | Character handling, language and formats | §1 |
| Input method (Fcitx5) | Typing Chinese | §2 |
| Fonts + XeLaTeX | Rendering Chinese in a PDF | §3 |

## 1. Locales

```bash
sudo apt install language-pack-zh-hans
locale -a | grep zh                      # installed locales (shown as zh_CN.utf8)
sudo locale-gen zh_CN.UTF-8              # generate one if it's missing

export LC_CTYPE=zh_CN.UTF-8              # current shell and its children only
```

- For the desktop, set language and formats in **Settings → System → Region & Language**.
- The system-wide default lives in `/etc/default/locale` (`sudo update-locale LANG=en_US.UTF-8`).
- `LC_CTYPE=zh_CN.UTF-8` changes character handling, **not** the input method: it doesn't enable Chinese typing.

## 2. Chinese input with Fcitx5

```bash
sudo apt install fcitx5 fcitx5-chinese-addons fcitx5-config-qt im-config
im-config -n fcitx5
# Log out and back in, then open "Fcitx 5 Configuration" (fcitx5-configtool)
# and add "Pinyin" and "Keyboard - German".
```

- On GNOME Wayland the candidate window can't draw over GNOME Shell's own UI. Install the **Input Method Panel** (kimpanel) extension from extensions.gnome.org (e.g. with the *Extension Manager* app) for a properly placed candidate window.
- **Emacs**: graphical Emacs talks to Fcitx5 through XIM (X11 build) or the GTK input-method module (PGTK build, see [[gnome-wayland-app-fixes_en#2. Emacs: use the PGTK build|VII.F.04 Wayland App Fixes §2]]). Alternatively, use Emacs's own input methods (`M-x set-input-method` → `chinese-py`).
- **Electron apps** on native Wayland need extra flags: [[gnome-wayland-app-fixes_en#3. Electron and Chromium apps|VII.F.04 Wayland App Fixes §3]].
- **Legacy:** Sogou Pinyin was a vendor `.deb` built for **Fcitx 4**; it does not work as a Fcitx5 add-on.

See the [Fcitx5 setup guide](https://fcitx-im.org/wiki/Setup_Fcitx_5) and [Fcitx5 on Wayland](https://fcitx-im.org/wiki/Using_Fcitx_5_on_Wayland).

## 3. Chinese PDF with pandoc

Needs XeLaTeX, the `xeCJK` package, and an installed Chinese font:

```bash
sudo apt install texlive-xetex texlive-lang-chinese   # also pulls in xeCJK and the AR PL fonts
fc-list -f "%{family}\n" :lang=zh                     # installed Chinese fonts
pandoc test.org -o test.pdf --pdf-engine=xelatex -V CJKmainfont="AR PL KaitiM GB"
```

`CJKmainfont` sets the Chinese font via `xeCJK`; `mainfont` alone does not handle CJK text. `Noto Serif CJK SC` (package `fonts-noto-cjk`) is a good alternative. See [pandoc LaTeX variables](https://pandoc.org/MANUAL.html#variables-for-latex).
