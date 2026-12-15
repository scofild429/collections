---
title: "VII-G-01 PDF Tools on Linux"
permalink: notes/linux_handbook/linux_pdf_tools_en
---

[[linux-pdf-tools_zh|VII-G-01 中文版]] · [[systems/linux-applications/index|VII-G Linux applications]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

These are the programs I use on Ubuntu to read PDFs, write notes on them and rewrite them. There are three viewers, my own keyboard shortcuts for Okular, and Ghostscript for repairing a broken PDF or making a big one smaller.

## 1. Viewers and annotation

| Program | Install / run | Good for |
|---|---|---|
| **Okular** | `sudo apt install okular` | A viewer with lots of features, including notes and highlights. Default presentation mode: `Ctrl+Shift+P`. See the [Okular handbook](https://docs.kde.org/trunk_kf6/en/okular/okular/menuview.html). |
| **Evince** (GNOME Document Viewer) | `evince file.pdf` | A simple viewer that comes with Ubuntu |
| **Xournal++** | `sudo apt install xournalpp` | Handwriting and drawing on PDFs. (The old `xournal` is still available but no one maintains it.) |

## 2. Okular key bindings (personal)

**(personal)** The shortcuts I set up in Okular. `C-` means Ctrl, `M-` means Alt and `SPC` means the space bar:

| Key | Action |
|---|---|
| `F2` | Configure shortcuts |
| `F7` | Presentation mode |
| `C-g g` | Go to page |
| `C-n` / `C-p` | Next / previous page |
| `M-n` / `M-p` | Scroll down / up |
| `C-b C-b 1` | Add note |
| `SPC-b` | Add bookmark |
| `SPC-SPC` | Rename bookmark |

## 3. Rewrite or shrink PDFs with Ghostscript

**Ghostscript** (`gs`) reads a PDF and writes a fresh copy. That often fixes a PDF that other programs won't open, and it can make the file smaller by lowering the image quality. The `-o` option already includes `-dBATCH -dNOPAUSE`, so you don't need to add them:

```bash
gs -o out.pdf -sDEVICE=pdfwrite in.pdf                                    # rewrite / repair
gs -o small.pdf -sDEVICE=pdfwrite -dPDFSETTINGS=/ebook -dQUIET in.pdf     # shrink
```

| `-dPDFSETTINGS` | Image resolution | Use |
|---|---|---|
| `/screen` | 72 dpi | Smallest file, for reading on screen only |
| `/ebook` | 150 dpi | A good balance for sharing |
| `/printer` | 300 dpi | Printing |
| `/prepress` | 300 dpi, keeps colors exact | Professional printing; often **larger** than the original |

A rewritten copy can lose forms, notes and other interactive parts. It also does **not** make an untrusted PDF safe to open.
