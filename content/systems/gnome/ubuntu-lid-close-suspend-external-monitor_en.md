---
title: "VII-F-05 Lid Close Suspend"
permalink: notes/linux_handbook/ubuntu_lid_close_suspend_external_monitor_en
---

[[ubuntu-lid-close-suspend-external-monitor_zh|VII-F-05 中文版]] · [[systems/gnome/index|VII-F GNOME desktop]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

On Ubuntu 26.04, if an external monitor is plugged in, closing the laptop lid doesn't put the laptop to sleep. This page explains why and shows a small `acpid` rule that makes the lid put the laptop to sleep anyway. It also covers what to check if it doesn't work and how to undo it.

## 1. Problem

When an external monitor is plugged in and you close the lid, Ubuntu switches to **clamshell mode**. It assumes you want to keep working on the big screen, so the external monitor stays on as the main display. Setting `lid-close-suspend-with-external-monitor` to `true` didn't change this.

## 2. How the fix works

When you close the lid, the laptop's hardware sends a signal through **ACPI**, the standard way hardware reports power events to the operating system. A small background service, the ACPI daemon (`acpid`), can listen for that signal and run a command. Here, the command is `systemctl suspend`. The laptop goes to sleep, and the external monitor usually goes into standby once it stops getting a picture.

```mermaid
flowchart LR
  L["Lid closes"] --> E["ACPI event<br/>button/lid LID close"]
  E --> A["acpid matches the rule<br/>/etc/acpi/events/force-suspend-on-lid-close"]
  A --> S["systemctl suspend"]
  S --> M["Laptop sleeps;<br/>monitor loses signal → standby"]
```

> [!note]
> This **puts the whole computer to sleep**. It doesn't just turn off the screens while Ubuntu, SSH sessions or containers keep running.

## 3. Set it up

1. **Check that sleep works on its own:**

   ```bash
   systemctl suspend
   ```

   If the laptop goes to sleep and both screens go dark, carry on.

2. **Install and start `acpid`:**

   ```bash
   sudo apt install acpid
   sudo systemctl enable --now acpid
   ```

3. **Check that it sees the lid:**

   ```bash
   acpi_listen
   ```

   Close the lid and open it again. You should see something like:

   ```text
   button/lid LID close
   button/lid LID open
   ```

   Press `Ctrl+C` to stop watching.

4. **Add the sleep rule:**

   ```bash
   sudo nano /etc/acpi/events/force-suspend-on-lid-close
   ```

   Put this in the file:

   ```ini
   event=button/lid.*close
   action=/usr/bin/systemctl suspend
   ```

5. **Turn it on and test:**

   ```bash
   sudo systemctl restart acpid
   ```

   Close the lid: **Ubuntu goes to sleep, and the external monitor should go into standby.** Open the lid to wake the laptop, if your model supports that.

## 4. Troubleshooting

| Symptom | Check |
|---|---|
| Nothing happens when the lid closes | Does `acpi_listen` show lid events? Is `acpid` running (`systemctl status acpid`)? |
| `systemctl suspend` on its own fails | Fix sleep first. This rule only starts it. |
| The monitor's power light stays on | That's normal in *standby*. It doesn't mean Ubuntu is still sending a picture. |

## 5. Undo

```bash
sudo rm /etc/acpi/events/force-suspend-on-lid-close
sudo systemctl restart acpid
```
