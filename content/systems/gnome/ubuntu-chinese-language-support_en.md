---
title: "VII-F-02 Chinese Support"
permalink: notes/linux_handbook/ubuntu_chinese_language_support_en
---

[[ubuntu-chinese-language-support_zh|VII-F-02 中文版]] · [[systems/gnome/index|VII-F GNOME desktop]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

Working in Chinese on Ubuntu takes three separate pieces, and setting up one doesn't set up the others. The **locale** decides how the system handles characters and formats, the **input method** lets you type Chinese, and **fonts** let documents show it. The last piece is shown here with pandoc, a tool that turns text files into PDFs. The German keyboard layout that runs next to the input method is covered in [[gnome-keyboard-and-touchpad_en#2. Lock the keyboard layout to German|VII-F-01 Keyboard §2]].

| Piece | Controls | Section |
|---|---|---|
| Locale (`LANG`, `LC_CTYPE`) | How characters are handled, the language, date and number formats | §1 |
| Input method (Fcitx5) | Typing Chinese | §2 |
| Fonts + XeLaTeX | Showing Chinese in a PDF | §3 |

## 1. Locales

A **locale** is a bundle of language settings: the character set, the language of messages and how dates and numbers look.

```bash
sudo apt install language-pack-zh-hans
locale -a | grep zh                      # installed locales (shown as zh_CN.utf8)
sudo locale-gen zh_CN.UTF-8              # generate one if it's missing

export LC_CTYPE=zh_CN.UTF-8              # current shell and its children only
```

- For the desktop, choose the language and formats in **Settings → System → Region & Language**.
- The default for the whole system is stored in `/etc/default/locale` (`sudo update-locale LANG=en_US.UTF-8`).
- `LC_CTYPE=zh_CN.UTF-8` only changes how characters are handled. It does **not** let you type Chinese. That's the input method's job.

## 2. Chinese input with Fcitx5

An **input method** turns what you type on a normal keyboard into Chinese characters. With Pinyin, you type the sound and pick the character from a small list, the candidate window. Fcitx5 is the input method framework used here.

```bash
sudo apt install fcitx5 fcitx5-chinese-addons fcitx5-config-qt im-config
im-config -n fcitx5
# Log out and back in, then open "Fcitx 5 Configuration" (fcitx5-configtool)
# and add "Pinyin" and "Keyboard - German".
```

- On GNOME with Wayland, the candidate window can't appear over GNOME's own panels and menus. To put it in the right place, install the **Input Method Panel** (kimpanel) extension from extensions.gnome.org, for example with the *Extension Manager* app.
- **Emacs**: the graphical Emacs connects to Fcitx5 through XIM in the X11 version, or through GTK in the PGTK version ([[gnome-wayland-app-fixes_en#2. Emacs: use the PGTK build|VII-F-04 Wayland App Fixes §2]]). You can also use Emacs's built-in input methods instead (`M-x set-input-method` → `chinese-py`).
- **Electron apps** running directly on Wayland need extra options: [[gnome-wayland-app-fixes_en#3. Electron and Chromium apps|VII-F-04 Wayland App Fixes §3]].
- **Older setups:** Sogou Pinyin came as a `.deb` built for **Fcitx 4**. It doesn't work as a Fcitx5 add-on.

See the [Fcitx5 setup guide](https://fcitx-im.org/wiki/Setup_Fcitx_5) and [Fcitx5 on Wayland](https://fcitx-im.org/wiki/Using_Fcitx_5_on_Wayland).

## 3. Chinese PDF with pandoc

pandoc makes PDFs through LaTeX, a typesetting system. For Chinese, it needs the XeLaTeX engine, the `xeCJK` package and a Chinese font installed on the computer:

```bash
sudo apt install texlive-xetex texlive-lang-chinese   # also pulls in xeCJK and the AR PL fonts
fc-list -f "%{family}\n" :lang=zh                     # installed Chinese fonts
pandoc test.org -o test.pdf --pdf-engine=xelatex -V CJKmainfont="AR PL KaitiM GB"
```

`CJKmainfont` chooses the Chinese font through `xeCJK`. Setting only `mainfont` doesn't cover Chinese text. `Noto Serif CJK SC` (package `fonts-noto-cjk`) is a good alternative font. See [pandoc LaTeX variables](https://pandoc.org/MANUAL.html#variables-for-latex).
