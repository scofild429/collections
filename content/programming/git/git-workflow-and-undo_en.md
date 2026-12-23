---
title: "V-D-01 Git Workflow and Undo"
permalink: notes/linux_handbook/git_workflow_and_undo_en
---

[[git-workflow-and-undo_zh|V-D-01 中文版]] · [[programming/git/index|V-D Git]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

**Git** keeps the full history of a project's files. Each saved snapshot is a **commit**, and you can go back to any of them.

This page covers Git in the terminal: the one-time setup, the everyday save-and-upload routine, working on separate branches and joining them back, putting changes aside for later (stash) and undoing almost anything. The last section shows the same actions in Magit, Git's interface inside Emacs. Tips that are specific to GitHub, and automated build triggers, are in [[github-tips-and-actions-triggers_en|V-D-02 GitHub Tips and Actions Triggers]].

## 1. Setup

```bash
sudo apt install git
git config --global user.name "NAME"
git config --global user.email "EMAIL"
git config --global init.defaultBranch main
ssh-keygen -t ed25519 -C "EMAIL"          # then add ~/.ssh/id_ed25519.pub to GitHub → Settings → SSH keys
ssh -T git@github.com                      # test: "Hi USER! You've successfully authenticated"
```

The SSH key lets GitHub recognize your computer without a password. More on SSH keys and the agent: [[linux-ssh-client-and-server_en#1. Keys and passwordless login|VI-D-02 SSH §1]].

## 2. Everyday workflow

A change goes through three places before it reaches GitHub. You edit files in the **working tree** (your folder). `git add` puts the changes you want into the **index** (staging area), like packing a box. `git commit` seals the box as a snapshot in your local history. `git push` uploads new commits to the shared copy on the server, the **remote**.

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

A **branch** is a separate line of work. You can try something on a branch without touching `main`, then bring it back in when it's ready.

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
| **Fast-forward merge** | If `main` hasn't changed since you branched off, Git just moves `main` forward to your branch. No extra commit is made. | `main` has no new commits |
| **Merge commit** | Otherwise Git makes a commit that joins the two lines (`--no-ff` always makes one). | Both branches have new commits, and you want to keep the history exactly as it happened |
| **Rebase** (`git rebase main` while on `feature`) | Replays your commits on top of the latest `main`, as if you'd started from there. The commits get new IDs. | No one else has your branch yet |

- If a rebase hits a **conflict** (both sides changed the same lines): fix the files, `git add` them and run `git rebase --continue`. Or run `git rebase --abort` to go back to where you started. Don't rebase commits that other people have already pulled, because their copies won't match any more. See [git-rebase](https://git-scm.com/docs/git-rebase).
- You only need to commit or stash before switching branches if your unsaved changes would clash with the other branch.

## 4. Stash

`stash` puts your unfinished changes on a shelf, so you can switch to something else with a clean folder and pick them up later.

```bash
git stash push -u -m "wip"                 # save changes, incl. untracked files (ignored files excluded)
git stash list
git stash pop                              # re-apply and drop; may need conflict resolution
```

## 5. Undo and recover

| Goal | Command | Notes |
|---|---|---|
| Throw away edits to a file that you haven't added | `git restore -- FILE` | ⚠️ The edits are gone |
| Take a file back out of the index | `git restore --staged -- FILE` | Keeps the edits |
| Fix the last commit (its message or content) | `git commit --amend` | Replaces it. If you already pushed it: `git push --force-with-lease` |
| Undo a commit you already pushed | `git revert COMMIT` | Adds a new commit that reverses it. Safe when others share the history |
| Remove the last commit, keep its changes in the index | `git reset --soft HEAD~1` | |
| Remove the last commit, keep its changes as unadded edits | `git reset HEAD~1` | `--mixed` is the default |
| Remove the last commit and its changes | `git reset --hard HEAD~1` | ⚠️ Throws away changes to tracked files, and may overwrite untracked files that are in the way |
| Find a "lost" commit | `git reflog`, then `git branch rescued COMMIT` | |
| Stop Git tracking a file but keep the file | `git rm --cached -- FILE` | Then add it to `.gitignore` and commit |

`HEAD` means your latest commit, and `HEAD~1` the one before it.

- `git revert HEAD~1` reverses the commit **before** `HEAD`, not `HEAD` itself.
- The **reflog** is Git's private diary of where `HEAD` has been. It only exists on your computer and old entries expire (by default after 90 days for entries still on a branch, 30 days for the rest). Git can't bring back changes that were never committed or stashed.

## 6. Magit (Emacs)

Magit is a Git interface inside the Emacs editor. By default, `C-x g` (Ctrl+X, then G) opens `magit-status`, unless that key is already taken.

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
