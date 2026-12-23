---
title: "VII-F-03 Desktop Entries"
permalink: notes/linux_handbook/gnome_desktop_entries_en
---

[[gnome-desktop-entries_zh|VII-F-03 中文版]] · [[systems/gnome/index|VII-F GNOME desktop]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

On Linux, each app in the menu comes from a small text file ending in `.desktop`. It tells the desktop the app's name, its icon and how to start it. Where you put the file decides whether the app shows up in the menu or starts by itself when you log in.

This page covers those folders, two examples, the rules for the `Exec` line, and how to change a launcher that came with a package. For a real case where that's needed (adding a Wayland setting), see [[gnome-wayland-app-fixes_en#4. Make the flag permanent|VII-F-04 Wayland App Fixes §4]].

## 1. Where a desktop file goes

| Location | Effect |
|---|---|
| `~/.local/share/applications/` | Shows up in the app menu (for you only) |
| `~/.config/autostart/` | Starts by itself when you log in (for you only) |
| `/usr/share/applications/` | Entries that packages install for everyone. Don't edit them; copy one to your own folder instead (§4) |

## 2. Example launcher and autostart entry

A launcher, saved as `~/.local/share/applications/myapp.desktop`:

```ini
[Desktop Entry]
Type=Application
Name=MyApp
Exec=/path/to/myapp %U
Icon=/path/to/myapp.png
Terminal=false
Categories=Utility;
StartupWMClass=myapp
```

An autostart entry, saved as `~/.config/autostart/thunderbird.desktop`:

```ini
[Desktop Entry]
Type=Application
Name=Thunderbird
Exec=/usr/bin/thunderbird
X-GNOME-Autostart-enabled=true
```

## 3. Rules for Exec and other keys

- `Exec` looks like a terminal command, but it **isn't** one. Pipes, `~` and `$VAR` don't work, and arguments can only be quoted with **double** quotes. If you need terminal features, wrap them as `Exec=sh -c "…"`. Codes such as `%U` stand for the files or web addresses being opened. See the [Exec specification](https://specifications.freedesktop.org/desktop-entry-spec/latest/exec-variables.html).
- `StartupWMClass` tells the dock which open window belongs to this launcher, so they share one icon. To find the right value, use Looking Glass: press `Alt+F2`, type `lg` and open the Windows tab.
- Menu entries don't need to be marked as executable. But to start a `.desktop` file by double-clicking it in the file manager, you may first have to mark it as *trusted*.
- To check a file and refresh the menu: `desktop-file-validate FILE` and `update-desktop-database ~/.local/share/applications`.

## 4. Override a system launcher

Copy the system launcher into your own folder and edit only the copy. Your copy takes priority over the one in `/usr/share/applications/`:

```bash
mkdir -p ~/.local/share/applications
cp -i /usr/share/applications/APP.desktop ~/.local/share/applications/
```

- When you change `Exec`, keep the arguments and codes that are already there. Also change any other `Exec=` lines under `[Desktop Action …]` sections.
- If the file says `DBusActivatable=true`, the app may be started another way (over D-Bus) that ignores `Exec` completely ([D-Bus activation](https://specifications.freedesktop.org/desktop-entry-spec/latest/dbus.html)).
- Then run `update-desktop-database ~/.local/share/applications`.
- **To undo:** delete your copy. Package updates don't change your copy, so compare it with the system one when the app gets an update.
