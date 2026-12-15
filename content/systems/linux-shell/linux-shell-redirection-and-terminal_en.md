---
title: "VII-E-03 Shell and Terminal"
permalink: notes/linux_handbook/linux_shell_redirection_and_terminal_en
---

[[linux-shell-redirection-and-terminal_zh|VII-E-03 中文版]] · [[systems/linux-shell/index|VII-E Linux shell]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

This page collects what makes the terminal comfortable to work in: sending output and errors to files, keyboard shortcuts, the `less` file viewer, a nicer Zsh prompt with Powerlevel10k, better history search with hstr, and a few one-line tricks. Tools for filtering text, such as `grep` and `sed`, are in [[linux-text-processing_en|VII-E-02 Text Processing]].

## 1. Redirection

A command writes its normal results to **stdout** (standard output) and its error messages to **stderr** (standard error). Both go to the screen by default. **Redirection** sends them somewhere else, such as a file:

```bash
cmd > file               # stdout to file (overwrite)
cmd >> file              # stdout appended
cmd 2> errors.log        # stderr to file
cmd > file 2>&1          # stdout AND stderr to file
cmd &> file              # same, bash shorthand
cmd 2>/dev/null          # discard errors
cmd | tee file           # show on screen and save
```

The order matters, because the shell handles redirections from left to right. `2>&1` means "send errors to wherever normal output goes *right now*":

| Command | stdout goes to | stderr goes to |
|---|---|---|
| `cmd > file 2>&1` | file | file (stdout already points at the file) |
| `cmd 2>&1 > file` | file | **terminal** (stdout still pointed at the terminal) |

To copy a file, use `cp a b`. `cat a > b` works too, but it empties `b` before it starts, so never use the same file on both sides.

## 2. Terminal and readline shortcuts

Copy and paste depend on your terminal app. The other shortcuts are the defaults in bash and zsh.

| Keys | Action | Keys | Action |
|---|---|---|---|
| `Ctrl+Shift+C` / `V` | Copy / paste in terminal | `Ctrl+A` / `Ctrl+E` | Jump to start / end of line |
| `Ctrl+R` | Search earlier commands | `Ctrl+W` | Cut the previous word |
| `Ctrl+K` | Cut to end of line | `Ctrl+U` | Cut to start of line |
| `Ctrl+Y` | Paste what you last cut | `Ctrl+L` | Clear the screen |
| `Ctrl+H` | Backspace | `Ctrl+J` | Enter |

## 3. less

`less` shows a long file or output one screen at a time.

| Key | Action | Key | Action |
|---|---|---|---|
| `j` / `k` | Line down / up | `/text` | Search forward |
| `Space` / `b` | Page down / up | `n` / `N` | Next / previous match |
| `g` / `G` | Top / bottom | `F` | Keep showing new lines as they arrive (like `tail -f`); `Ctrl-C` to stop |
| `q` | Quit | `-R` (option) | Show colors: `less -R` |

## 4. Zsh with Powerlevel10k

Zsh is an alternative to bash, the default shell. Powerlevel10k is a theme that makes its prompt show useful information, such as the current Git branch:

```bash
sudo apt install zsh
git clone --depth=1 https://github.com/romkatv/powerlevel10k.git ~/powerlevel10k
echo 'source ~/powerlevel10k/powerlevel10k.zsh-theme' >> ~/.zshrc
chsh -s "$(command -v zsh)"              # default shell for future logins
exec zsh                                 # switch this terminal now; the wizard starts
```

Install the **MesloLGS NF** font (the Powerlevel10k README links to it) and choose it in your terminal's settings, or the icons show up as boxes. To run the setup wizard again, type `p10k configure`.

## 5. hstr: better history search

```bash
sudo apt install hstr
hstr --show-configuration >> ~/.bashrc   # binds Ctrl-R to hstr and adds the `hh` alias
```

Run `hstr --show-configuration` on its own first to see what it will add. For zsh, add it to `~/.zshrc` instead.

## 6. Handy one-liners

```bash
curl -4 https://ifconfig.me                                   # public IPv4 address
cd "$(dirname "$(readlink -f "$(command -v cling)")")"        # go to a program's real install dir
```

`command -v` may print a shortcut such as `/usr/bin/cling`. `readlink -f` follows it to where the program really is ([[linux-file-management_en#2. Symbolic and hard links|VII-E-01 symlinks]]).
