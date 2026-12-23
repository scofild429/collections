---
title: "V-D-01 Git 工作流程与撤销"
unlisted: true
permalink: notes/linux_handbook/git_workflow_and_undo_zh
---

[[git-workflow-and-undo_en|V-D-01 English]] · [[programming/git/index|V-D Git]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

**Git** 保存着一个项目所有文件的完整历史。每一次保存下来的快照叫一个 **提交**（commit），你可以回到其中任何一个。

这一篇讲在终端里用 Git：一次性的设置、日常的“保存再上传”流程、在单独的分支上工作再把它合回来、把改动先放到一边以后再用（stash），以及几乎什么都能撤销的办法。最后一节讲在 Magit（Emacs 里的 Git 界面）中怎么做同样的事。GitHub 专用的技巧和自动构建的触发条件见 [[github-tips-and-actions-triggers_zh|V-D-02 GitHub 技巧与 Actions 触发条件]]。

## 1. 设置

```bash
sudo apt install git
git config --global user.name "NAME"
git config --global user.email "EMAIL"
git config --global init.defaultBranch main
ssh-keygen -t ed25519 -C "EMAIL"          # 然后把 ~/.ssh/id_ed25519.pub 添加到 GitHub → Settings → SSH keys
ssh -T git@github.com                      # 测试："Hi USER! You've successfully authenticated"
```

有了 SSH 密钥，GitHub 不用密码就能认出你的电脑。SSH 密钥和 agent 的更多内容见 [[linux-ssh-client-and-server_zh#1. 密钥与免密登录|VI-D-02 SSH §1]]。

## 2. 日常工作流程

一个改动要经过三个地方才能到 GitHub。你在 **工作区**（working tree，也就是你的文件夹）里改文件。`git add` 把你想要的改动放进 **暂存区**（index，staging area），就像往箱子里装东西。`git commit` 把箱子封好，作为一个快照存进你本地的历史。`git push` 把新的提交上传到服务器上那份共享的副本，也就是 **远程仓库**（remote）。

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

**分支**（branch）是一条单独的工作线。你可以在分支上尝试东西而不碰 `main`，等做好了再把它合回来。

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

| 合并方式 | 会发生什么 | 什么时候用 |
|---|---|---|
| **快进合并**（fast-forward） | 如果你开分支之后 `main` 没变过，Git 只是把 `main` 往前挪到你的分支上，不会多出一个提交。 | `main` 上没有新提交 |
| **合并提交** | 否则 Git 会做一个把两条线连起来的提交（`--no-ff` 总是会做一个）。 | 两个分支都有新提交，而你想让历史保持原样 |
| **变基**（rebase，在 `feature` 上执行 `git rebase main`） | 把你的提交在最新的 `main` 上重新放一遍，就像你是从那里开始的。这些提交会得到新的 ID。 | 还没有别人拿到你的分支 |

- 如果变基时遇到 **冲突**（两边改了同样的几行）：把文件改好，`git add` 它们，再运行 `git rebase --continue`。或者运行 `git rebase --abort`，回到开始之前的样子。不要对别人已经拉取过的提交做变基，否则他们手里的副本就对不上了。参见 [git-rebase](https://git-scm.com/docs/git-rebase)。
- 只有当你还没保存的改动会和另一个分支冲突时，才需要在切换分支前先提交或储藏。

## 4. 储藏（stash）

`stash` 把你没做完的改动先放到架子上，这样你就能带着干净的文件夹去干别的事，以后再把它们拿回来。

```bash
git stash push -u -m "wip"                 # 保存改动，包括未跟踪文件（不包括被忽略的文件）
git stash list
git stash pop                              # 重新应用并删除这条储藏；可能需要解决冲突
```

## 5. 撤销与恢复

| 目的 | 命令 | 说明 |
|---|---|---|
| 扔掉一个文件里还没 add 的修改 | `git restore -- FILE` | ⚠️ 这些修改就没了 |
| 把一个文件从暂存区拿出来 | `git restore --staged -- FILE` | 修改还在 |
| 修正最后一次提交（说明或内容） | `git commit --amend` | 会替换掉那个提交。如果已经推送了：`git push --force-with-lease` |
| 撤销一个已经推送的提交 | `git revert COMMIT` | 新加一个把它反过来的提交。别人也在用这段历史时，这样做是安全的 |
| 删掉最后一次提交，改动留在暂存区 | `git reset --soft HEAD~1` | |
| 删掉最后一次提交，改动留着但没 add | `git reset HEAD~1` | `--mixed` 是默认值 |
| 删掉最后一次提交和它的改动 | `git reset --hard HEAD~1` | ⚠️ 扔掉已跟踪文件的改动，还可能覆盖挡在路上的未跟踪文件 |
| 找回一个“丢了”的提交 | `git reflog`，然后 `git branch rescued COMMIT` | |
| 让 Git 不再跟踪一个文件，但文件留着 | `git rm --cached -- FILE` | 然后把它加进 `.gitignore` 并提交 |

`HEAD` 指你最新的那个提交，`HEAD~1` 指它前面的那个。

- `git revert HEAD~1` 撤销的是 `HEAD` **前面**的那个提交，而不是 `HEAD` 本身。
- **reflog** 是 Git 自己记的一本日记，记着 `HEAD` 去过哪里。它只在你自己的电脑上，旧的记录会过期（默认情况下，还在某个分支上的记录 90 天，其他的 30 天）。从来没提交或储藏过的改动，Git 是找不回来的。

## 6. Magit（Emacs）

Magit 是 Emacs 编辑器里的 Git 界面。默认情况下，`C-x g`（先按 Ctrl+X，再按 G）会打开 `magit-status`，除非这个键已经被别的功能占用了。

| 按键 | 操作 |
|---|---|
| `C-x g` | 打开状态缓冲区 |
| `s` / `S` | 把光标处的条目放进暂存区 / 全部放进 |
| `u` / `U` | 把条目从暂存区拿出来 / 全部拿出来 |
| `c c` | 提交（打开提交说明缓冲区） |
| `C-c C-c` / `C-c C-k` | 完成 / 放弃提交说明 |
| `P p` | 推送到 push-remote |
| `F p` | 拉取 |
| `b b` | 切换分支 |
| `l l` | 当前分支的日志 |
