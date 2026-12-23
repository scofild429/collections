---
title: "IV-E-02 VLAN Tags and Ports"
permalink: vlan/vlan_tagging_and_switch_ports_en
---

[[vlan-tagging-and-switch-ports_zh|IV-E-02 中文版]] · [[networking/vlans/index|IV-E VLANs]]

A VLAN is a separate local network (Layer 2) that shares switch hardware with other VLANs. When a frame travels between switches, a small label, the **802.1Q tag**, says which VLAN it belongs to.

This page explains where that tag sits, how a switch keeps each VLAN's frames apart, why direct traffic needs the same VLAN *and* the same subnet, how the tag can differ from cable to cable, and what a switch is told versus what it works out for itself.

How a Linux host joins a VLAN is in [[netplan-vlan-interface_en|IV-E-04 Netplan VLAN Interface]]; how to test whether two hosts share a VLAN is in [[connecting-two-subnets_en#2. Test whether two subnets share Layer 2|IV-E-03 Connecting Two Subnets, section 2]]. The general ideas (what a VLAN is, how it differs from a subnet and how traffic is routed between VLANs) are in [[vlans-and-inter-vlan-routing_en|IV-E-01 VLANs and Inter-VLAN Routing]].

## 1. The tag is in the Ethernet frame

**The tag is in the Ethernet frame, not in the IP packet.** The IEEE 802.1Q standard slips 4 bytes in after the sender's MAC:

```text
Untagged:  | Dst MAC (6) | Src MAC (6) | EtherType (2) | IP packet ...                         | FCS (4) |
Tagged:    | Dst MAC (6) | Src MAC (6) | 0x8100 (2) | PCP 3b · DEI 1b · VID 12b | EtherType (2) | IP packet ... | FCS (4) |
                                       └────── 802.1Q tag (4 bytes), VID = 3032 ──────┘
```

| Field | Size | Meaning |
|---|---|---|
| TPID `0x8100` | 16 bits | Says "this frame has an 802.1Q tag" |
| **PCP** | 3 bits | Priority (QoS) |
| **DEI** | 1 bit | Marks frames that may be dropped first when there's a traffic jam |
| **VID** | 12 bits | The VLAN number: 1 to 4094 (0 and 4095 are reserved). 3032 fits |

- The **switch** reads the tag and the MACs. **Computers and routers** read the IP addresses.
- `tcpdump -e` shows the tag, for example `ethertype 802.1Q (0x8100) … vlan 3032, p 0, ethertype ARP`.
- The IP packet travels *inside* the frame. VLAN and IP subnet are only linked by habit: one subnet per VLAN.

## 2. How a switch forwards inside a VLAN

**Inside a switch**, everything is kept separate for each VLAN:

```text
MAC address table
VLAN   MAC                 Port
3032   aa:bb:cc:00:00:01   port 5
3032   aa:bb:cc:00:00:02   port 24 (uplink)
30     aa:bb:cc:00:00:09   port 7
```

For each incoming frame the switch:

1. Works out the VLAN. On an **access port** (a socket for one ordinary device) it's the port's own VLAN. On a **trunk** (a cable carrying several VLANs, usually between switches) it's the tag, or the **native VLAN** if the frame has no tag.
2. Looks up the destination MAC **only in that VLAN's table**, and sends the frame only to ports in that VLAN.
3. Copies broadcasts (ARP, DHCP Discover) **only within that VLAN**.

Steps 2 and 3 are the ordinary learning, forwarding and flooding rules of [[ethernet-switching-and-mac-tables_en|IV-C-03 Ethernet Switching]], applied to one VLAN at a time.

So a VLAN behaves like a **separate switch sharing the same hardware**. It can stretch across many switches, as long as the trunks between them carry its number. **Different VLANs never see each other's frames, on any switch.** They only meet at a router, often an SVI on a Layer 3 switch (see [[vlans-and-inter-vlan-routing_en#3. Routing between VLANs: L3 switches and SVIs|IV-E-01 VLANs and Inter-VLAN Routing, section 3]]).

| Communication | Path | Firewall involved? |
|---|---|---|
| Same VLAN, same subnet | Straight through the switches | ❌ No |
| Different VLANs | Through the router (gateway) | ✅ Possibly |

## 3. Direct traffic needs the same VLAN and the same subnet

**Talking directly needs two things at once:**

| Layer | Condition | Who decides |
|---|---|---|
| L3 (IP) | Both IP addresses are in the same subnet | The computer: "it's local → no gateway, send directly" (see [[multi-homed-route-selection_en#2. Longest prefix match\|IV-C-06 Route Selection, section 2]]) |
| L2 (VLAN) | Both ports are in the same VLAN | The switch: "same VLAN → deliver the frame" |

Same subnet but different VLANs means silence: an ARP request never reaches the other computer. That was the `arping` failure at the very start of [[vlan3032-case-report_en#5.1 Diagnosis, steps 1 and 2|IV-E-06 the VLAN 3032 case]].

## 4. Each port carries the VLAN its own way

**"Same VLAN" doesn't mean "the same tag on every cable".** What two computers share is **membership** of the VLAN. Each port carries the VLAN its own way, and the switches add and remove tags as needed:

```mermaid
flowchart LR
    N["node01<br/>network C untagged<br/>VLAN 3032 tagged"] -- "trunk port" --- SW2["Switch 2"]
    SW2 -- "trunk, VLAN 3032 allowed" --- SW1["Switch 1"]
    SW1 -- "access port in VLAN 3032 (untagged)" --- S1["server 1"]
```

*(An illustration. Server 1's port type wasn't checked.)*

## 5. Port membership is configured, not discovered

**How does the switch know the VLANs?** It doesn't find them out. **The admin sets each port up by hand**:

| Port type | Configuration | Incoming frames are assigned to |
|---|---|---|
| Access | "this port is in VLAN 3032" | VLAN 3032 (frames arrive without a tag) |
| Trunk | "allowed: 30, 3032; native: 30" | The tag's VLAN, or the native VLAN if there's no tag |

A trunk with a native VLAN is how one cable can carry one network without tags and another VLAN with tags at the same time, as node01's port does in [[vlan3032-case-report_en#5.3 Isolating the fault, steps 7 to 10|IV-E-06 the case, step 7]].

## 6. How switches learn MAC addresses

What the switch **does** work out for itself is MAC addresses, by the rule in [[ethernet-switching-and-mac-tables_en#1. Learning: source MAC to port|IV-C-03 Ethernet Switching, section 1]]. Across two switches and a trunk, the first contact between node01 and server 1 goes like this:

1. node01 doesn't know server 1's MAC, so it sends an ARP broadcast out of `vlan3032`, tagged 3032.
2. Switch 2 copies it to all its VLAN 3032 ports, including the cable to switch 1 (the **uplink**), and notes "node01's MAC: VLAN 3032, behind this port".
3. Switch 1 receives it on the trunk, copies it to its VLAN 3032 ports (taking the tag off on access ports), and notes node01's MAC behind the uplink.
4. Server 1 replies. The switches now know both MACs, so the reply goes only toward node01.
5. From then on, frames go straight from port to port, without copying.

```mermaid
sequenceDiagram
    participant N as node01
    participant S2 as Switch 2
    participant S1 as Switch 1
    participant S as server 1
    N->>S2: 1. ARP broadcast, tagged 3032
    Note over S2: 2. learns node01's MAC (VLAN 3032, this port)
    S2->>S1: 2. flooded to VLAN 3032 ports incl. the uplink
    Note over S1: 3. learns node01's MAC behind the uplink
    S1->>S: 3. flooded, tag removed on access ports
    S->>S1: 4. ARP reply
    S1->>S2: 4. forwarded only toward node01
    S2->>N: 4. ARP reply
    Note over N,S: 5. from now on port-to-port, no flooding
```

## 7. Dynamic VLAN mechanisms

Automatic methods exist, but in data-center and server networks VLAN membership is almost always set by hand:

- **802.1X** with automatic VLAN choice: the switch puts a device into a VLAN after it logs in.
- **VTP** (Cisco) and **MVRP/GVRP**: these share VLAN definitions between switches.
