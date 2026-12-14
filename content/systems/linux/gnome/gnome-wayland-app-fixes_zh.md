---
title: "VII.F.04 Wayland 应用中的模糊文字与错键"
unlisted: true
permalink: notes/linux_handbook/gnome_wayland_app_fixes_zh
---

[[gnome-wayland-app-fixes_en|VII.F.04 English]] · [[systems/linux/gnome/index|VII.F.00 GNOME 桌面]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

为什么在 GNOME Wayland 上，原生 GNOME 应用一切正常，有些应用却显示模糊、德语按键错位；以及如何让它们原生运行在 Wayland 上来解决：Emacs 改用 PGTK 版本，Electron/Chromium 应用加一个命令行参数，并写进启动器使其永久生效。Fcitx5 本身的设置见 [[ubuntu-chinese-language-support_zh#2. 用 Fcitx5 输入中文|VII.F.02 中文支持 §2]]。

## 1. 现象与原因

用 `echo $XDG_SESSION_TYPE` 查看会话类型（`wayland` 或 `x11`）。

**现象（ThinkPad，Ubuntu GNOME Wayland）：** Emacs 和以 `chatgpt` 启动的一个 Electron 应用中文字模糊、德语按键映射错误，而原生 GNOME 应用正常。让这些应用**原生运行在 Wayland 上**、不经过 XWayland 之后，两个问题都解决了。

```mermaid
flowchart LR
  subgraph X["只支持 X11 的应用"]
    A1["应用"] --> XW["XWayland<br/>先小尺寸渲染再拉伸；<br/>键盘多一层转换"]
  end
  subgraph W["原生 Wayland 应用"]
    A2["应用"]
  end
  XW --> GS["GNOME Shell（Wayland 合成器）"]
  A2 --> GS
  GS --> SCR["屏幕：分数缩放时 X11 路径模糊，<br/>原生路径清晰"]
```

原因：只会使用 X11 的应用要经过 **XWayland** 兼容层运行。启用分数缩放时，XWayland 窗口先以较小尺寸渲染，再被拉伸（→ 模糊），键盘布局处理也要多经过一层转换。原生 Wayland 应用没有这两个问题。

## 2. Emacs：使用 PGTK 版本

```bash
sudo apt install emacs-pgtk
```

完全退出旧的 Emacs（包括正在运行的 `emacs --daemon`），启动新版本，在图形窗口中对 `window-system` 求值：结果为 `pgtk` 表示原生 Wayland。参见 [Emacs PGTK](https://www.gnu.org/software/emacs/manual/html_node/efaq/New-in-Emacs-29.html)。

## 3. Electron 与 Chromium 应用

基于 Chromium 的应用用 `--ozone-platform=wayland`（或 `--ozone-platform-hint=auto`，在 Wayland 会话中会选择 Wayland）来选择 X11 或 Wayland。参见 [Chromium Ozone](https://chromium.googlesource.com/chromium/src.git/+/HEAD/docs/ozone_overview.md)。

许多 Electron 应用是**单实例**的：第二次启动只会把请求交给正在运行的进程，新参数会被忽略（[Electron 单实例 API](https://www.electronjs.org/docs/latest/api/app#apprequestsingleinstancelockadditionaldata)）。所以要先完全退出应用：

```bash
command -v chatgpt                          # 使用的是哪个启动程序
pgrep -af '^/usr/lib/chatgpt/ChatGPT'       # 是否还有实例在运行？
# 优先使用应用自己的“退出”。如果它仍在运行，就终止它：
pkill -x ChatGPT

chatgpt --ozone-platform=wayland            # 测试：文字清晰吗？Y/Z、@、€、ä ö ü ß 正确吗？
```

如果切换后应用中 **Fcitx5 输入**（拼音）失效，就加上 Wayland 输入法支持。GNOME 的合成器使用 *text-input-v3*，这需要较新的 Chromium/Electron（据 [Fcitx5 Wayland 指南](https://fcitx-im.org/wiki/Using_Fcitx_5_on_Wayland)）：

```bash
chatgpt --ozone-platform=wayland --enable-wayland-ime --wayland-text-input-version=3
```

（位于 `/usr/lib/chatgpt/ChatGPT` 的软件包来源未查明：它可能是第三方封装，而不是 OpenAI 官方应用。）

## 4. 让参数永久生效

按 [[gnome-desktop-entries_zh#4. 覆盖系统自带的启动器|VII.F.03 桌面条目 §4]] 的方法覆盖系统启动器：

```bash
mkdir -p ~/.local/share/applications
cp -i /usr/share/applications/chatgpt.desktop ~/.local/share/applications/
```

然后修改副本中的 `Exec` 行，保留原有的参数和字段代码。例如 `Exec=chatgpt %U` 改为：

```ini
Exec=chatgpt --ozone-platform=wayland %U
```

同时更新 `[Desktop Action …]` 中的行，执行 `update-desktop-database ~/.local/share/applications`；要撤销，删除副本即可。
