---
title: "VII-H-01 Universal Clipboard"
permalink: notes/macos/macos_universal_clipboard_fix_en
---

[[macos-universal-clipboard-fix_zh|VII-H-01 中文版]] · [[systems/macos/index|VII-H macOS]]

With **Universal Clipboard**, you can copy something on your iPhone and paste it on your Mac, or the other way round. Mine only worked one way: Mac to iPhone was fine, but iPhone to Mac failed. This page records how I fixed it. It describes what I saw, how Universal Clipboard works (and why just one direction can break), what Apple says you need, and the steps to try, starting with the least disruptive.

> [!summary] Result
> On this Mac mini, running `killall useractivityd sharingd` got iPhone → Mac working again, with no `sudo` and no restart.
> This is what worked for me, not Apple's official fix. If it doesn't help you, work through the [[#4. Troubleshooting order|VII-H-01 troubleshooting order]] below.

## 1. Symptom

| Item | Status |
|---|---|
| Devices | iPhone + Mac mini, signed in to the same Apple Account (formerly Apple ID) |
| Paste Mac → iPhone | ✅ Works |
| Paste iPhone → Mac | ❌ Fails |
| Handoff | ✅ Works |
| Local `pbcopy` / `pbpaste` on the Mac | ✅ Works |

`pbcopy` and `pbpaste` are terminal commands that copy to and paste from the Mac's clipboard. If they work, you only know that the **Mac's own clipboard** is fine. Copying between devices takes a different route: Bluetooth to find the other device and Wi-Fi to send the content, run by background programs such as `sharingd`. So the problem can still be in that route.

## 2. How it works (and why it can fail in one direction)

Universal Clipboard is part of Continuity, Apple's set of features that let your devices work together. Handoff is another of them. A copy from iPhone to Mac goes like this:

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

1. When you copy something, the device uses **Bluetooth Low Energy** to tell nearby devices on the same Apple Account that there's something new on the clipboard.
2. The content itself goes over **Wi-Fi**, on a direct link between the two devices.
3. On the Mac, two background programs do most of the work: `sharingd` (sharing and Handoff) and `useractivityd` (tracking what you're doing, for Handoff).

Each device has its own programs for sending and for receiving. The most likely explanation is that the program that **receives** on the Mac got stuck. That would break iPhone → Mac while Mac → iPhone kept working. Restarting those programs fixed it, which fits this explanation.

## 3. Official prerequisites

According to [Apple: Use Universal Clipboard](https://support.apple.com/en-us/102430) and [Apple: Use Handoff](https://support.apple.com/en-us/102426), you need all of these:

- Both devices support Continuity and are **close to each other**.
- Both devices are signed in to iCloud with the **same Apple Account**.
- Both devices have **Wi-Fi** and **Bluetooth** turned on.
- Both devices have **Handoff** turned on (the default):

| Device | Where the Handoff switch is |
|---|---|
| **Mac** (macOS Ventura 13 and later) | System Settings → General → AirDrop & Continuity (older name: AirDrop & Handoff) → turn on "Allow Handoff between this Mac and your iCloud devices" |
| **iPhone** | Settings → General → AirPlay & Continuity (older name: AirPlay & Handoff) → turn on Handoff |

The copied content only stays available on the other device for a **short time**, and copying something new on either device replaces it. So when you test, **paste right after you copy**.

## 4. Troubleshooting order

Start with the gentlest step. After each one, **copy some new text** on the iPhone, paste it on the Mac and test both directions.

```mermaid
flowchart TD
  S1["1. Check the official prerequisites"] -->|"still fails"| S2["2. Turn Handoff off and on<br/>(Bluetooth and Wi-Fi too if needed)"]
  S2 -->|"still fails"| S3["3. killall useractivityd sharingd"]
  S3 -->|"still fails"| S4["4. Restart both devices"]
  S4 -->|"still fails"| S5["5. Check the Apple Account;<br/>sign out of iCloud and back in last"]
  S1 & S2 & S3 & S4 & S5 -.->|"works again"| OK["Done"]
```

1. **Check the official prerequisites** ([[#3. Official prerequisites|VII-H-01 section 3]]): same Apple Account, Wi-Fi and Bluetooth on, Handoff on for both devices.
2. **Turn Handoff off and on again on both devices** (and Bluetooth and Wi-Fi too, if needed).
3. **Restart the two background programs on the Mac** (this is what worked on my machine):

   ```bash
   killall useractivityd sharingd
   ```

   - Both programs run under your own account, so a plain `killall` stops them. macOS (through `launchd`) starts them again straight away, so **you don't need `sudo` or a restart**.
   - Handoff, AirDrop and similar features may stop for a moment while this happens.
   - If it says `No matching processes`, no program of that name is running right now. It doesn't mean you need `sudo`. Go on to the next step.

4. **Restart both devices normally.**
5. **Still failing:** check on both the iPhone and the Mac that they're signed in to the same Apple Account. If you have to, sign out of iCloud and back in. This step changes the most, so it comes last.
