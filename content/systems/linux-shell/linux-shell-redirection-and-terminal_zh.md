---
title: "VII-E-03 Shell 与终端工具"
unlisted: true
permalink: notes/linux_handbook/linux_shell_redirection_and_terminal_zh
---

[[linux-shell-redirection-and-terminal_en|VII-E-03 English]] · [[systems/linux-shell/index|VII-E Linux 命令行]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

这一篇汇总了让终端更好用的技巧：把输出和错误信息存进文件、键盘快捷键、`less` 文件查看器、用 Powerlevel10k 美化 Zsh 提示符、用 hstr 更好地搜索历史命令，以及几个单行命令小技巧。`grep`、`sed` 这类筛选文本的工具见 [[linux-text-processing_zh|VII-E-02 文本处理]]。

## 1. 重定向

命令把正常的结果写到 **stdout**（标准输出），把错误信息写到 **stderr**（标准错误）。默认两者都显示在屏幕上。**重定向**（redirection）就是把它们发送到别的地方，比如一个文件：

```bash
cmd > file               # 标准输出写入文件（覆盖）
cmd >> file              # 标准输出追加到文件
cmd 2> errors.log        # 标准错误写入文件
cmd > file 2>&1          # 标准输出和标准错误都写入文件
cmd &> file              # 同上，bash 简写
cmd 2>/dev/null          # 丢弃错误输出
cmd | tee file           # 既显示在屏幕上又保存
```

顺序很重要，因为 shell 是从左到右处理重定向的。`2>&1` 的意思是“把错误输出发送到标准输出*此刻*指向的地方”：

| 命令 | 标准输出去向 | 标准错误去向 |
|---|---|---|
| `cmd > file 2>&1` | 文件 | 文件（标准输出已经指向文件了） |
| `cmd 2>&1 > file` | 文件 | **终端**（那时标准输出还指向终端） |

复制文件用 `cp a b`。`cat a > b` 也可以，但它一开始就会把 `b` 清空，所以千万不要在两边使用同一个文件。

## 2. 终端与 readline 快捷键

复制和粘贴取决于你用的终端应用。其他快捷键是 bash 和 zsh 的默认设置。

| 按键 | 动作 | 按键 | 动作 |
|---|---|---|---|
| `Ctrl+Shift+C` / `V` | 在终端里复制 / 粘贴 | `Ctrl+A` / `Ctrl+E` | 跳到行首 / 行尾 |
| `Ctrl+R` | 搜索以前输入过的命令 | `Ctrl+W` | 剪切前一个单词 |
| `Ctrl+K` | 剪切到行尾 | `Ctrl+U` | 剪切到行首 |
| `Ctrl+Y` | 粘贴最后剪切的内容 | `Ctrl+L` | 清屏 |
| `Ctrl+H` | 退格 | `Ctrl+J` | 回车 |

## 3. less

`less` 把很长的文件或输出一屏一屏地显示出来。

| 按键 | 动作 | 按键 | 动作 |
|---|---|---|---|
| `j` / `k` | 下一行 / 上一行 | `/text` | 向前搜索 |
| `Space` / `b` | 下一页 / 上一页 | `n` / `N` | 下一个 / 上一个匹配 |
| `g` / `G` | 开头 / 末尾 | `F` | 持续显示新增的内容（类似 `tail -f`）；按 `Ctrl-C` 停止 |
| `q` | 退出 | `-R`（选项） | 显示颜色：`less -R` |

## 4. Zsh 与 Powerlevel10k

Zsh 是默认 shell（bash）之外的另一种选择。Powerlevel10k 是一个主题，让 Zsh 的提示符显示有用的信息，比如当前的 Git 分支：

```bash
sudo apt install zsh
git clone --depth=1 https://github.com/romkatv/powerlevel10k.git ~/powerlevel10k
echo 'source ~/powerlevel10k/powerlevel10k.zsh-theme' >> ~/.zshrc
chsh -s "$(command -v zsh)"              # 以后登录时的默认 shell
exec zsh                                 # 当前终端立即切换；配置向导会启动
```

安装 **MesloLGS NF** 字体（Powerlevel10k 的 README 里有链接），并在终端设置里选用它，否则图标会显示成方块。想重新运行设置向导，输入 `p10k configure`。

## 5. hstr：更好的历史搜索

```bash
sudo apt install hstr
hstr --show-configuration >> ~/.bashrc   # 把 Ctrl-R 绑定到 hstr，并添加 `hh` 别名
```

先单独运行 `hstr --show-configuration`，看看它会添加哪些内容。如果用 zsh，就改为添加到 `~/.zshrc` 里。

## 6. 实用单行命令

```bash
curl -4 https://ifconfig.me                                   # 公网 IPv4 地址
cd "$(dirname "$(readlink -f "$(command -v cling)")")"        # 进入程序真正的安装目录
```

`command -v` 可能显示 `/usr/bin/cling` 这样的快捷方式（符号链接），`readlink -f` 会顺着它找到程序真正所在的位置（[[linux-file-management_zh#2. 符号链接与硬链接|VII-E-01 符号链接]]）。
