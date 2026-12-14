---
title: "V.D.02 GitHub Tips and Actions Triggers"
permalink: notes/linux_handbook/github_tips_and_actions_triggers_en
---

[[github-tips-and-actions-triggers_zh|V.D.02 中文版]] · [[programming/delivery/git/index|V.D.00 Git]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

Two small GitHub conveniences and the events that start a GitHub Actions workflow. Plain Git commands (commit, branch, undo) are in [[git-workflow-and-undo_en|V.D.01 Git Workflow and Undo]].

## 1. GitHub tips

| Task | How |
|---|---|
| Raw file URL | Open the file on GitHub and click **Raw** (`raw.githubusercontent.com/...`). |
| Check out a pull request locally | `gh pr checkout NUMBER` (GitHub CLI). |

## 2. CI/CD triggers in GitHub Actions

CI workflows start on events. In GitHub Actions they are listed under `on:`:

```yaml
on:
  push:
    branches: [main]
  pull_request:                 # PR opened or updated
  workflow_dispatch:            # manual "Run workflow" button
  schedule:
    - cron: "0 3 * * 1"         # Mondays 03:00 UTC
  workflow_run:                 # after another workflow finishes
    workflows: [Build]
    types: [completed]
  repository_dispatch:          # external event via the REST API
```

| Event | Starts the workflow when |
|---|---|
| `push` | Commits are pushed (here: only to `main`) |
| `pull_request` | A PR is opened or updated |
| `workflow_dispatch` | Someone clicks the manual **Run workflow** button |
| `schedule` | The cron time is reached (UTC) |
| `workflow_run` | Another workflow (here: `Build`) finishes |
| `repository_dispatch` | An external system sends an event through the REST API |
