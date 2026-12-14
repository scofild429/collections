---
title: "VII.E.03 Shell 重定向与终端工具"
unlisted: true
permalink: notes/linux_handbook/linux_shell_redirection_and_terminal_zh
---

[[linux-shell-redirection-and-terminal_en|VII.E.03 English]] · [[systems/linux/shell/index|VII.E.00 Linux 命令行]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

让终端用起来更顺手：重定向输出和错误、readline 快捷键、`less` 分页器、使用 Powerlevel10k 的 Zsh 提示符、用 hstr 改进历史搜索，以及几条单行命令。文本过滤工具（`grep`、`sed` 等）见 [[linux-text-processing_zh|VII.E.02 文本处理]]。

## 1. 重定向

```bash
cmd > file               # 标准输出写入文件（覆盖）
cmd >> file              # 标准输出追加到文件
cmd 2> errors.log        # 标准错误写入文件
cmd > file 2>&1          # 标准输出和标准错误都写入文件
cmd &> file              # 同上，bash 简写
cmd 2>/dev/null          # 丢弃错误输出
cmd | tee file           # 既显示在屏幕上又保存
```

顺序很重要：重定向从左到右依次生效。

| 命令 | 标准输出去向 | 标准错误去向 |
|---|---|---|
| `cmd > file 2>&1` | 文件 | 文件（在标准输出被重定向*之后*复制它） |
| `cmd 2>&1 > file` | 文件 | **终端**（在标准输出被重定向*之前*复制它） |

复制文件用 `cp a b`；`cat a > b` 也可以，但会先清空 `b`，所以绝不能两边用同一个文件。

## 2. 终端与 readline 快捷键

复制/粘贴取决于终端应用；其余是 bash/zsh（readline，Emacs 模式）的默认快捷键。

| 按键 | 动作 | 按键 | 动作 |
|---|---|---|---|
| `Ctrl+Shift+C` / `V` | 在终端中复制 / 粘贴 | `Ctrl+A` / `Ctrl+E` | 行首 / 行尾 |
| `Ctrl+R` | 搜索历史 | `Ctrl+W` | 剪切前一个单词 |
| `Ctrl+K` | 剪切到行尾 | `Ctrl+U` | 剪切到行首 |
| `Ctrl+Y` | 粘贴最近剪切的内容 | `Ctrl+L` | 清屏 |
| `Ctrl+H` | 退格 | `Ctrl+J` | 回车 |

## 3. less

| 按键 | 动作 | 按键 | 动作 |
|---|---|---|---|
| `j` / `k` | 下一行 / 上一行 | `/text` | 向前搜索 |
| `Space` / `b` | 下一页 / 上一页 | `n` / `N` | 下一个 / 上一个匹配 |
| `g` / `G` | 开头 / 末尾 | `F` | 跟踪（类似 `tail -f`）；`Ctrl-C` 停止 |
| `q` | 退出 | `-R`（选项） | 显示颜色：`less -R` |

## 4. Zsh 与 Powerlevel10k

```bash
sudo apt install zsh
git clone --depth=1 https://github.com/romkatv/powerlevel10k.git ~/powerlevel10k
echo 'source ~/powerlevel10k/powerlevel10k.zsh-theme' >> ~/.zshrc
chsh -s "$(command -v zsh)"              # 以后登录时的默认 shell
exec zsh                                 # 当前终端立即切换；配置向导会启动
```

安装 **MesloLGS NF** 字体（Powerlevel10k README 中有链接），并在终端配置文件中选用它，图标才能正常显示。用 `p10k configure` 重新运行向导。

## 5. hstr：更好的历史搜索

```bash
sudo apt install hstr
hstr --show-configuration >> ~/.bashrc   # 把 Ctrl-R 绑定到 hstr，并添加 `hh` 别名
```

先运行 `hstr --show-configuration` 看看它会添加什么。用 zsh 时改为追加到 `~/.zshrc`。

## 6. 实用单行命令

```bash
curl -4 https://ifconfig.me                                   # 公网 IPv4 地址
cd "$(dirname "$(readlink -f "$(command -v cling)")")"        # 进入程序真正的安装目录
```

`command -v` 可能返回 `/usr/bin/cling` 这样的符号链接；`readlink -f` 会跟随它找到真正的位置（[[linux-file-management_zh#2. 符号链接与硬链接|VII.E.01 符号链接]]）。
