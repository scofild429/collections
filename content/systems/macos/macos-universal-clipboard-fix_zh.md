---
title: "VII-H-01 通用剪贴板修复"
unlisted: true
aliases:
  - Mac
craft_id: FE960577-F583-4F1A-A152-364F03E6D5DE
craft_source: "craftdocs://open?spaceId=f0e27734-d8b8-47ce-be9d-9b35def0cb70&blockId=FE960577-F583-4F1A-A152-364F03E6D5DE"
imported: 2026-09-27
permalink: notes/macos/macos_universal_clipboard_fix_zh
---

[[macos-universal-clipboard-fix_en|VII-H-01 English]] · [[systems/macos/index|VII-H macOS]]

有了 **通用剪贴板**（Universal Clipboard），你可以在 iPhone 上复制，在 Mac 上粘贴，反过来也可以。我的却只有一个方向能用：Mac → iPhone 正常，iPhone → Mac 失败。这一篇记录我是怎样修复的：我观察到的现象、通用剪贴板的工作原理（以及为什么只有一个方向失效）、Apple 要求满足哪些条件，以及应该按什么顺序排查，从影响最小的一步开始。

> [!summary] 结论
> 在这台 Mac mini 上，执行 `killall useractivityd sharingd` 后，iPhone → Mac 方向恢复正常，无需 `sudo`，也无需重启。
> 这是在我这里有效的办法，不是 Apple 的官方修复步骤。如果对你无效，就按下面的[[#4. 排查顺序|VII-H-01 排查顺序]]继续。

## 1. 现象

| 项目 | 状态 |
|---|---|
| 设备 | iPhone + Mac mini，登录的是同一个 Apple Account（以前叫 Apple ID） |
| Mac → iPhone 粘贴 | ✅ 正常 |
| iPhone → Mac 粘贴 | ❌ 失败 |
| Handoff（接力） | ✅ 正常 |
| Mac 本地 `pbcopy` / `pbpaste` | ✅ 正常 |

`pbcopy` 和 `pbpaste` 是在终端里向 Mac 剪贴板复制、从中粘贴的命令。它们能正常使用，只说明 **Mac 自己的剪贴板** 没问题。在设备之间复制走的是另一条路径：用蓝牙找到对方设备，用 Wi-Fi 传送内容，由 `sharingd` 这类后台程序负责。所以问题仍然可能出在这条路径上。

## 2. 工作原理（为什么会单向失效）

通用剪贴板属于 Continuity（连续互通），这是 Apple 让你的各台设备协同工作的一组功能，接力（Handoff）也是其中之一。从 iPhone 复制到 Mac 的过程是这样的：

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

1. 你复制内容时，设备用 **蓝牙低功耗**（Bluetooth Low Energy）通知附近登录了同一 Apple Account 的设备：剪贴板上有新内容了。
2. 内容本身通过 **Wi-Fi** 传输，走的是两台设备之间的直接连接。
3. 在 Mac 上，大部分工作由两个后台程序完成：`sharingd`（共享和接力）和 `useractivityd`（为接力记录你正在做什么）。

每台设备都有各自负责发送和负责接收的程序。最可能的解释是：Mac 上负责**接收**的程序卡住了。这样 iPhone → Mac 就会失败，而 Mac → iPhone 仍然正常。重启这些程序后问题就解决了，这也符合这个解释。

## 3. 官方前提

根据 [Apple：使用通用剪贴板](https://support.apple.com/en-us/102430) 和 [Apple：使用接力](https://support.apple.com/en-us/102426)，下面这些条件全都要满足：

- 两台设备都支持 Continuity，并且**彼此靠近**。
- 两台设备在 iCloud 里登录的是**同一个 Apple Account**。
- 两台设备都打开了 **Wi-Fi** 和 **蓝牙**。
- 两台设备都打开了 **Handoff**（接力，默认是开的）：

| 设备 | Handoff 开关位置 |
|---|---|
| **Mac**（macOS Ventura 13 及以后） | 系统设置 → 通用 → 隔空投送与连续互通（旧版名称：隔空投送与接力）→ 打开“允许在这台 Mac 和你的 iCloud 设备之间使用接力” |
| **iPhone** | 设置 → 通用 → 隔空播放与连续互通（旧版名称：隔空播放与接力）→ 打开“接力” |

复制的内容在另一台设备上只保留**很短的时间**，任何一台设备再复制新内容，就会把它替换掉。所以测试时要**复制完马上粘贴**。

## 4. 排查顺序

从最温和的一步开始。每做完一步，都在 iPhone 上**重新复制一段新文字**，到 Mac 上粘贴，并测试两个方向。

```mermaid
flowchart TD
  S1["1. 核对官方前提"] -->|"仍失败"| S2["2. 关闭再打开 Handoff<br/>（必要时还有蓝牙、Wi-Fi）"]
  S2 -->|"仍失败"| S3["3. killall useractivityd sharingd"]
  S3 -->|"仍失败"| S4["4. 重启两台设备"]
  S4 -->|"仍失败"| S5["5. 核对 Apple Account；<br/>最后才退出并重新登录 iCloud"]
  S1 & S2 & S3 & S4 & S5 -.->|"恢复"| OK["完成"]
```

1. **核对官方前提**（[[#3. 官方前提|VII-H-01 第 3 节]]）：同一个 Apple Account，Wi-Fi 和蓝牙都已打开，两台设备都打开了 Handoff。
2. **在两台设备上把 Handoff 关闭再打开**（必要时，蓝牙和 Wi-Fi 也关闭再打开）。
3. **重启 Mac 上那两个后台程序**（在我的机器上就是这一步解决了问题）：

   ```bash
   killall useractivityd sharingd
   ```

   - 这两个程序是以你自己的账户运行的，所以普通的 `killall` 就能结束它们。macOS（通过 `launchd`）会马上把它们重新启动，所以**不需要 `sudo`，也不需要重启电脑**。
   - 这时接力、隔空投送等功能可能会短暂中断。
   - 如果提示 `No matching processes`，说明现在没有叫这个名字的程序在运行，并不代表你需要 `sudo`。直接做下一步。

4. **正常重启两台设备。**
5. **仍然失败**：在 iPhone 和 Mac 上都确认登录的是同一个 Apple Account。如果还是不行，就退出 iCloud 再重新登录。这一步改动最大，所以放在最后。
