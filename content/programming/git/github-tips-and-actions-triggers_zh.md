---
title: "V-D-02 GitHub 技巧与 Actions"
unlisted: true
permalink: notes/linux_handbook/github_tips_and_actions_triggers_zh
---

[[github-tips-and-actions-triggers_en|V-D-02 English]] · [[programming/git/index|V-D Git]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

这一篇有两个 GitHub 小技巧，以及一份能启动 GitHub Actions 工作流的事件清单。**GitHub Actions** 会在你的项目里发生某件事时，自动替你跑一些任务，比如构建和测试代码。普通的 Git 命令（提交、分支、撤销）见 [[git-workflow-and-undo_zh|V-D-01 Git 工作流程与撤销]]。

## 1. GitHub 技巧

| 任务 | 做法 |
|---|---|
| 拿到一个只有文件内容的链接 | 在 GitHub 上打开文件，点击 **Raw**（`raw.githubusercontent.com/...`）。 |
| 在自己电脑上试一试别人提出的改动（拉取请求，pull request） | `gh pr checkout NUMBER`（GitHub 的命令行工具）。 |

## 2. GitHub Actions 中的 CI/CD 触发条件

**CI/CD**（持续集成和持续交付）的意思是：代码每改一次，就自动检查、构建并发布一次。**工作流**（workflow）就是一项这样的自动任务。它在特定事件发生时启动，在 GitHub Actions 里，这些事件列在 `on:` 下面：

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
| `push` | 有提交被推送上来时（这里只限 `main`） |
| `pull_request` | 有拉取请求（提出的改动）被创建或更新时 |
| `workflow_dispatch` | 有人手动点了 **Run workflow** 按钮时 |
| `schedule` | 到了设定的时间时（用 cron 格式写，按 UTC 时间） |
| `workflow_run` | 另一个工作流（这里是 `Build`）结束时 |
| `repository_dispatch` | 外部系统通过 GitHub 的网页 API 发来信号时 |
