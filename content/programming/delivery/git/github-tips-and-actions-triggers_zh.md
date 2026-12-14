---
title: "V.D.02 GitHub 技巧与 Actions 触发条件"
unlisted: true
permalink: notes/linux_handbook/github_tips_and_actions_triggers_zh
---

[[github-tips-and-actions-triggers_en|V.D.02 English]] · [[programming/delivery/git/index|V.D.00 Git]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

两个 GitHub 小技巧，以及启动 GitHub Actions 工作流的事件。普通的 Git 命令（提交、分支、撤销）见 [[git-workflow-and-undo_zh|V.D.01 Git 工作流程与撤销]]。

## 1. GitHub 技巧

| 任务 | 做法 |
|---|---|
| 获取原始文件 URL | 在 GitHub 上打开文件，点击 **Raw**（`raw.githubusercontent.com/...`）。 |
| 在本地检出拉取请求 | `gh pr checkout NUMBER`（GitHub CLI）。 |

## 2. GitHub Actions 中的 CI/CD 触发条件

CI 工作流由事件启动。在 GitHub Actions 中，它们列在 `on:` 下：

```yaml
on:
  push:
    branches: [main]
  pull_request:                 # PR 被创建或更新
  workflow_dispatch:            # 手动的 "Run workflow" 按钮
  schedule:
    - cron: "0 3 * * 1"         # 每周一 03:00 UTC
  workflow_run:                 # 另一个工作流结束之后
    workflows: [Build]
    types: [completed]
  repository_dispatch:          # 通过 REST API 发来的外部事件
```

| 事件 | 何时启动工作流 |
|---|---|
| `push` | 推送提交时（此处只限 `main`） |
| `pull_request` | PR 被创建或更新时 |
| `workflow_dispatch` | 有人点击手动的 **Run workflow** 按钮时 |
| `schedule` | 到达 cron 时间时（UTC） |
| `workflow_run` | 另一个工作流（此处为 `Build`）结束时 |
| `repository_dispatch` | 外部系统通过 REST API 发送事件时 |
