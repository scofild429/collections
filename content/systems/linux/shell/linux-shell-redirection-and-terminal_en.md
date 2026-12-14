---
title: "VII.E.03 Shell Redirection and Terminal Tools"
permalink: notes/linux_handbook/linux_shell_redirection_and_terminal_en
---

[[linux-shell-redirection-and-terminal_zh|VII.E.03 中文版]] · [[systems/linux/shell/index|VII.E.00 Linux shell]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

Working comfortably in the terminal: redirecting output and errors, the readline shortcuts, the `less` pager, a Zsh prompt with Powerlevel10k, better history search with hstr, and a few one-liners. Text filters (`grep`, `sed`, …) are in [[linux-text-processing_en|VII.E.02 Text Processing]].

## 1. Redirection

```bash
cmd > file               # stdout to file (overwrite)
cmd >> file              # stdout appended
cmd 2> errors.log        # stderr to file
cmd > file 2>&1          # stdout AND stderr to file
cmd &> file              # same, bash shorthand
cmd 2>/dev/null          # discard errors
cmd | tee file           # show on screen and save
```

Order matters: redirections are applied left to right.

| Command | stdout goes to | stderr goes to |
|---|---|---|
| `cmd > file 2>&1` | file | file (copied from stdout *after* it was redirected) |
| `cmd 2>&1 > file` | file | **terminal** (copied from stdout *before* it was redirected) |

To copy a file use `cp a b`; `cat a > b` works too but truncates `b` first, so never use the same file on both sides.

## 2. Terminal and readline shortcuts

Copy/paste depend on the terminal app; the rest are bash/zsh (readline, Emacs mode) defaults.

| Keys | Action | Keys | Action |
|---|---|---|---|
| `Ctrl+Shift+C` / `V` | Copy / paste in terminal | `Ctrl+A` / `Ctrl+E` | Start / end of line |
| `Ctrl+R` | Search history | `Ctrl+W` | Cut previous word |
| `Ctrl+K` | Cut to end of line | `Ctrl+U` | Cut to start of line |
| `Ctrl+Y` | Paste last cut | `Ctrl+L` | Clear screen |
| `Ctrl+H` | Backspace | `Ctrl+J` | Enter |

## 3. less

| Key | Action | Key | Action |
|---|---|---|---|
| `j` / `k` | Line down / up | `/text` | Search forward |
| `Space` / `b` | Page down / up | `n` / `N` | Next / previous match |
| `g` / `G` | Top / bottom | `F` | Follow (like `tail -f`); `Ctrl-C` to stop |
| `q` | Quit | `-R` (option) | Show colors: `less -R` |

## 4. Zsh with Powerlevel10k

```bash
sudo apt install zsh
git clone --depth=1 https://github.com/romkatv/powerlevel10k.git ~/powerlevel10k
echo 'source ~/powerlevel10k/powerlevel10k.zsh-theme' >> ~/.zshrc
chsh -s "$(command -v zsh)"              # default shell for future logins
exec zsh                                 # switch this terminal now; the wizard starts
```

Install the **MesloLGS NF** font (linked in the Powerlevel10k README) and select it in the terminal's profile so the icons render. Re-run the wizard with `p10k configure`.

## 5. hstr: better history search

```bash
sudo apt install hstr
hstr --show-configuration >> ~/.bashrc   # binds Ctrl-R to hstr and adds the `hh` alias
```

Run `hstr --show-configuration` first to see what it will add. For zsh, append to `~/.zshrc` instead.

## 6. Handy one-liners

```bash
curl -4 https://ifconfig.me                                   # public IPv4 address
cd "$(dirname "$(readlink -f "$(command -v cling)")")"        # go to a program's real install dir
```

`command -v` may return a symlink like `/usr/bin/cling`; `readlink -f` follows it to the real location ([[linux-file-management_en#2. Symbolic and hard links|VII.E.01 symlinks]]).
