---
title: "VII-F-03 桌面条目"
unlisted: true
permalink: notes/linux_handbook/gnome_desktop_entries_zh
---

[[gnome-desktop-entries_en|VII-F-03 English]] · [[systems/gnome/index|VII-F GNOME 桌面]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

在 Linux 上，菜单里的每个应用都来自一个以 `.desktop` 结尾的小文本文件。它告诉桌面这个应用叫什么、用什么图标、怎样启动。文件放在哪里，决定了这个应用是出现在菜单里，还是在你登录时自动启动。

这一篇讲这些文件夹、两个例子、`Exec` 行的规则，以及怎样修改软件包自带的启动器。需要这样修改的一个真实例子（加一个 Wayland 设置），见 [[gnome-wayland-app-fixes_zh#4. 让参数永久生效|VII-F-04 Wayland 应用修复 §4]]。

## 1. 桌面文件放在哪里

| 位置 | 效果 |
|---|---|
| `~/.local/share/applications/` | 出现在应用菜单里（只对你自己） |
| `~/.config/autostart/` | 你登录时自动启动（只对你自己） |
| `/usr/share/applications/` | 软件包为所有用户安装的条目。不要修改它们，而是复制一份到你自己的文件夹（第 4 节） |

## 2. 启动器与自启动条目示例

一个启动器，存为 `~/.local/share/applications/myapp.desktop`：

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

一个自启动条目，存为 `~/.config/autostart/thunderbird.desktop`：

```ini
[Desktop Entry]
Type=Application
Name=Thunderbird
Exec=/usr/bin/thunderbird
X-GNOME-Autostart-enabled=true
```

## 3. Exec 等字段的规则

- `Exec` 看起来像一条终端命令，但它**不是**。管道、`~` 和 `$VAR` 都不能用，参数只能用**双**引号括起来。如果需要终端的这些功能，就写成 `Exec=sh -c "…"`。`%U` 这样的代码代表要打开的文件或网址。参见 [Exec 规范](https://specifications.freedesktop.org/desktop-entry-spec/latest/exec-variables.html)。
- `StartupWMClass` 告诉 Dock 哪个打开的窗口属于这个启动器，让它们共用一个图标。要找出正确的值，用 Looking Glass：按 `Alt+F2`，输入 `lg`，打开 Windows 标签页。
- 菜单条目不需要标成可执行。但如果想在文件管理器里双击一个 `.desktop` 文件来启动，可能要先把它标记为*可信*。
- 检查文件并刷新菜单：`desktop-file-validate FILE` 和 `update-desktop-database ~/.local/share/applications`。

## 4. 覆盖系统自带的启动器

把系统的启动器复制到你自己的文件夹，只改这份副本。你的副本优先于 `/usr/share/applications/` 里的那份：

```bash
mkdir -p ~/.local/share/applications
cp -i /usr/share/applications/APP.desktop ~/.local/share/applications/
```

- 修改 `Exec` 时，保留原来就有的参数和代码。`[Desktop Action …]` 小节里的其他 `Exec=` 行也要一起改。
- 如果文件里写着 `DBusActivatable=true`，应用可能会用另一种方式（通过 D-Bus）启动，完全忽略 `Exec`（[D-Bus 激活](https://specifications.freedesktop.org/desktop-entry-spec/latest/dbus.html)）。
- 然后执行 `update-desktop-database ~/.local/share/applications`。
- **撤销方法：** 删掉你的副本。软件包更新不会改动你的副本，所以应用更新后，记得把它和系统那份对比一下。
