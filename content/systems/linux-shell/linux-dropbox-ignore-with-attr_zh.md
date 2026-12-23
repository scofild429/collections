---
title: "VII-E-05 Dropbox 忽略标记"
unlisted: true
permalink: notes/linux_handbook/linux_dropbox_ignore_with_attr_zh
---

[[linux-dropbox-ignore-with-attr_en|VII-E-05 English]] · [[systems/linux-shell/index|VII-E Linux 命令行]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

有些文件夹，比如 `node_modules`，应该留在这台电脑上，但根本没必要放进 Dropbox。它们很大，而且电脑随时都能重新生成。你可以给这样的文件夹贴一个标签，让 Dropbox 忽略它：一个名为 `com.dropbox.ignored` 的 Linux **扩展属性**。

这一篇讲扩展属性是什么、用来设置它的 `attr` 工具、Dropbox 看到这个标签会做什么，以及它和选择性同步有什么不同。Dropbox 用来发现标签的功能 inotify，见 [[linux-inotify-watch-limit_zh|VII-A-04 inotify：文件监视上限]]。

![VII-E-06 Dropbox 忽略标记（英文）：① 文件携带的内容，② Dropbox 如何得知标记，③ 忽略与选择性同步的对比](dropbox_ignore_flag.svg)

## 1. 扩展属性

每个文件除了内容，还有一些标准信息，也就是它的 **元数据**（metadata）：名字、大小、所有者、权限和日期（图中面板 ①）。ext4、btrfs、xfs 这些 Linux 文件系统，还能在任何文件或文件夹上另外存一些 **名称 = 值** 形式的标签。这些标签叫扩展属性（extended attributes，简称 *xattr*）。可以把它们想成贴在文件夹外面的便利贴。

- 标签放在内容旁边，而不是内容里面。加标签前后，`cat` 显示的内容一模一样。
- Linux 本身只负责存储标签，有程序查询时原样返回。它并不知道标签是什么意思，只有读取标签的程序才知道。
- 标签的名字以一个 **命名空间**（namespace）开头，这个前缀说明标签是给谁用的：

| 命名空间 | 谁可以用 | 例子 |
|---|---|---|
| `user.` | 任何程序，可用于它有权写入的文件和文件夹 | `user.com.dropbox.ignored` |
| `security.` | 安全模块 | SELinux 标签、文件能力（capabilities） |
| `system.` | 内核 | POSIX ACL（`system.posix_acl_access`） |
| `trusted.` | 只有 root | 系统工具内部使用 |

符号链接上不能贴 `user.` 标签（会报错 `Operation not permitted`）。在 ext4 上，一个文件上的所有标签加起来不能超过一个块，大约 4 KB。

## 2. attr 软件包

```bash
sudo apt install attr
```

这个软件包提供三个命令，它们读写的都是同一批标签：

| 命令 | 用途 | 你要输入的名字 |
|---|---|---|
| `attr` | 较老的工具，Dropbox 帮助页面使用它 | `com.dropbox.ignored`（自动加上 `user.`） |
| `getfattr` | 读取标签 | `user.com.dropbox.ignored`（完整名字） |
| `setfattr` | 设置或删除标签 | `user.com.dropbox.ignored`（完整名字） |

### 2.1 拆解 Dropbox 的命令

下面把 Dropbox 帮助页面里的那条命令逐部分拆开来看：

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
| `-q` | 安静模式：只打印值，或者什么都不打印 |

`attr` 一次只处理 **一个** 文件或文件夹，`setfattr` 和 `getfattr` 可以一次处理好几个：

```bash
getfattr -d PATH                                 # 所有 user. 属性
getfattr -m - -d PATH                            # 所有命名空间的属性
getfattr -n user.com.dropbox.ignored PATH1 PATH2
setfattr -n user.com.dropbox.ignored -v 1 PATH1 PATH2
setfattr -x user.com.dropbox.ignored PATH        # 删除
```

在底层，它们都通过 `setxattr()` 和 `getxattr()` 这两个函数，请 Linux 完成同样的操作。Python 也能调用它们：`os.setxattr(PATH, "user.com.dropbox.ignored", b"1")`。

### 2.2 在临时文件上试一试

你可以在一个空的测试文件上放心地试一试：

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

值用 `1`，因为 Dropbox 的文档就是这样写的。`attr -l` 还会列出 `com.dropbox.attrs`，那是 Dropbox 记录自己同步状态的地方，不要改动它。

文件夹上的标签对它里面的所有内容都有效。要一次给 Dropbox 里所有的 `node_modules` 文件夹贴上标签（`-prune` 让 `find` 不再进入嵌套在里面的 `node_modules`）：

```bash
find ~/Dropbox -type d -name node_modules -prune -exec attr -q -s com.dropbox.ignored -V 1 {} \;
```

文件夹必须先存在，才能贴标签。新项目要先创建文件夹并贴上标签，这样在贴好标签之前，不会有任何内容被上传：

```bash
mkdir node_modules && attr -s com.dropbox.ignored -V 1 node_modules && npm install
```

**（个人）** 在 `~/Dropbox/quartz` 中，`node_modules` 和 `.quartz`（Quartz 的插件缓存）已经设为忽略。`public/` 没有设置：Quartz 每次构建都会把它删掉再重新生成，贴上的标签无法保留。

## 4. Dropbox 如何发现标记

`com.dropbox.ignored` 这个名字是 Dropbox 自己定的。它把 Dropbox 的域名倒过来写（Dropbox 拥有 dropbox.com），这样别的程序就不会碰巧使用同一个名字。图中面板 ② 展示了各个步骤：

1. `attr -s` 通过 `setxattr()` 请 Linux 贴上标签。
2. Linux 把标签和文件夹的 inode（存放文件夹信息的那条记录）存在一起。
3. Dropbox 通过 **inotify** 监视 `~/Dropbox`，一有变化，inotify 马上通知它。新贴的标签表现为一个 `IN_ATTRIB` 事件（“属性已改变”）。
4. Dropbox 用 `getxattr()` 读取文件夹上的标签，发现 `user.com.dropbox.ignored = "1"`。
5. Dropbox 停止同步这个文件夹，并删除云端的副本。文件夹很大时，`dropbox filestatus` 会先显示一两分钟 `syncing`，然后变成 `ignored`。

因为 Dropbox 依赖扩展属性，它的 Linux 应用只能用在支持扩展属性的文件系统上，比如 ext4。

监视同一批文件的其他程序，也都会收到同样的 `IN_ATTRIB` 事件。**（个人）** 2026-12-11，`npx quartz build --serve` 一遍又一遍地重新构建。在 serve 模式下，Quartz 监视大约 1,300 个文件，其中 1,169 个在 `node_modules` 里。每次 `npm install` 之后，Dropbox 都会在全部 4,744 个新文件上写它自己的 `com.dropbox.attrs` 标签，大约每秒 65 个文件。Quartz 把每个新标签都当成一次代码改动，于是重新构建。把 `node_modules` 设为忽略后，问题就消失了，因为 Dropbox 不再修改这些文件。

## 5. 忽略还是选择性同步

`dropbox` 命令还有一个 **选择性同步**（selective sync）功能。它很容易和忽略混淆，但作用正好相反（图中面板 ③）：

| | 忽略（`attr` 标记） | 选择性同步（`dropbox exclude`） |
|---|---|---|
| 本机 | **保留** 文件 | **删除** 本地副本 |
| 云端和其他电脑 | **删除** | **保留** 文件 |
| 典型用途 | 电脑能重新生成的内容，比如下载的库和构建结果：`node_modules`、`.quartz`、`.venv`、`target/` | 这台电脑用不着的大文件夹 |

```bash
dropbox exclude list
dropbox exclude add ~/Dropbox/BIG_FOLDER      # 删除本地副本
dropbox exclude remove ~/Dropbox/BIG_FOLDER   # 重新下载
```

⚠️ 不要对 `node_modules` 用 `dropbox exclude add`。它会删除这台电脑上的副本，而这份副本恰恰是你需要的。

## 6. 常见陷阱

| 情形 | 结果 | 处理办法 |
|---|---|---|
| 文件夹被删掉又重新生成（`npm ci`、`rm -rf`） | 新文件夹没有标签，又会开始同步 | 重新贴标签。普通的 `npm install` 会保留标签 |
| 用普通的 `cp` 复制 | 副本不带标签 | 用 `cp -a` 或 `cp --preserve=xattr`。在同一块盘上用 `mv` 会保留标签 |
| 移到 FAT 或 exFAT 磁盘上（U 盘常用这两种） | 这些文件系统无法存储标签 | 移回来之后重新贴 |
| 另一台电脑也同步同一个文件夹 | 标签只在这块盘上，不会同步过去 | 在每台电脑上分别贴。否则那台电脑会上传它的副本，这台电脑上就会多出一个 `(Ignored Item Conflict)` 副本 |
| 忽略一个已经同步过的文件夹 | 它的副本会从 Dropbox 和你的其他电脑上删掉 | 如果是误操作，可以从 Dropbox 的已删除文件里恢复 |

## 7. 其他系统

macOS 和 Windows 用的是同一个思路，只是各自存放标签的方式不同：

| 系统 | 命令 |
|---|---|
| macOS | `xattr -w com.dropbox.ignored 1 PATH` |
| Windows（PowerShell） | `Set-Content -Path PATH -Stream com.dropbox.ignored -Value 1`（NTFS 备用数据流） |

参见 [attr(1)](https://man7.org/linux/man-pages/man1/attr.1.html)、[xattr(7)](https://man7.org/linux/man-pages/man7/xattr.7.html)，以及 Dropbox 帮助文章 “How to set a Dropbox file or folder to be ignored”。
