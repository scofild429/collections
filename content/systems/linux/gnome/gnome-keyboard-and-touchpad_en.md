---
title: "VII.F.01 GNOME Keyboard and Touchpad"
permalink: notes/linux_handbook/gnome_keyboard_and_touchpad_en
---

[[gnome-keyboard-and-touchpad_zh|VII.F.01 中文版]] · [[systems/linux/gnome/index|VII.F.00 GNOME desktop]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

Input-device settings on GNOME (Wayland): remapping Caps Lock, Ctrl, Alt and Super; locking the keyboard layout so it survives login; my shortcuts; and the touchpad. Chinese input (Fcitx5) is in [[ubuntu-chinese-language-support_en#2. Chinese input with Fcitx5|VII.F.02 Chinese Language Support §2]]; the X11-only equivalents (`setxkbmap`, `xinput`) are in [[linux-legacy-x11-tips_en|VII.F.05 Legacy X11 Tips]].

## 1. Remap modifier keys

GNOME manages keyboard options itself; set them with `gsettings`. Each `set` **replaces the whole list**, so pick one line:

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
| `ctrl:nocaps` | Caps Lock becomes another Ctrl (no swap; Caps Lock is gone) |

- On an Apple keyboard, Option = Alt and Command = Super.
- List all options: `grep -E '^ +(ctrl|altwin|caps):' /usr/share/X11/xkb/rules/evdev.lst`. GNOME Tweaks offers the same under **Keyboard → Additional Layout Options**.
- The console and login screen use `XKBOPTIONS="ctrl:nocaps"` in `/etc/default/keyboard` instead.

## 2. Lock the keyboard layout to German

<!-- Imported from Craft on 2026-09-27: craftdocs://open?spaceId=f0e27734-d8b8-47ce-be9d-9b35def0cb70&blockId=795D0A6D-0158-46B8-ABC0-FF714C0CC66D -->

**Environment:** Ubuntu · GNOME · Wayland · Fcitx5

**Problem.** The keyboard was set to German (`de`), but after every logout and login GNOME's input source was reset to English (`us`). Changing AccountsService didn't help; something overwrote the setting during login.

Check the current values first:

```bash
gsettings get org.gnome.desktop.input-sources sources     # GNOME session layout
localectl status                                          # system / login-screen layout
```

**Solution: a system-wide dconf default plus a lock.** A locked key cannot be changed by the user session, so whatever was overwriting it can't anymore. (The lock fixes the symptom; it doesn't reveal which component was doing the overwriting.)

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

2. Make sure `/etc/dconf/profile/user` contains these two lines (keep any other lines):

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

5. Compile the database, log out, log in, and verify:

   ```bash
   sudo dconf update
   # after logging in again:
   gsettings get org.gnome.desktop.input-sources sources        # expect [('xkb', 'de')]
   gsettings writable org.gnome.desktop.input-sources sources   # expect false = locked
   ```

**Result on this machine:** GNOME keeps the German QWERTZ layout after login; Pinyin is handled by Fcitx5:

```text
GNOME input source:  German (de, QWERTZ)   ← locked by dconf
Fcitx5 input methods:
├── Keyboard - German
├── Pinyin
└── others
```

**Side effect:** while locked, you can't add or switch input sources in GNOME Settings. **To undo:** delete that line from the lock file, run `sudo dconf update`, and log in again. See the [GNOME dconf lockdown guide](https://help.gnome.org/system-admin-guide/dconf-lockdown.html).

## 3. Keyboard shortcuts

`C` = Ctrl, `M` = Alt (Meta), `S` = Shift, `SPC` = Space.

| Shortcut | Action | Source |
|---|---|---|
| `C-M-t` | Terminal | Ubuntu default |
| `C-M-Del` | Log out | GNOME default |
| `Alt+Tab` | Switch applications | **(personal)**: default is "switch windows"; `Super+Tab` switches applications |
| `Alt+SPC` | Switch windows | **(personal)**: default opens the window menu |
| `C-M-p` | Thunderbird | **(personal)** |
| `C-M-e` | Emacs | **(personal)** |
| `C-M-f` | Firefox | **(personal)** |
| `C-M-j` | Emacs window | **(personal)** |
| `C-M-w` | Emacs dictionary (Wörterbuch) | **(personal)** |

Add custom ones in **Settings → Keyboard → View and Customize Shortcuts → Custom Shortcuts**.

## 4. Touchpad

These work on GNOME under both Wayland and X11:

```bash
# Right-click: 'areas' = press the bottom-right corner, 'fingers' = two-finger click
gsettings set org.gnome.desktop.peripherals.touchpad click-method areas

# Turn the touchpad off / on / off only while a mouse is plugged in
gsettings set org.gnome.desktop.peripherals.touchpad send-events disabled
gsettings set org.gnome.desktop.peripherals.touchpad send-events enabled
gsettings set org.gnome.desktop.peripherals.touchpad send-events disabled-on-external-mouse
```

**(personal)** Shell aliases for quick toggling, in `~/.bashrc`:

```bash
alias tpOff='gsettings set org.gnome.desktop.peripherals.touchpad send-events disabled'
alias tpOn='gsettings set org.gnome.desktop.peripherals.touchpad send-events enabled'
```
