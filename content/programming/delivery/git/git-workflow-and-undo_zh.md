---
title: "V.D.01 Git 工作流程与撤销"
unlisted: true
permalink: notes/linux_handbook/git_workflow_and_undo_zh
---

[[git-workflow-and-undo_en|V.D.01 English]] · [[programming/delivery/git/index|V.D.00 Git]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

命令行中的 Git：一次性设置、日常的 add/commit/push 循环、分支与合并和变基、储藏（stash），以及如何撤销几乎任何操作。最后一节把同样的操作对应到 Emacs 中 Magit 的按键。GitHub 相关技巧和 CI 触发条件见 [[github-tips-and-actions-triggers_zh|V.D.02 GitHub 技巧与 Actions 触发条件]]。

## 1. 设置

```bash
sudo apt install git
git config --global user.name "NAME"
git config --global user.email "EMAIL"
git config --global init.defaultBranch main
ssh-keygen -t ed25519 -C "EMAIL"          # 然后把 ~/.ssh/id_ed25519.pub 添加到 GitHub → Settings → SSH keys
ssh -T git@github.com                      # 测试："Hi USER! You've successfully authenticated"
```

SSH 密钥和 agent 的更多内容见 [[linux-ssh-client-and-server_zh#1. 密钥与免密登录|VI.D.02 SSH §1]]。

## 2. 日常工作流程

```mermaid
flowchart LR
  W["工作区"] -->|"git add"| I["索引（暂存区）"]
  I -->|"git commit"| H["HEAD（本地仓库）"]
  H -->|"git push"| R["远程仓库（origin）"]
  R -->|"git pull"| W
  W -.->|"git diff"| I
  I -.->|"git diff --staged"| H
```

```bash
git init -b main
git remote add origin git@github.com:USER/REPO.git
git status
git add -A                                 # 暂存全部（新增、修改、删除）
git commit -m "message"
git push -u origin main                    # -u：记住上游，之后的 push/pull 直接使用

git log --oneline --graph --decorate --all
git diff                                   # 未暂存的改动（工作区 vs 索引）
git diff --staged                          # 已暂存的改动（索引 vs HEAD）
git diff HEAD                              # 自上次提交以来的所有改动
```

## 3. 分支、合并与变基

```bash
git switch -c feature                      # 创建并切换
git push -u origin feature
git branch -vv                             # 显示分支及其上游和领先/落后情况

git switch main                            # 合并回主分支
git pull --ff-only                         # 更新 main；若需要合并则拒绝
git merge feature
git push

git branch -d feature                      # 删除本地分支（未合并时拒绝）
git push origin --delete feature           # 删除远程分支

git switch other-branch                    # 若恰好只有一个远程有此分支，会自动创建跟踪分支
git switch --track origin/ui-mockup        # 显式写法
```

| 合并方式 | 发生了什么 | 适用场景 |
|---|---|---|
| **快进合并** | 如果 `main` 没有前进，Git 只移动指针；不产生合并提交。 | `main` 上没有新提交 |
| **合并提交** | 否则会创建一个合并提交（`--no-ff` 总是创建）。 | 两个分支都前进了；历史必须保持原样 |
| **变基**（在 `feature` 上执行 `git rebase main`） | 把你的提交在 `main` 之上重放一遍，生成新的提交 ID。 | 你的分支还没有共享给别人 |

- 变基遇到冲突时：解决冲突，`git add`，`git rebase --continue`；或用 `git rebase --abort` 回到原状。不要对别人已经拉取的提交做变基。参见 [git-rebase](https://git-scm.com/docs/git-rebase)。
- 只有当未提交的改动会产生冲突时，才需要在切换分支前提交或储藏。

## 4. 储藏（stash）

```bash
git stash push -u -m "wip"                 # 保存改动，包括未跟踪文件（不包括被忽略的文件）
git stash list
git stash pop                              # 重新应用并删除这条储藏；可能需要解决冲突
```

## 5. 撤销与恢复

| 目的 | 命令 | 说明 |
|---|---|---|
| 丢弃某文件未暂存的修改 | `git restore -- FILE` | ⚠️ 修改会丢失 |
| 取消暂存某文件 | `git restore --staged -- FILE` | 保留修改 |
| 修正最后一次提交（说明/内容） | `git commit --amend` | 会改写该提交；若已推送：`git push --force-with-lease` |
| 撤销已推送的提交 | `git revert COMMIT` | 新增一个相反的提交；对共享历史是安全的 |
| 删除最后一次提交，改动保留在暂存区 | `git reset --soft HEAD~1` | |
| 删除最后一次提交，改动保留为未暂存 | `git reset HEAD~1` | `--mixed` 是默认值 |
| 删除最后一次提交及其改动 | `git reset --hard HEAD~1` | ⚠️ 丢弃已跟踪文件的改动；可能覆盖挡路的未跟踪文件 |
| 找回“丢失”的提交 | `git reflog`，然后 `git branch rescued COMMIT` | |
| 停止跟踪某文件但保留在磁盘上 | `git rm --cached -- FILE` | 然后把它加入 `.gitignore` 并提交 |

- `git revert HEAD~1` 撤销的是 `HEAD` **之前**的那个提交，而不是 `HEAD` 本身。
- reflog 只存在于本地，并且会过期（默认可达条目 90 天，不可达条目 30 天）。从未提交或储藏过的改动，Git 无法恢复。

## 6. Magit（Emacs）

Magit 默认把 `C-x g` 绑定到 `magit-status`（除非该按键已被占用）。

| 按键 | 操作 |
|---|---|
| `C-x g` | 打开状态缓冲区 |
| `s` / `S` | 暂存光标处的条目 / 全部暂存 |
| `u` / `U` | 取消暂存条目 / 全部取消暂存 |
| `c c` | 提交（打开提交说明缓冲区） |
| `C-c C-c` / `C-c C-k` | 完成 / 放弃提交说明 |
| `P p` | 推送到 push-remote |
| `F p` | 拉取 |
| `b b` | 切换分支 |
| `l l` | 当前分支的日志 |
