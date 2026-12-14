---
title: "VII.E.05 用 attr 设置 Dropbox 忽略标记"
unlisted: true
permalink: notes/linux_handbook/linux_dropbox_ignore_with_attr_zh
---

[[linux-dropbox-ignore-with-attr_en|VII.E.05 English]] · [[systems/linux/shell/index|VII.E.00 Linux 命令行]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

怎样让 `node_modules` 这类文件夹留在本机，同时让 Dropbox 不再同步它。方法是给文件夹贴一个标签：一个名为 `com.dropbox.ignored` 的 Linux **扩展属性**。本篇介绍扩展属性、`attr` 工具、Dropbox 如何处理这个标签，以及它和选择性同步的区别。Dropbox 用来发现标签的 inotify 见 [[linux-inotify-watch-limit_zh|VII.A.04 inotify：文件监视上限]]。

![VII.E.06 Dropbox 忽略标记（英文）：① 文件携带的内容，② Dropbox 如何得知标记，③ 忽略与选择性同步的对比](dropbox_ignore_flag.svg)

## 1. 扩展属性

文件除了内容，还有标准元数据：名称、大小、所有者、权限和时间戳（图中面板 ①）。ext4、btrfs、xfs 等 Linux 文件系统还能在任何文件或文件夹上存储额外的 **名称 = 值 标签**，这就是扩展属性（extended attributes，简称 *xattr*）。

- 标签存放在内容旁边，而不是内容里面。设置前后 `cat` 显示的字节完全相同。
- 内核只负责保存这些字节并原样返回，并不理解标签的含义；含义只取决于读取它的程序。
- 名称以 **命名空间** 开头：

| 命名空间 | 谁可以使用 | 例子 |
|---|---|---|
| `user.` | 任何程序，作用于它有写权限的文件和文件夹 | `user.com.dropbox.ignored` |
| `security.` | 安全模块 | SELinux 标签、文件能力（capabilities） |
| `system.` | 内核 | POSIX ACL（`system.posix_acl_access`） |
| `trusted.` | 仅 root | 系统工具内部使用 |

`user.` 属性不能设置在符号链接上（报错 `Operation not permitted`）；在 ext4 上，一个文件的全部属性加起来必须放得进一个块，约 4 KB。

## 2. attr 软件包

```bash
sudo apt install attr
```

这个软件包安装三个命令，它们读写的是同一批属性：

| 命令 | 用途 | 输入的名称 |
|---|---|---|
| `attr` | 较老的工具，Dropbox 帮助页面使用它 | `com.dropbox.ignored`（自动加上 `user.`） |
| `getfattr` | 读取属性 | `user.com.dropbox.ignored`（完整名称） |
| `setfattr` | 设置或删除属性 | `user.com.dropbox.ignored`（完整名称） |

### 2.1 拆解 Dropbox 的命令

```text
attr  -s com.dropbox.ignored  -V 1  ~/Dropbox/quartz/node_modules
│     │  │                    │  │  └─ 目标文件或文件夹（唯一需要改动的部分）
│     │  │                    │  └──── 要保存的值：文本 "1"
│     │  │                    └─────── -V：“值是……”
│     │  └──────────────────────────── 属性名称
│     └─────────────────────────────── -s：设置
└───────────────────────────────────── 工具
```

| `attr` 选项 | 含义 |
|---|---|
| `-s NAME -V VALUE` | 把 `NAME` 设为 `VALUE`（不带 `-V` 时从标准输入读取值） |
| `-g NAME` | 读取（打印）值 |
| `-r NAME` | 删除该属性 |
| `-l` | 列出属性名称 |
| `-q` | 安静模式：只打印值，或什么都不打印 |

`attr` 每次只处理 **一个** 路径；`setfattr` 和 `getfattr` 可以一次处理多个：

```bash
getfattr -d PATH                                 # 所有 user. 属性
getfattr -m - -d PATH                            # 所有命名空间的属性
getfattr -n user.com.dropbox.ignored PATH1 PATH2
setfattr -n user.com.dropbox.ignored -v 1 PATH1 PATH2
setfattr -x user.com.dropbox.ignored PATH        # 删除
```

它们最终都调用同样的系统调用 `setxattr()` 和 `getxattr()`。Python 也可以：`os.setxattr(PATH, "user.com.dropbox.ignored", b"1")`。

### 2.2 在临时文件上试一试

```bash
touch /tmp/demo.txt && attr -s mynote -V hello /tmp/demo.txt
attr -g mynote /tmp/demo.txt          # 输出：hello
getfattr -d /tmp/demo.txt             # user.mynote="hello"
cat /tmp/demo.txt                     # 仍然为空：标签不是内容
```

## 3. 让 Dropbox 忽略文件或文件夹

```bash
attr -s com.dropbox.ignored -V 1 ~/Dropbox/PROJECT/node_modules   # 忽略
attr -g com.dropbox.ignored ~/Dropbox/PROJECT/node_modules        # 检查：输出 1
attr -l ~/Dropbox/PROJECT/node_modules                            # 列出所有名称
attr -r com.dropbox.ignored ~/Dropbox/PROJECT/node_modules        # 恢复同步
dropbox filestatus ~/Dropbox/PROJECT/node_modules                 # 显示：ignored
```

值请用 `1`，这是 Dropbox 文档规定的。`attr -l` 还会列出 `com.dropbox.attrs`，那是 Dropbox 记录自身同步状态的地方，不要改动它。

给文件夹加标记后，里面的所有内容都会一起被忽略。一次性标记 Dropbox 中所有的 `node_modules` 文件夹（`-prune` 让 `find` 不再进入嵌套的那些）：

```bash
find ~/Dropbox -type d -name node_modules -prune -exec attr -q -s com.dropbox.ignored -V 1 {} \;
```

对象必须先存在才能贴标签。新项目要先建好文件夹，这样在此期间不会有任何内容被上传：

```bash
mkdir node_modules && attr -s com.dropbox.ignored -V 1 node_modules && npm install
```

**（个人）** 在 `~/Dropbox/quartz` 中，`node_modules` 和 `.quartz`（Quartz 的插件缓存）已设为忽略。`public/` 没有：Quartz 每次构建都会删除并重建它，标记无法保留。

## 4. Dropbox 如何发现标记

`com.dropbox.ignored` 这个名称是 Dropbox 自己约定的，采用反向域名写法（Dropbox 拥有 dropbox.com），以免和其他程序撞名。图中面板 ② 展示了各个步骤：

1. `attr -s` 调用 `setxattr()`。
2. 内核把标签保存在文件夹的 inode 上。
3. Dropbox 用 **inotify** 监视 `~/Dropbox`。修改属性会产生一个 `IN_ATTRIB` 事件（“属性已改变”）。
4. Dropbox 用 `getxattr()` 读取文件夹的属性，发现 `user.com.dropbox.ignored = "1"`。
5. Dropbox 停止同步该文件夹，并删除云端副本。文件夹较大时，`dropbox filestatus` 会先显示一两分钟 `syncing`，然后显示 `ignored`。

由于 Dropbox 依赖扩展属性，它的 Linux 客户端只支持具备扩展属性的文件系统，例如 ext4。

监视同一批文件的其他程序也会收到同样的 `IN_ATTRIB` 事件。**（个人）** 2026-12-11，`npx quartz build --serve` 一遍又一遍地重新构建。Quartz 的 serve 模式监视约 1,300 个文件，其中 1,169 个位于 `node_modules` 内。每次 `npm install` 之后，Dropbox 会以每秒约 65 个文件的速度，在全部 4,744 个新文件上写入它的 `com.dropbox.attrs` 标签，而监视器把每次写入都当成一次代码改动。把 `node_modules` 设为忽略后问题消失，因为 Dropbox 不再触碰这些文件。

## 5. 忽略还是选择性同步

`dropbox` 命令还有 **选择性同步**，作用正好和忽略相反（图中面板 ③）：

| | 忽略（`attr` 标记） | 选择性同步（`dropbox exclude`） |
|---|---|---|
| 本机 | **保留** 文件 | **删除** 本地副本 |
| 云端和其他电脑 | **删除** | **保留** 文件 |
| 典型用途 | 依赖和构建产物：`node_modules`、`.quartz`、`.venv`、`target/` | 本机不需要的大文件夹 |

```bash
dropbox exclude list
dropbox exclude add ~/Dropbox/BIG_FOLDER      # 删除本地副本
dropbox exclude remove ~/Dropbox/BIG_FOLDER   # 重新下载
```

⚠️ 不要对 `node_modules` 使用 `dropbox exclude add`：它会删除本地副本，而本地副本正是你需要的那一份。

## 6. 常见陷阱

| 情形 | 结果 | 处理办法 |
|---|---|---|
| 文件夹被删除后重建（`npm ci`、`rm -rf`） | 新文件夹没有标记，会重新同步 | 重新设置标记；普通的 `npm install` 会保留标记 |
| 用普通 `cp` 复制 | 副本不带属性 | 使用 `cp -a` 或 `cp --preserve=xattr`；同一磁盘内 `mv` 会保留属性 |
| 移到 FAT 或 exFAT 磁盘 | 这些文件系统没有扩展属性 | 移回后重新设置 |
| 另一台电脑也同步同一个文件夹 | 标记只存在于本机磁盘，不会同步 | 在每台电脑上分别设置。否则那台电脑会上传它的副本，本机会出现 `(Ignored Item Conflict)` 副本 |
| 忽略一个已经同步的文件夹 | 云端副本会从 Dropbox 和其他电脑上删除 | 如果是误操作，可以从 Dropbox 的已删除文件中恢复 |

## 7. 其他系统

思路相同，只是各系统存放标签的方式不同：

| 系统 | 命令 |
|---|---|
| macOS | `xattr -w com.dropbox.ignored 1 PATH` |
| Windows（PowerShell） | `Set-Content -Path PATH -Stream com.dropbox.ignored -Value 1`（NTFS 备用数据流） |

参见 [attr(1)](https://man7.org/linux/man-pages/man1/attr.1.html)、[xattr(7)](https://man7.org/linux/man-pages/man7/xattr.7.html)，以及 Dropbox 帮助文章 “How to set a Dropbox file or folder to be ignored”。
