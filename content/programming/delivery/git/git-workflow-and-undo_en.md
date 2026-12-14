---
title: "V.D.01 Git Workflow and Undo"
permalink: notes/linux_handbook/git_workflow_and_undo_en
---

[[git-workflow-and-undo_zh|V.D.01 中文版]] · [[programming/delivery/git/index|V.D.00 Git]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

Git from the command line: one-time setup, the daily add/commit/push loop, branches with merge and rebase, stashing, and how to undo almost anything. The last section maps the same actions to Magit keys in Emacs. GitHub-specific tips and CI triggers are in [[github-tips-and-actions-triggers_en|V.D.02 GitHub Tips and Actions Triggers]].

## 1. Setup

```bash
sudo apt install git
git config --global user.name "NAME"
git config --global user.email "EMAIL"
git config --global init.defaultBranch main
ssh-keygen -t ed25519 -C "EMAIL"          # then add ~/.ssh/id_ed25519.pub to GitHub → Settings → SSH keys
ssh -T git@github.com                      # test: "Hi USER! You've successfully authenticated"
```

More on SSH keys and the agent: [[linux-ssh-client-and-server_en#1. Keys and passwordless login|VI.D.02 SSH §1]].

## 2. Everyday workflow

```mermaid
flowchart LR
  W["Working tree"] -->|"git add"| I["Index (staging area)"]
  I -->|"git commit"| H["HEAD (local repository)"]
  H -->|"git push"| R["Remote (origin)"]
  R -->|"git pull"| W
  W -.->|"git diff"| I
  I -.->|"git diff --staged"| H
```

```bash
git init -b main
git remote add origin git@github.com:USER/REPO.git
git status
git add -A                                 # stage everything (new, changed, deleted)
git commit -m "message"
git push -u origin main                    # -u: remember the upstream for later push/pull

git log --oneline --graph --decorate --all
git diff                                   # unstaged changes (working tree vs index)
git diff --staged                          # staged changes (index vs HEAD)
git diff HEAD                              # all changes since the last commit
```

## 3. Branches, merge and rebase

```bash
git switch -c feature                      # create and switch
git push -u origin feature
git branch -vv                             # branches with their upstream and ahead/behind

git switch main                            # merge back
git pull --ff-only                         # update main; refuses if it would need a merge
git merge feature
git push

git branch -d feature                      # delete locally (refuses if unmerged)
git push origin --delete feature           # delete on the remote

git switch other-branch                    # auto-creates a tracking branch if exactly one remote has it
git switch --track origin/ui-mockup        # explicit form
```

| Way to combine | What happens | Use when |
|---|---|---|
| **Fast-forward merge** | If `main` hasn't moved, Git just moves the pointer; no merge commit. | `main` has no new commits |
| **Merge commit** | Otherwise a merge commit is created (`--no-ff` always makes one). | Both branches moved; history must stay as it was |
| **Rebase** (`git rebase main` while on `feature`) | Replays your commits on top of `main`, creating new commit IDs. | Your branch is not yet shared |

- During a rebase, on conflicts: fix, `git add`, `git rebase --continue`; or `git rebase --abort` to go back. Don't rebase commits others have already pulled. See [git-rebase](https://git-scm.com/docs/git-rebase).
- You need to commit or stash before switching branches only when your uncommitted changes would conflict.

## 4. Stash

```bash
git stash push -u -m "wip"                 # save changes, incl. untracked files (ignored files excluded)
git stash list
git stash pop                              # re-apply and drop; may need conflict resolution
```

## 5. Undo and recover

| Goal | Command | Notes |
|---|---|---|
| Discard unstaged edits to a file | `git restore -- FILE` | ⚠️ Edits are lost |
| Unstage a file | `git restore --staged -- FILE` | Keeps the edits |
| Fix the last commit (message/content) | `git commit --amend` | Rewrites it; if already pushed: `git push --force-with-lease` |
| Undo a commit that is already pushed | `git revert COMMIT` | Adds a new inverse commit; safe for shared history |
| Remove the last commit, keep changes staged | `git reset --soft HEAD~1` | |
| Remove the last commit, keep changes unstaged | `git reset HEAD~1` | `--mixed` is the default |
| Remove the last commit and its changes | `git reset --hard HEAD~1` | ⚠️ Discards tracked changes; may overwrite untracked files in the way |
| Find a "lost" commit | `git reflog`, then `git branch rescued COMMIT` | |
| Stop tracking a file but keep it on disk | `git rm --cached -- FILE` | Then add it to `.gitignore` and commit |

- `git revert HEAD~1` reverts the commit **before** `HEAD`, not `HEAD` itself.
- The reflog is local and expires (by default 90 days for reachable entries, 30 days for unreachable ones). Changes that were never committed or stashed cannot be recovered by Git.

## 6. Magit (Emacs)

Magit binds `C-x g` to `magit-status` by default (unless that key is already taken).

| Key | Action |
|---|---|
| `C-x g` | Open the status buffer |
| `s` / `S` | Stage item at point / stage all |
| `u` / `U` | Unstage item / unstage all |
| `c c` | Commit (opens the message buffer) |
| `C-c C-c` / `C-c C-k` | Finish / abort the commit message |
| `P p` | Push to the push-remote |
| `F p` | Pull |
| `b b` | Switch branch |
| `l l` | Log of current branch |
