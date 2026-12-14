---
title: "IV.F.03 VLAN Tagging and Switch Ports: How 802.1Q Works"
permalink: vlan/vlan_tagging_and_switch_ports_en
---

[[vlan-tagging-and-switch-ports_zh|IV.F.03 中文版]] · [[networking/site-networks/vlans/index|IV.F.00 VLANs]]

A VLAN is a separate Layer-2 network that shares switch hardware with other VLANs. This note explains where the 802.1Q tag sits, how a switch forwards frames per VLAN, why direct traffic needs the same VLAN *and* the same subnet, how the tag can differ from port to port, and what a switch configures versus what it learns. How a Linux host joins a VLAN is in [[netplan-vlan-interface_en|IV.F.05 Netplan VLAN Interface]]; how to test whether two hosts share a VLAN is in [[connecting-two-subnets_en#2. Test whether two subnets share Layer 2|IV.F.04 Connecting Two Subnets, section 2]]. The general concepts, what a VLAN is, how it differs from a subnet and how traffic is routed between VLANs, are in [[vlans-and-inter-vlan-routing_en|IV.F.01 VLANs and Inter-VLAN Routing]].

## 1. The tag is in the Ethernet frame

**The tag is in the Ethernet frame, not in the IP packet.** IEEE 802.1Q inserts 4 bytes after the source MAC:

```text
Untagged:  | Dst MAC (6) | Src MAC (6) | EtherType (2) | IP packet ...                         | FCS (4) |
Tagged:    | Dst MAC (6) | Src MAC (6) | 0x8100 (2) | PCP 3b · DEI 1b · VID 12b | EtherType (2) | IP packet ... | FCS (4) |
                                       └────── 802.1Q tag (4 bytes), VID = 3032 ──────┘
```

| Field | Size | Meaning |
|---|---|---|
| TPID `0x8100` | 16 bits | Marks the frame as 802.1Q-tagged |
| **PCP** | 3 bits | Priority (QoS) |
| **DEI** | 1 bit | Marks frames that may be dropped first under congestion |
| **VID** | 12 bits | The VLAN ID: 1 to 4094 (0 and 4095 are reserved). 3032 fits |

- The **switch** reads the tag and the MACs. **Hosts and routers** read the IPs.
- `tcpdump -e` shows the tag, e.g. `ethertype 802.1Q (0x8100) … vlan 3032, p 0, ethertype ARP`.
- The IP packet rides *inside* the frame. VLAN and IP subnet are linked only by convention: one subnet per VLAN.

## 2. How a switch forwards inside a VLAN

**Inside a switch**, everything is kept separately per VLAN:

```text
MAC address table
VLAN   MAC                 Port
3032   aa:bb:cc:00:00:01   port 5
3032   aa:bb:cc:00:00:02   port 24 (uplink)
30     aa:bb:cc:00:00:09   port 7
```

For each incoming frame the switch:

1. Determines the VLAN. On an **access port** it's the port's VLAN. On a **trunk** it's the tag, or the **native VLAN** if the frame is untagged.
2. Looks up the destination MAC **only in that VLAN's table**, and forwards only to member ports of that VLAN.
3. Floods broadcasts (ARP, DHCP Discover) **only within that VLAN**.

Steps 2 and 3 are the ordinary learning, forwarding and flooding rules of [[ethernet-switching-and-mac-tables_en|IV.B.06 Ethernet Switching]], applied to one VLAN at a time.

A VLAN therefore behaves like a **separate switch sharing the same hardware**. It can stretch across many switches, as long as the trunks between them carry its ID. **Different VLANs never see each other at Layer 2, on any switch.** They meet only at a router, often an SVI on a Layer 3 switch (see [[vlans-and-inter-vlan-routing_en#3. Routing between VLANs: L3 switches and SVIs|IV.F.01 VLANs and Inter-VLAN Routing, section 3]]).

| Communication | Path | Firewall involved? |
|---|---|---|
| Same VLAN, same subnet | Directly through the switches | ❌ No |
| Different VLANs | Through the router (gateway) | ✅ Possibly |

## 3. Direct traffic needs the same VLAN and the same subnet

**Direct communication needs two conditions at once:**

| Layer | Condition | Who decides |
|---|---|---|
| L3 (IP) | Both IPs are in the same subnet | The host: "on-link → no gateway, send directly" (see [[multi-homed-route-selection_en#2. Longest prefix match\|IV.B.04 Route Selection, section 2]]) |
| L2 (VLAN) | Both ports are in the same VLAN | The switch: "same VLAN → deliver the frame" |

Same subnet but different VLANs means silence: an ARP request never reaches the other host. That was the `arping` failure at the very start of [[vlan3032-case-report_en#5.1 Diagnosis, steps 1 and 2|IV.F.02 the VLAN 3032 case]].

## 4. Each port carries the VLAN its own way

**"Same VLAN" doesn't mean "same tag on every cable".** What two hosts share is VLAN **membership**. Each port carries the VLAN its own way, and the switches add and remove tags:

```mermaid
flowchart LR
    N["node01<br/>network C untagged<br/>VLAN 3032 tagged"] -- "trunk port" --- SW2["Switch 2"]
    SW2 -- "trunk, VLAN 3032 allowed" --- SW1["Switch 1"]
    SW1 -- "access port in VLAN 3032 (untagged)" --- S1["server 1"]
```

*(Illustrative. Server 1's port type was not checked.)*

## 5. Port membership is configured, not discovered

**How does the switch know the VLANs?** It doesn't discover them. **The admin configures each port statically**:

| Port type | Configuration | Incoming frames are assigned to |
|---|---|---|
| Access | "this port is in VLAN 3032" | VLAN 3032 (frames arrive untagged) |
| Trunk | "allowed: 30, 3032; native: 30" | The tag's VLAN, or the native VLAN if untagged |

A trunk with a native VLAN is how one cable can carry one network untagged and another VLAN tagged at the same time, as node01's port does in [[vlan3032-case-report_en#5.3 Isolating the fault, steps 7 to 10|IV.F.02 the case, step 7]].

## 6. How switches learn MAC addresses

What the switch **learns** automatically is MAC addresses, by the rule in [[ethernet-switching-and-mac-tables_en#1. Learning: source MAC to port|IV.B.06 Ethernet Switching, section 1]]. Across two switches and a trunk, the first contact between node01 and server 1 goes like this:

1. node01 doesn't know server 1's MAC, so it sends an ARP broadcast out of `vlan3032`, tagged 3032.
2. Switch 2 floods it to its VLAN 3032 ports, including the uplink, and learns "node01's MAC: VLAN 3032, behind this port".
3. Switch 1 receives it on the trunk, floods it to its VLAN 3032 ports (removing the tag on access ports), and learns node01's MAC behind the uplink.
4. Server 1 replies. The switches now know both MACs, so the reply goes only toward node01.
5. From then on, frames go port-to-port with no flooding.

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

Dynamic mechanisms exist, but in data-center and server networks VLAN membership is almost always static:

- **802.1X** with dynamic VLAN assignment: the switch puts a device into a VLAN after it authenticates.
- **VTP** (Cisco) and **MVRP/GVRP**: these spread VLAN definitions between switches.
