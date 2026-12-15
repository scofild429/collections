---
title: "VII-G-01 Linux 上的 PDF 工具"
unlisted: true
permalink: notes/linux_handbook/linux_pdf_tools_zh
---

[[linux-pdf-tools_en|VII-G-01 English]] · [[systems/linux-applications/index|VII-G Linux 桌面应用]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

这些是我在 Ubuntu 上用来阅读 PDF、添加批注和重写 PDF 的程序：三款阅读器、我自己设的 Okular 快捷键，以及用来修复损坏的 PDF 或把大文件变小的 Ghostscript。

## 1. 阅读与批注

| 程序 | 安装 / 运行 | 适合 |
|---|---|---|
| **Okular** | `sudo apt install okular` | 功能很多的阅读器，能写批注、做高亮。默认的演示模式：`Ctrl+Shift+P`。参见 [Okular 手册](https://docs.kde.org/trunk_kf6/en/okular/okular/menuview.html)。 |
| **Evince**（GNOME 文档查看器） | `evince file.pdf` | Ubuntu 自带的简单阅读器 |
| **Xournal++** | `sudo apt install xournalpp` | 在 PDF 上手写和绘图。（旧的 `xournal` 仍然可以安装，但已经无人维护。） |

## 2. Okular 快捷键（个人）

**（个人）** 我在 Okular 里设的快捷键。`C-` 表示 Ctrl，`M-` 表示 Alt，`SPC` 表示空格键：

| 按键 | 操作 |
|---|---|
| `F2` | 配置快捷键 |
| `F7` | 演示模式 |
| `C-g g` | 跳到某一页 |
| `C-n` / `C-p` | 下一页 / 上一页 |
| `M-n` / `M-p` | 向下 / 向上滚动 |
| `C-b C-b 1` | 添加注释 |
| `SPC-b` | 添加书签 |
| `SPC-SPC` | 重命名书签 |

## 3. 用 Ghostscript 重写或压缩 PDF

**Ghostscript**（`gs`）读入一个 PDF，再重新写出一份新的。这常常能修复别的程序打不开的 PDF，还能通过降低图片质量让文件变小。`-o` 选项已经包含了 `-dBATCH -dNOPAUSE`，不用另外再加：

```bash
gs -o out.pdf -sDEVICE=pdfwrite in.pdf                                    # 重写 / 修复
gs -o small.pdf -sDEVICE=pdfwrite -dPDFSETTINGS=/ebook -dQUIET in.pdf     # 压缩
```

| `-dPDFSETTINGS` | 图像分辨率 | 用途 |
|---|---|---|
| `/screen` | 72 dpi | 文件最小，只适合在屏幕上阅读 |
| `/ebook` | 150 dpi | 分享时比较好的折中 |
| `/printer` | 300 dpi | 打印 |
| `/prepress` | 300 dpi，颜色保持准确 | 专业印刷；往往比原文件**更大** |

重写出来的文件可能会丢失表单、批注和其他可交互的部分。而且重写**不能**让一个来路不明的 PDF 变得可以放心打开。
