---
title: "VII-F-01 Keyboard, Touchpad"
permalink: notes/linux_handbook/gnome_keyboard_and_touchpad_en
---

[[gnome-keyboard-and-touchpad_zh|VII-F-01 中文版]] · [[systems/gnome/index|VII-F GNOME desktop]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

This page covers keyboard and touchpad settings on GNOME with Wayland. It shows how to swap keys such as Caps Lock, Ctrl, Alt and Super (the Windows key), how to stop the keyboard layout from resetting at every login, my shortcuts and the touchpad options. Typing Chinese with Fcitx5 is in [[ubuntu-chinese-language-support_en#2. Chinese input with Fcitx5|VII-F-02 Chinese Language Support §2]]. The older X11 tools that do the same jobs (`setxkbmap`, `xinput`) are in [[linux-legacy-x11-tips_en|VII-F-06 Legacy X11 Tips]].

## 1. Remap modifier keys

Ctrl, Alt, Shift and Super are **modifier keys**: you hold them down to change what another key does. GNOME keeps its own keyboard options, and you change them with the `gsettings` command. Each `set` **replaces the whole list** of options, so pick just one of these lines:

```bash
gsettings set org.gnome.desktop.input-sources xkb-options "['altwin:swap_alt_win', 'ctrl:swapcaps']"
gsettings set org.gnome.desktop.input-sources xkb-options "['altwin:swap_lalt_lwin', 'ctrl:swapcaps']"
gsettings set org.gnome.desktop.input-sources xkb-options "['ctrl:nocaps']"
gsettings reset org.gnome.desktop.input-sources xkb-options     # back to default
```

| Option | Effect |
|---|---|
| `altwin:swap_alt_win` | Swap Alt and Super (Windows key), both sides |
| `altwin:swap_lalt_lwin` | Swap only **left** Alt and **left** Super |
| `ctrl:swapcaps` | Swap Caps Lock and left Ctrl |
| `ctrl:nocaps` | Caps Lock becomes a second Ctrl key (no swap, so you lose Caps Lock) |

- On an Apple keyboard, Option = Alt and Command = Super.
- To list every option: `grep -E '^ +(ctrl|altwin|caps):' /usr/share/X11/xkb/rules/evdev.lst`. The GNOME Tweaks app has the same options under **Keyboard → Additional Layout Options**.
- The text console and the login screen don't read these settings. They use `XKBOPTIONS="ctrl:nocaps"` in `/etc/default/keyboard` instead.

## 2. Lock the keyboard layout to German

<!-- Imported from Craft on 2026-09-27: craftdocs://open?spaceId=f0e27734-d8b8-47ce-be9d-9b35def0cb70&blockId=795D0A6D-0158-46B8-ABC0-FF714C0CC66D -->

**Environment:** Ubuntu · GNOME · Wayland · Fcitx5

### 2.1 Symptom

I set the keyboard to German (`de`), but every time I logged out and back in, GNOME had switched it back to English (`us`). Changing the setting in AccountsService (where GNOME stores account details) didn't help. Something kept overwriting it during login.

First, check the current values:

```bash
gsettings get org.gnome.desktop.input-sources sources     # GNOME session layout
localectl status                                          # system / login-screen layout
```

### 2.2 Set a system-wide default and lock it

GNOME stores its settings in a database called **dconf**. An administrator can set a default there and lock it, and then nothing in your session can change it, including whatever was overwriting it. (The lock fixes the symptom. It doesn't tell you which program was doing the overwriting.)

```mermaid
flowchart LR
  P["/etc/dconf/profile/user<br/>user-db:user + system-db:local"] --> DB["/etc/dconf/db/local.d/00-keyboard<br/>sources = de"]
  DB --> L["locks/00-keyboard<br/>locks the key"]
  L --> U["sudo dconf update"]
  U --> S["Session: layout stays de,<br/>gsettings writable = false"]
```

1. Create the directories:

   ```bash
   sudo mkdir -p /etc/dconf/profile /etc/dconf/db/local.d/locks
   ```

2. Make sure `/etc/dconf/profile/user` has these two lines (leave any other lines in place):

   ```text
   user-db:user
   system-db:local
   ```

3. Set German as the default in `/etc/dconf/db/local.d/00-keyboard`:

   ```text
   [org/gnome/desktop/input-sources]
   sources=[('xkb', 'de')]
   ```

4. Lock it in `/etc/dconf/db/local.d/locks/00-keyboard`:

   ```text
   /org/gnome/desktop/input-sources/sources
   ```

5. Rebuild the database, log out, log back in and check:

   ```bash
   sudo dconf update
   # after logging in again:
   gsettings get org.gnome.desktop.input-sources sources        # expect [('xkb', 'de')]
   gsettings writable org.gnome.desktop.input-sources sources   # expect false = locked
   ```

### 2.3 Result and how to undo it

On this machine, GNOME now keeps the German QWERTZ layout after login, and Fcitx5 handles Pinyin:

```text
GNOME input source:  German (de, QWERTZ)   ← locked by dconf
Fcitx5 input methods:
├── Keyboard - German
├── Pinyin
└── others
```

**Side effect:** while the lock is on, you can't add or switch keyboard layouts in GNOME Settings.

**To undo:** delete that line from the lock file, run `sudo dconf update` and log in again. See the [GNOME dconf lockdown guide](https://help.gnome.org/system-admin-guide/dconf-lockdown.html).

## 3. Keyboard shortcuts

In this table, `C` means Ctrl, `M` means Alt (also called Meta), `S` means Shift and `SPC` means the space bar.

| Shortcut | Action | Source |
|---|---|---|
| `C-M-t` | Terminal | Ubuntu default |
| `C-M-Del` | Log out | GNOME default |
| `Alt+Tab` | Switch applications | **(personal)**: by default it switches windows; `Super+Tab` switches applications |
| `Alt+SPC` | Switch windows | **(personal)**: by default it opens the window menu |
| `C-M-p` | Thunderbird | **(personal)** |
| `C-M-e` | Emacs | **(personal)** |
| `C-M-f` | Firefox | **(personal)** |
| `C-M-j` | Emacs window | **(personal)** |
| `C-M-w` | Emacs dictionary (Wörterbuch) | **(personal)** |

To add your own, go to **Settings → Keyboard → View and Customize Shortcuts → Custom Shortcuts**.

## 4. Touchpad

These settings work on GNOME with both Wayland and X11:

```bash
# Right-click: 'areas' = press the bottom-right corner, 'fingers' = two-finger click
gsettings set org.gnome.desktop.peripherals.touchpad click-method areas

# Turn the touchpad off / on / off only while a mouse is plugged in
gsettings set org.gnome.desktop.peripherals.touchpad send-events disabled
gsettings set org.gnome.desktop.peripherals.touchpad send-events enabled
gsettings set org.gnome.desktop.peripherals.touchpad send-events disabled-on-external-mouse
```

**(personal)** Short commands (aliases) in `~/.bashrc` to switch the touchpad off and on quickly:

```bash
alias tpOff='gsettings set org.gnome.desktop.peripherals.touchpad send-events disabled'
alias tpOn='gsettings set org.gnome.desktop.peripherals.touchpad send-events enabled'
```
