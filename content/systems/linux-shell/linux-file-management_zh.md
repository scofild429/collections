---
title: "VII-E-01 文件管理"
unlisted: true
permalink: notes/linux_handbook/linux_file_management_zh
---

[[linux-file-management_en|VII-E-01 English]] · [[systems/linux-shell/index|VII-E Linux 命令行]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

这一篇讲在终端里处理文件的日常工作：查找文件、查看是什么占满了硬盘、给文件创建链接（快捷方式），以及用 `tar` 把文件夹打包。要在文件*里面*搜索文字，见 [[linux-text-processing_zh|VII-E-02 文本处理]]。

## 1. 查找文件与查看磁盘用量

```bash
find ~ -name 'notes.md'                  # 按精确文件名
find . -iname '*.pdf'                    # 不区分大小写的模式
find . -type f -mtime -1                 # 最近 24 小时内修改过的文件
tree -L 2                                # 目录树，2 层
du -sh * | sort -h                       # 每一项的大小，从小到大
df -h                                    # 每个文件系统的剩余空间
whereis python3                          # 可执行文件、源码和手册页的位置
xdg-open .                               # 用默认的文件管理器 / 应用打开
```

## 2. 符号链接与硬链接

Linux 有两种链接。**符号链接**（symbolic link，简称 symlink）就像 Windows 上的快捷方式：一个很小的文件，里面记录着另一个文件的位置。**硬链接**（hard link）则是同一个文件的第二个名字。每个名字背后都有一个 **inode**，Linux 在这条记录里存着文件的数据和信息；硬链接只是给这个 inode 多起了一个名字。

| | 符号链接（`ln -s`） | 硬链接（`ln`） |
|---|---|---|
| 是什么 | 一个包含**路径**的小文件 | 同一个 inode 的第二个**名字** |
| 能指向另一块硬盘或分区 | 可以 | 不可以 |
| 能指向文件夹 | 可以 | 不可以（不允许） |
| 原文件被删除后 | 链接失效 | 数据仍然保留，直到最后一个名字也被删除 |

```bash
ln -s /absolute/path/to/target linkname  # 绝对路径符号链接
ln -sr target linkname                   # 相对路径符号链接，自动计算
ln file hardlink                         # 硬链接
ls -li                                   # inode 编号和链接计数
readlink -f linkname                     # 最终解析出的路径
```

- **绝对**符号链接记录完整路径。你移动链接本身，它仍然有效；但目标一移动，它就失效了。
- **相对**符号链接记录从链接所在文件夹出发的路径。整个文件夹树一起移走，它仍然有效。
- 文件夹的链接数通常是 2 加上它里面子文件夹的个数：一个是它在上级文件夹里的名字，一个是它自己的 `.`，再加上每个子文件夹的 `..`。Btrfs 和非常大的 ext4 文件夹显示的数字不一样。

共享库用一串符号链接来表示版本名：[[c-gcc-and-libraries_zh#3. 共享库（.so）|V-A-01 GCC 与库 §3]]。

## 3. 用 tar 归档

`tar` 把很多文件和文件夹打包成一个归档文件，还可以压缩，和 zip 文件很像。

| 选项 | 含义 |
|---|---|
| `-c` / `-x` / `-t` | 创建 / 解包 / 列出内容 |
| `-f FILE` | 归档文件名（几个选项合在一起写时放最后：`-czf`） |
| `-v` | 处理每个文件时把它显示出来 |
| `-z` / `-j` / `-J` / `--zstd` | 用 gzip / bzip2 / xz / zstd 压缩 |
| `-a` | 根据文件名结尾自动选压缩方式 |
| `-C DIR` | 先切换到 DIR |

```bash
tar -czvf archive.tar.gz dir/            # 创建 gzip 归档
tar -caf archive.tar.zst dir/            # 创建；按后缀选择压缩
tar -tvf archive.tar.gz                  # 列出内容
tar -xvf archive.tar.gz                  # 解包（自动识别压缩格式）
tar -xvf archive.tar.gz -C /target/dir   # 解包到其他目录
```
