---
title: "VII.F.06 Suspend on Lid Close with an External Monitor"
permalink: notes/linux_handbook/ubuntu_lid_close_suspend_external_monitor_en
---

[[ubuntu-lid-close-suspend-external-monitor_zh|VII.F.06 中文版]] · [[systems/linux/gnome/index|VII.F.00 GNOME desktop]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

On Ubuntu 26.04, closing the laptop lid while an external monitor is connected does not suspend the machine. This note explains why, and how a small `acpid` rule makes the lid suspend the laptop anyway, with troubleshooting and how to undo it.

## 1. Problem

With an external monitor connected, closing the laptop lid switches Ubuntu/GNOME to **clamshell mode**: the external monitor stays on as the primary display. Setting `lid-close-suspend-with-external-monitor` to `true` did not fix this.

## 2. How the fix works

Use the ACPI daemon (`acpid`) to run `systemctl suspend` whenever the lid closes. The laptop suspends, and the external monitor normally enters standby after losing the video signal.

```mermaid
flowchart LR
  L["Lid closes"] --> E["ACPI event<br/>button/lid LID close"]
  E --> A["acpid matches the rule<br/>/etc/acpi/events/force-suspend-on-lid-close"]
  A --> S["systemctl suspend"]
  S --> M["Laptop sleeps;<br/>monitor loses signal → standby"]
```

> [!note]
> This method **suspends the computer**; it does not merely switch off the displays while keeping Ubuntu, SSH, or containers running.

## 3. Set it up

1. **Verify suspend works:**

   ```bash
   systemctl suspend
   ```

   If the laptop suspends and both displays go dark, continue.

2. **Install and start `acpid`:**

   ```bash
   sudo apt install acpid
   sudo systemctl enable --now acpid
   ```

3. **Check lid events:**

   ```bash
   acpi_listen
   ```

   Close and reopen the lid. Typical events:

   ```text
   button/lid LID close
   button/lid LID open
   ```

   Press `Ctrl+C` to stop listening.

4. **Add the suspend rule:**

   ```bash
   sudo nano /etc/acpi/events/force-suspend-on-lid-close
   ```

   File contents:

   ```ini
   event=button/lid.*close
   action=/usr/bin/systemctl suspend
   ```

5. **Activate and test:**

   ```bash
   sudo systemctl restart acpid
   ```

   Close the lid: **Ubuntu suspends, and the external monitor should enter standby.** Reopen the lid to wake the machine (if supported by your laptop).

## 4. Troubleshooting

| Symptom | Check |
|---|---|
| Nothing happens when the lid closes | Does `acpi_listen` report lid events? Is `acpid` running (`systemctl status acpid`)? |
| `systemctl suspend` alone fails | Fix suspend first; this rule only triggers it. |
| The monitor's power LED stays lit | Normal in *standby*; it does not mean Ubuntu is still displaying an image. |

## 5. Undo

```bash
sudo rm /etc/acpi/events/force-suspend-on-lid-close
sudo systemctl restart acpid
```
