---
title: "VII-F-02 中文支持"
unlisted: true
permalink: notes/linux_handbook/ubuntu_chinese_language_support_zh
---

[[ubuntu-chinese-language-support_en|VII-F-02 English]] · [[systems/gnome/index|VII-F GNOME 桌面]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

在 Ubuntu 上用中文工作，需要设置三个彼此独立的部分；设置好其中一个，并不会顺带设置好另外两个。**区域设置**（locale）决定系统怎样处理字符和格式，**输入法**让你能输入中文，**字体**让文档能显示中文。最后一部分用 pandoc 来演示，它是一个把文本文件转成 PDF 的工具。和输入法一起用的德语键盘布局见 [[gnome-keyboard-and-touchpad_zh#2. 把键盘布局锁定为德语|VII-F-01 键盘 §2]]。

| 部分 | 负责什么 | 章节 |
|---|---|---|
| 区域设置（`LANG`、`LC_CTYPE`） | 怎样处理字符，用什么语言，日期和数字的格式 | 第 1 节 |
| 输入法（Fcitx5） | 输入中文 | 第 2 节 |
| 字体 + XeLaTeX | 在 PDF 里显示中文 | 第 3 节 |

## 1. 区域设置（locale）

**区域设置**是一组与语言相关的设置：字符集、提示信息用什么语言，以及日期和数字的格式。

```bash
sudo apt install language-pack-zh-hans
locale -a | grep zh                      # 已安装的 locale（显示为 zh_CN.utf8）
sudo locale-gen zh_CN.UTF-8              # 缺少时生成

export LC_CTYPE=zh_CN.UTF-8              # 只对当前 shell 及其子进程有效
```

- 桌面的语言和格式，在 **设置 → 系统 → 区域与语言** 里选。
- 整个系统的默认值存在 `/etc/default/locale` 里（`sudo update-locale LANG=en_US.UTF-8`）。
- `LC_CTYPE=zh_CN.UTF-8` 只改变字符的处理方式，**不能**让你输入中文。输入中文要靠输入法。

## 2. 用 Fcitx5 输入中文

**输入法**把你在普通键盘上输入的字母转换成汉字。用拼音时，你输入读音，再从一个小列表（候选窗口）里选字。这里用的输入法框架是 Fcitx5。

```bash
sudo apt install fcitx5 fcitx5-chinese-addons fcitx5-config-qt im-config
im-config -n fcitx5
# 注销后重新登录，然后打开“Fcitx 5 配置”（fcitx5-configtool），
# 添加“拼音”和“键盘 - 德语”。
```

- 在 GNOME + Wayland 上，候选窗口无法显示在 GNOME 自己的面板和菜单上方。要让它出现在正确的位置，从 extensions.gnome.org 安装 **Input Method Panel**（kimpanel）扩展，比如用 *Extension Manager* 应用来安装。
- **Emacs**：图形界面的 Emacs 在 X11 版本里通过 XIM 连接 Fcitx5，在 PGTK 版本里通过 GTK 连接（见 [[gnome-wayland-app-fixes_zh#2. Emacs：使用 PGTK 版本|VII-F-04 Wayland 应用修复 §2]]）。你也可以改用 Emacs 自带的输入法（`M-x set-input-method` → `chinese-py`）。
- 直接运行在 Wayland 上的 **Electron 应用**需要额外的选项：[[gnome-wayland-app-fixes_zh#3. Electron 与 Chromium 应用|VII-F-04 Wayland 应用修复 §3]]。
- **旧的方案：** 搜狗拼音是一个为 **Fcitx 4** 打包的 `.deb`，不能当作 Fcitx5 的插件用。

参见 [Fcitx5 安装指南](https://fcitx-im.org/wiki/Setup_Fcitx_5) 和 [Wayland 下的 Fcitx5](https://fcitx-im.org/wiki/Using_Fcitx_5_on_Wayland)。

## 3. 用 pandoc 生成中文 PDF

pandoc 通过排版系统 LaTeX 来生成 PDF。要处理中文，它需要 XeLaTeX 引擎、`xeCJK` 宏包，以及电脑上已安装的一种中文字体：

```bash
sudo apt install texlive-xetex texlive-lang-chinese   # 同时会装上 xeCJK 和 AR PL 字体
fc-list -f "%{family}\n" :lang=zh                     # 已安装的中文字体
pandoc test.org -o test.pdf --pdf-engine=xelatex -V CJKmainfont="AR PL KaitiM GB"
```

`CJKmainfont` 通过 `xeCJK` 选择中文字体。只设置 `mainfont` 对中文不起作用。`Noto Serif CJK SC`（软件包 `fonts-noto-cjk`）也是一个不错的字体。参见 [pandoc 的 LaTeX 变量](https://pandoc.org/MANUAL.html#variables-for-latex)。
