---
title: "IV-E-04 Netplan VLANs"
permalink: vlan/netplan_vlan_interface_en
---

[[netplan-vlan-interface_zh|IV-E-04 中文版]] · [[networking/vlans/index|IV-E VLANs]]

On Ubuntu, you describe the network settings in **netplan** files, written in YAML (a simple indented text format), and **systemd-networkd** does the actual work underneath.

This page shows how to safely add a VLAN connection (`vlan3032`, riding on the real network card `enp1s0f0np0`): find and back up the files, write the `vlans:` block, apply it without a reboot, check it worked, and choose between DHCP and a fixed address. What the 802.1Q tag is is explained in [[vlan-tagging-and-switch-ports_en|IV-E-02 VLAN Tagging and Switch Ports]]; what to do when the connection gets no address is in [[vlan-interface-dhcp-troubleshooting_en|IV-E-05 Troubleshooting a VLAN Interface]].

## 1. Find and back up the configuration

```bash
ls -l /etc/netplan/                 # e.g. 00-installer-config.yaml, 01-netcfg.yaml, 50-cloud-init.yaml
sudo cat /etc/netplan/*.yaml        # reading needs root
sudo netplan get                    # the merged configuration netplan actually uses
```

Things to know:

| Topic | Rule |
|---|---|
| Several files | **Combined in alphabetical order.** If the same setting appears twice, the later file wins: `90-…` overrides `50-…` |
| `50-cloud-init.yaml` | If it says it was written by cloud-init (a setup tool on cloud and server images), your changes may be overwritten at boot. Put your additions in a separate file such as `/etc/netplan/90-vlan.yaml`, or switch off cloud-init's network handling (`/etc/cloud/cloud.cfg.d/99-disable-network-config.cfg` containing `network: {config: disabled}`) |
| Permissions | Netplan warns if other users can read the files. Fix it with `sudo chmod 600 /etc/netplan/*.yaml` |
| Backups | **Keep them outside `/etc/netplan/`.** Netplan applies every `*.yaml` file in that folder, so a copy left there would be applied too |

```bash
sudo cp /etc/netplan/FILE.yaml /root/FILE.yaml.bak
```

## 2. Systems without netplan

**No `/etc/netplan/` folder?** Then the machine uses something else:

| System | Where the config lives | How to view it |
|---|---|---|
| RHEL / Rocky / Alma / Fedora | NetworkManager: `/etc/NetworkManager/system-connections/` (older systems: `/etc/sysconfig/network-scripts/ifcfg-*`) | `nmcli connection show` |
| Debian without netplan | `/etc/network/interfaces`, `/etc/network/interfaces.d/` | `cat /etc/network/interfaces` |
| Plain systemd-networkd | `/etc/systemd/network/*.network`, `*.netdev` | `networkctl status` |

To see which Linux version and network tool a machine uses: `cat /etc/os-release`, `nmcli connection show`, `networkctl`.

## 3. The vlans block

The block added to one of the netplan files in the VLAN 3032 case:

```yaml
  vlans:
    vlan3032:
      id: 3032
      link: enp1s0f0np0

      dhcp4: true
      dhcp-identifier: mac

      dhcp4-overrides:
        use-routes: false
        use-dns: false

      optional: true
```

**What each line does:**

| Key | Meaning | Why it's there |
|---|---|---|
| `vlan3032:` | Name of the new connection | Any name works; `vlan<ID>` keeps it easy to read |
| `id: 3032` | The VLAN number put into the 802.1Q tag | Must match network A's VLAN on the switch |
| `link: enp1s0f0np0` | The real network card (the **parent**) that carries the tagged frames | A VLAN connection is virtual and needs a real one underneath |
| `dhcp4: true` | Get an IPv4 address by DHCP | The computer needs nothing else (see [[dhcp-exchange-relay-and-scopes_en#4. How a client reaches the right server and pool\|IV-D-02 DHCP, section 4]]) |
| `dhcp-identifier: mac` | Send the MAC address as the DHCP client ID (systemd-networkd normally sends a different ID, a DUID) | Servers that reserve or log addresses by MAC (for example Windows DHCP) recognise the computer |
| `use-routes: false` | Ignore the gateway and routes DHCP offers on this network | **Stops a second default route appearing.** The subnet route is still created (see [[multi-homed-route-selection_en#1. The connected route appears by itself\|IV-C-06 Route Selection, section 1]]) |
| `use-dns: false` | Ignore the DNS servers DHCP offers here | Keeps the system's DNS as it was |
| `optional: true` | Startup doesn't wait for this connection (`systemd-networkd-wait-online`) | A missing VLAN won't delay or block startup |

## 4. Where the block goes

**Where it goes matters.** In YAML, indentation is meaning. `vlans:` sits at the same level as `ethernets:`, two spaces in under `network:`. The parent must be listed under `ethernets:`, even if it has no IP address of its own:

```yaml
network:
  version: 2
  ethernets:
    enp1s0f0np0:
      # existing main-interface settings stay as they are
      # (e.g. dhcp4: true, critical: true)
  vlans:
    vlan3032:
      id: 3032
      link: enp1s0f0np0
      # ...
```

## 5. DNS settings are optional

The machine these settings were copied from also had a `nameservers:` block. This is pieced together from the troubleshooting session, not an exact copy:

```yaml
      nameservers:
        addresses: [10.107.32.4, 10.107.32.5]
        search: [ceph.example.com]
```

That machine uses `use-dns: false` to ignore DNS from DHCP and then names these servers itself. **`nameservers` is optional** for both real and VLAN connections. DNS applies to the whole system, so node01 still looks names up through its main connection's DNS. Only add it if you need network A's DNS servers or search domain.

## 6. ethernets and vlans compared

**The same settings, plus two extra keys.**

| Setting | `ethernets:` | `vlans:` |
|---|---|---|
| `dhcp4`, `dhcp-identifier`, `dhcp4-overrides` | ✅ | ✅ |
| `addresses`, `routes`, `routing-policy` | ✅ | ✅ |
| `nameservers`, `mtu`, `optional`, `critical` | ✅ | ✅ |
| `id` (VLAN number) | — | ✅ required |
| `link` (parent) | — | ✅ required |
| `match`, `set-name`, `wakeonlan` (hardware) | ✅ | — |

## 7. Properties of a VLAN interface

| Property | Consequence |
|---|---|
| **Tied to its parent** | If the parent goes down (cable pulled, switch port switched off), the VLAN connection goes down too |
| **One parent, many VLANs** | `vlan3032`, `vlan3040`, … can all use `link: enp1s0f0np0`. The parent can also be a bond (several cards working as one) |
| **Same MAC as the parent**, by default | This matters for DHCP: the server sees the parent's MAC (see [[vlan-interface-dhcp-troubleshooting_en#4.2 Decode a Discover\|IV-E-05 Troubleshooting, section 4.2]]) |
| **Packet size (MTU) can't be bigger than the parent's** | `mtu: 9000` on the VLAN needs at least 9000 on the parent |

## 8. Apply without a reboot

**Saving the YAML file changes nothing by itself.** Netplan is a translator: it only reads the YAML when you run it, or at startup:

```mermaid
flowchart LR
    Y["/etc/netplan/*.yaml<br/>you edit this"] -- "netplan generate" --> G["/run/systemd/network/*<br/>generated files"]
    G -- "netplan apply / try, or at boot" --> D["systemd-networkd<br/>configures the interfaces"]
```

The workflow:

```bash
sudo netplan generate                 # syntax check: no output = OK
sudo netplan try                      # apply; press Enter within 120 s to keep it,
                                      # otherwise it rolls back (safe over SSH)
```

`sudo netplan apply` applies it straight away, without the safety timer that `try` uses to undo the change if you lose access.

- **You don't need `ip link set vlan3032 up`.** Netplan creates the connection, switches it on and starts DHCP. `ip link …` commands only change things temporarily and are lost at reboot.
- **No reboot needed, in principle.** `netplan apply` (or `try`) does it all while the machine runs. Your SSH session may freeze for a moment while connections are reconfigured. `critical: true` on the main connection helps it keep its address. Leftover state from earlier attempts can be the exception: see [[vlan3032-case-report_en#5.4 Resolution, steps 11 to 13|IV-E-06 the case, step 12]] and [[vlan-interface-dhcp-troubleshooting_en#9.3 Reset gently, one layer at a time|IV-E-05 the clean restart]].
- **Always run `generate` and `try` straight after editing.** Otherwise a mistake stays hidden until the next apply. If that's a reboot weeks later, the server may come back up with no network.

## 9. Verify the result

```bash
ip -d link show vlan3032                        # exists, UP, "vlan protocol 802.1Q id 3032"
ip -br addr show vlan3032                       # got an IP? (here: a 10.107.32.x address)
networkctl status vlan3032                      # detailed state incl. DHCP: "routable (configured)",
                                                # address shown as DHCPv4
sudo cat /run/systemd/netif/leases/*            # a lease for vlan3032 = it really came from DHCP
ip route                                        # still exactly ONE "default via" line (main interface)
ip route get SERVER1_IP                         # SERVER1_IP = server 1's address in network A;
                                                # must say "dev vlan3032" and NO "via"
ping -c 3 SERVER1_IP
```

How to read `ip route get` is explained in [[multi-homed-route-selection_en#3. Ask the kernel with ip route get|IV-C-06 Route Selection, section 3]]. If the state shows `degraded (configuring)` instead, carry on with [[vlan-interface-dhcp-troubleshooting_en#2. Read the interface state|IV-E-05 Troubleshooting, section 2]].

## 10. Addressing, DHCP or static

### 10.1 Two meanings of a fixed IP

"A fixed IP" can mean two different things:

| | A. DHCP (dynamic, or with a reservation) | B. Static IP in netplan |
|---|---|---|
| How it works | DHCP hands out the address; a reservation ties a MAC to always the same IP (see [[dhcp-exchange-relay-and-scopes_en#6. Reservations\|IV-D-02 DHCP, section 6]]) | The address is written into netplan; no DHCP at all |
| Who sets it up | The DHCP admin, on the central server | You, on node01 |
| Works without touching the DHCP server | Only if the server answers computers it doesn't know (this one does, as it turned out) | ✅ Always |
| All IPs managed in one place | ✅ | ❌ You have to write it down (IP management tool, IP list, DNS) |
| Risk of two machines getting the same IP | Low: DHCP knows the address is taken | Higher, if it isn't written down or sits inside the DHCP range |
| Changing the IP later | On the DHCP server | Edit netplan on the machine |
| Final state in the VLAN 3032 case | ✅ **In use** (dynamic lease after the reboot) | ✅ Worked during testing |

### 10.2 The static block

**Option B, the static block** (no `dhcp4`, and on purpose no gateway):

```yaml
  vlans:
    vlan3032:
      id: 3032
      link: enp1s0f0np0
      addresses:
        - 10.107.32.<your IP>/<prefix>     # e.g. /24, same as network A
      optional: true
```

Linux creates the direct route to `10.107.32.0/<prefix>` by itself. Everything else keeps using the main connection. Choose an IP **outside the DHCP range**, ask whoever runs network A for it, and write it down.

### 10.3 DHCP snooping and IP Source Guard

> **Watch out for DHCP snooping + IP Source Guard / Dynamic ARP Inspection.** These are switch security features. With them, some managed switches only allow IP addresses that DHCP handed out, and a fixed IP is then silently blocked. If a correct fixed IP doesn't work while the VLAN is fine, suspect this. In this network the fixed-address test worked, so it isn't switched on there, or not for this port.
