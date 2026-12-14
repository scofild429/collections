---
title: "VII.H.01 Fix One-Way Universal Clipboard (iPhone → Mac)"
permalink: notes/macos/macos_universal_clipboard_fix_en
---

[[macos-universal-clipboard-fix_zh|VII.H.01 中文版]] · [[systems/macos/continuity/index|VII.H.00 Apple Continuity]] · [[systems/macos/index|VII.H.– macOS]]

A record of troubleshooting a Universal Clipboard that worked in only one direction: pasting from Mac to iPhone worked, from iPhone to Mac did not. The sections cover the symptom, how Universal Clipboard works (and why only one direction can break), Apple's official prerequisites, and a troubleshooting order from least to most disruptive.

> [!summary] Result
> On this Mac mini, running `killall useractivityd sharingd` restored iPhone → Mac, with no `sudo` and no reboot.
> This is a personal troubleshooting record, not Apple's official fix; if it doesn't help, continue with the [[#4. Troubleshooting order|VII.H.01 troubleshooting order]] below.

## 1. Symptom

| Item | Status |
|---|---|
| Devices | iPhone + Mac mini, signed in to the same Apple Account (formerly Apple ID) |
| Paste Mac → iPhone | ✅ Works |
| Paste iPhone → Mac | ❌ Fails |
| Handoff | ✅ Works |
| Local `pbcopy` / `pbpaste` on the Mac | ✅ Works |

A working `pbcopy` / `pbpaste` only proves that the **Mac's local clipboard** is fine. The cross-device clipboard uses a different path (Bluetooth discovery + Wi-Fi transfer, handled by background processes such as `sharingd`), so a working local clipboard doesn't rule out a cross-device fault.

## 2. How it works (and why it can fail in one direction)

Universal Clipboard is part of Continuity / Handoff:

```mermaid
sequenceDiagram
  participant I as iPhone
  participant M as Mac (sharingd, useractivityd)
  I->>I: copy text
  I-->>M: ① Bluetooth Low Energy: announces "new clipboard"
  M->>I: ② requests the content over direct Wi-Fi
  I->>M: ② clipboard content over Wi-Fi
  M->>M: ③ sharingd / useractivityd hand it to the system clipboard, ready to paste
```

1. After one device copies something, it uses **Bluetooth Low Energy** to let nearby devices on the same Apple Account discover that a new clipboard exists.
2. The clipboard content travels over **Wi-Fi** (a direct connection between the devices) to the other device.
3. On the Mac, the work is done mainly by the user-level background processes `sharingd` (sharing/Handoff) and `useractivityd` (user activity/Handoff).

Sending and receiving are handled by each side's own processes. A plausible explanation is that the process responsible for **receiving** on the Mac got stuck, so only iPhone → Mac failed while Mac → iPhone kept working. That restarting these processes fixed it fits this explanation.

## 3. Official prerequisites

According to [Apple: Use Universal Clipboard](https://support.apple.com/en-us/102430) and [Apple: Use Handoff](https://support.apple.com/en-us/102426):

- Both devices support Continuity and are **near each other**.
- Both devices are signed in to iCloud with the **same Apple Account**.
- Both devices have **Wi-Fi** and **Bluetooth** turned on.
- Both devices have **Handoff** turned on (the default):

| Device | Where the Handoff switch is |
|---|---|
| **Mac** (macOS Ventura 13 and later) | System Settings → General → AirDrop & Continuity (older name: AirDrop & Handoff) → turn on "Allow Handoff between this Mac and your iCloud devices" |
| **iPhone** | Settings → General → AirPlay & Continuity (older name: AirPlay & Handoff) → turn on Handoff |

The copied content stays on the other device only **briefly**; copying something new on either device replaces it. So when testing, **paste right after copying**.

## 4. Troubleshooting order

Start with the lightest step. After each step, **copy a fresh piece of text** on the iPhone, paste it on the Mac, and test both directions.

```mermaid
flowchart TD
  S1["1. Check the official prerequisites"] -->|"still fails"| S2["2. Turn Handoff off and on<br/>(Bluetooth and Wi-Fi too if needed)"]
  S2 -->|"still fails"| S3["3. killall useractivityd sharingd"]
  S3 -->|"still fails"| S4["4. Restart both devices"]
  S4 -->|"still fails"| S5["5. Check the Apple Account;<br/>sign out of iCloud and back in last"]
  S1 & S2 & S3 & S4 & S5 -.->|"works again"| OK["Done"]
```

1. **Check the official prerequisites** ([[#3. Official prerequisites|VII.H.01 section 3]]): same Apple Account, Wi-Fi and Bluetooth on, Handoff on for both devices.
2. **Turn Handoff off and back on on both devices** (Bluetooth and Wi-Fi too, if needed).
3. **Restart the relevant processes on the Mac** (what worked on this machine):

   ```bash
   killall useractivityd sharingd
   ```

   - Both are processes of the current user, so a plain `killall` ends them; `launchd` restarts them automatically, so **no `sudo` and no reboot are needed**.
   - Handoff, AirDrop and similar features may be interrupted briefly while this runs.
   - If it says `No matching processes`, no process of that name is running right now. That does not mean `sudo` is needed; go on to the next step.

4. **Restart both devices normally.**
5. **Still failing:** confirm on the iPhone and the Mac that both are signed in to the same Apple Account; if necessary, sign out of iCloud and back in (this step has the largest side effects, so it comes last).
