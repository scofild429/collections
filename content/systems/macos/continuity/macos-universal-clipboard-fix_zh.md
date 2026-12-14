---
title: "VII.H.01 修复 iPhone → Mac 通用剪贴板单向失效"
unlisted: true
aliases:
  - Mac
craft_id: FE960577-F583-4F1A-A152-364F03E6D5DE
craft_source: "craftdocs://open?spaceId=f0e27734-d8b8-47ce-be9d-9b35def0cb70&blockId=FE960577-F583-4F1A-A152-364F03E6D5DE"
imported: 2026-09-27
permalink: notes/macos/macos_universal_clipboard_fix_zh
---

[[macos-universal-clipboard-fix_en|VII.H.01 English]] · [[systems/macos/continuity/index|VII.H.00 Apple 连续互通]] · [[systems/macos/index|VII.H.– macOS]]

本篇记录一次通用剪贴板单向失效的排查：Mac → iPhone 能粘贴，iPhone → Mac 却不行。下面依次说明现象、通用剪贴板的工作原理（以及为什么会只坏一个方向）、Apple 的官方前提，以及从轻到重的排查顺序。

> [!summary] 结论
> 在这台 Mac mini 上，执行 `killall useractivityd sharingd` 后，iPhone → Mac 方向恢复正常，无需 `sudo`，也无需重启。
> 这是个人故障记录，不是 Apple 官方修复步骤；若无效，按下面的[[#4. 排查顺序|VII.H.01 排查顺序]]继续。

## 1. 现象

| 项目 | 状态 |
|---|---|
| 设备 | iPhone + Mac mini，登录同一 Apple Account（原 Apple ID） |
| Mac → iPhone 粘贴 | ✅ 正常 |
| iPhone → Mac 粘贴 | ❌ 失败 |
| Handoff（接力） | ✅ 正常 |
| Mac 本地 `pbcopy` / `pbpaste` | ✅ 正常 |

`pbcopy` / `pbpaste` 正常只说明 **Mac 本地剪贴板** 没问题；跨设备剪贴板走的是另一条链路（蓝牙发现 + Wi-Fi 传输，由 `sharingd` 等后台进程负责），所以本地正常不能排除跨设备故障。

## 2. 工作原理（为什么会单向失效）

通用剪贴板（Universal Clipboard）是 Continuity / Handoff 的一部分：

```mermaid
sequenceDiagram
  participant I as iPhone
  participant M as Mac（sharingd、useractivityd）
  I->>I: 复制文本
  I-->>M: ① 蓝牙低功耗：通告“有新剪贴板”
  M->>I: ② 通过 Wi-Fi 直连请求内容
  I->>M: ② 剪贴板内容经 Wi-Fi 传输
  M->>M: ③ sharingd / useractivityd 交给系统剪贴板，可以粘贴
```

1. 一台设备复制内容后，通过**蓝牙低功耗**让附近、同一 Apple Account 的设备发现“有新剪贴板”。
2. 剪贴板内容通过 **Wi-Fi**（设备之间的直接连接）传到另一台设备。
3. Mac 上负责这些工作的主要是用户级后台进程 `sharingd`（共享/接力）和 `useractivityd`（用户活动/Handoff）。

发送和接收由两端各自的进程处理。一种合理的解释是：Mac 上负责**接收**的进程状态卡住了，于是只有 iPhone → Mac 方向失效，而 Mac → iPhone 仍然正常。重启这些进程后恢复，也符合这个解释。

## 3. 官方前提

根据 [Apple：使用通用剪贴板](https://support.apple.com/en-us/102430) 和 [Apple：使用接力](https://support.apple.com/en-us/102426)：

- 两台设备都支持 Continuity，并且**彼此靠近**。
- 两台设备在 iCloud 中登录**同一个 Apple Account**。
- 两台设备都打开 **Wi-Fi** 和 **蓝牙**。
- 两台设备都打开 **Handoff**（默认开启）：

| 设备 | Handoff 开关位置 |
|---|---|
| **Mac**（macOS Ventura 13 及以后） | 系统设置 → 通用 → 隔空投送与连续互通（旧版名称：隔空投送与接力）→ 打开“允许在这台 Mac 和你的 iCloud 设备之间使用接力” |
| **iPhone** | 设置 → 通用 → 隔空播放与连续互通（旧版名称：隔空播放与接力）→ 打开“接力” |

复制的内容只会在另一台设备上**短暂保留**；任一设备再复制新内容，就会替换它。所以测试时要**复制后立即粘贴**。

## 4. 排查顺序

从最轻的操作开始，每一步之后都在 iPhone 上**重新复制一段新文本**，再到 Mac 上粘贴，并测试两个方向。

```mermaid
flowchart TD
  S1["1. 核对官方前提"] -->|"仍失败"| S2["2. 关闭再打开 Handoff<br/>（必要时还有蓝牙、Wi-Fi）"]
  S2 -->|"仍失败"| S3["3. killall useractivityd sharingd"]
  S3 -->|"仍失败"| S4["4. 重启两台设备"]
  S4 -->|"仍失败"| S5["5. 核对 Apple Account；<br/>最后才退出并重新登录 iCloud"]
  S1 & S2 & S3 & S4 & S5 -.->|"恢复"| OK["完成"]
```

1. **核对官方前提**（[[#3. 官方前提|VII.H.01 第 3 节]]）：同一 Apple Account、Wi-Fi 和蓝牙都开着、两台设备都开了 Handoff。
2. **在两台设备上关闭再打开 Handoff**（必要时也关闭再打开蓝牙和 Wi-Fi）。
3. **重启 Mac 上的相关进程**（本机有效的方法）：

   ```bash
   killall useractivityd sharingd
   ```

   - 这两个是当前用户的进程，普通 `killall` 就能结束；`launchd` 会自动重新启动它们，所以**不需要 `sudo`，也不需要重启**。
   - 执行期间，接力、隔空投送等功能可能短暂中断。
   - 若提示 `No matching processes`，说明当前没有同名进程在运行，并不代表需要 `sudo`；直接进入下一步。

4. **正常重启两台设备。**
5. **仍然失败**：在 iPhone 和 Mac 上确认登录的是同一个 Apple Account；必要时退出并重新登录 iCloud（这一步影响较大，放到最后）。
