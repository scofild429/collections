---
title: "V-D-02 GitHub Tips, Actions"
permalink: notes/linux_handbook/github_tips_and_actions_triggers_en
---

[[github-tips-and-actions-triggers_zh|V-D-02 中文版]] · [[programming/git/index|V-D Git]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

This page has two small GitHub tips and a list of the events that can start a GitHub Actions workflow. **GitHub Actions** runs tasks for you, such as building and testing your code, whenever something happens in your project. Plain Git commands (commit, branch, undo) are in [[git-workflow-and-undo_en|V-D-01 Git Workflow and Undo]].

## 1. GitHub tips

| Task | How |
|---|---|
| Get a link to just the file's contents | Open the file on GitHub and click **Raw** (`raw.githubusercontent.com/...`). |
| Try someone's proposed change (pull request) on your own computer | `gh pr checkout NUMBER` (GitHub's command-line tool). |

## 2. CI/CD triggers in GitHub Actions

**CI/CD** (continuous integration and delivery) means automatically checking, building and releasing code every time it changes. A **workflow** is one such automated job. It starts when certain events happen, and in GitHub Actions you list those events under `on:`:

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
| `pull_request` | A pull request (a proposed change) is opened or updated |
| `workflow_dispatch` | Someone clicks the **Run workflow** button by hand |
| `schedule` | A set time comes round (written in cron format, in UTC) |
| `workflow_run` | Another workflow (here: `Build`) finishes |
| `repository_dispatch` | An outside system sends a signal through GitHub's web API |
