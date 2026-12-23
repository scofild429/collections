---
title: "IV-D-02 DHCP Relay and Scope"
permalink: vlan/dhcp_exchange_relay_and_scopes_en
---

[[dhcp-exchange-relay-and-scopes_zh|IV-D-02 中文版]] · [[networking/dhcp/index|IV-D DHCP]] · [[networking/vlans/index|IV-E VLAN 3032 Notes]]

On the computer, the single line `dhcp4: true` is all you need, yet the computer ends up with an address from the right range on the right DHCP server. How does it know?

This page explains who decides a VLAN's subnet, the four-step DORA conversation, how a broadcast finds its server through a relay, how servers pick the right range (**scope**) and what the computer receives. How to troubleshoot a computer that gets no answer is in [[vlan-interface-dhcp-troubleshooting_en|IV-E-05 Troubleshooting a VLAN Interface]]; the netplan side is in [[netplan-vlan-interface_en#3. The vlans block|IV-E-04 Netplan VLAN Interface, section 3]]. The basics (the four settings every computer needs, and typing them in versus DHCP) are in [[host-network-configuration-and-dhcp_en|IV-D-01 Host Network Configuration and DHCP]].

## 1. Who decides the subnet of a VLAN

Neither the VLAN nor DHCP. **The network admin** decides, and sets it up in two places:

| Where | What is configured | Effect |
|---|---|---|
| Router / routing switch (L3) | A connection in VLAN 3032 with, for example, `10.107.32.1/24` | Sets the subnet on the network side, and works as its gateway |
| DHCP server | A **scope** for `10.107.32.0/24`: the range to hand out (pool), reservations, options (gateway, DNS, domain, lease time) | Hands out addresses from that subnet |

## 2. The DORA exchange

| Message | From → to | Meaning |
|---|---|---|
| **D**ISCOVER | computer `0.0.0.0:68` → `255.255.255.255:67` | "Is there a DHCP server? I need an address" |
| **O**FFER | server → computer | "You can have `10.107.32.y`, mask, gateway, DNS, lease time" |
| **R**EQUEST | computer → everyone (broadcast) | "I'll take the offer from server X" (other servers withdraw theirs) |
| **A**CK | server → computer | "Confirmed, the lease starts now" |
| Renew at T1 (50 % of lease) | computer → server, **directly** (unicast) | Extend the lease |
| Rebind at T2 (87.5 %) | computer → everyone (broadcast) | The server didn't answer the renewal, so ask anyone |

## 3. Renewals do not prove that new clients are served

A computer that keeps its lease does **not** prove newcomers get answers. A computer *renews* by writing straight to the server's IP address (at T1, half the lease time). A brand-new computer has to use the broadcast and relay route instead. So a broken relay can go unnoticed for a long time.

## 4. How a client reaches the right server and pool

**How does `dhcp4: true` find the right server and range, when nothing else is set up?** The computer can't name a server: it has no IP address and knows nothing about the network yet. It **broadcasts into the VLAN of the connection it asks on**, and the network decides:

```mermaid
sequenceDiagram
    participant N as node01 (vlan3032)
    participant R as Gateway A (DHCP relay)
    participant D as Central DNS/DHCP server
    N->>R: DISCOVER, broadcast in VLAN 3032
    R->>D: relayed as unicast, giaddr = relay IP in VLAN 3032
    Note over D: giaddr is in 10.107.32.0/24, so use that scope
    D->>R: OFFER from the 10.107.32.x scope
    R->>N: OFFER
    N->>R: REQUEST, broadcast
    R->>D: relayed
    D->>R: ACK
    R->>N: ACK, address configured on vlan3032
```

*(⚠️ In the VLAN 3032 case the relay is a deduction, not something seen: the central server is probably not inside VLAN 3032.)*

| Case | How the server learns which subnet the request is for |
|---|---|
| **A. Server inside the VLAN** | It hears the broadcast directly and knows which of its connections it came in on |
| **B. Relay ("ip helper")** on the VLAN's gateway | The relay passes the broadcast on as a direct message to the central server and writes its own address in that VLAN into the **`giaddr`** field. The server picks the scope that contains `giaddr` |

So: **which server answers** is decided by the network (who is in the VLAN, where the relay sends things). **Which range is used** is decided by the server (by matching the scope). The computer only decides **which connection to ask on**. That choice is the link between your settings and the right range. It's like asking a question out loud in a room: you only need to be in the right room.

## 5. Several servers, scopes and pools

| Situation | How it works |
|---|---|
| One server, many scopes (most common) | One scope per VLAN/subnet; `giaddr` or the connection the request came in on picks it |
| One scope, several rules | In this order: **reservation** (MAC/client ID → fixed IP) → **client classes** (for example by manufacturer ID) → next free IP from the **pool** |
| Backup pair (Kea HA, ISC failover, Windows failover) | Two servers share one lease list: either may answer, with no duplicates |
| Split scope (for example 80/20) | Each server hands out a different part of the range |
| Relay with several targets | The relay sends each request to two servers (together with one of the above) |
| Rogue or uncoordinated server ⚠️ | Computers randomly get wrong settings. **DHCP snooping** on switches only lets server replies in from trusted ports |

One machine often runs both DNS and DHCP (Windows Server with both roles, Infoblox, dnsmasq, Kea, …).

## 6. Reservations

A **reservation** ties a MAC address (or client ID) to a fixed IP address inside a scope, like a reserved parking space. Some scopes, often in storage networks, answer **only** reserved computers. The syntax, for reference:

```text
# ISC dhcpd (/etc/dhcp/dhcpd.conf)
host node01-ceph {
  hardware ethernet 7c:c2:55:42:72:98;
  fixed-address 10.107.32.<free>;
}
```

```json
// Kea (inside the 10.107.32.0 subnet of kea-dhcp4.conf)
"reservations": [
  { "hw-address": "7c:c2:55:42:72:98", "ip-address": "10.107.32.<free>", "hostname": "node01" }
]
```

`dhcp-identifier: mac` in netplan makes the computer send its MAC as its client ID, so reservations based on MAC addresses match (see [[netplan-vlan-interface_en#3. The vlans block|IV-E-04 Netplan, section 3]]).

## 7. What the client knows and what it receives

**In short:** the computer never needs to know the subnet or the range. Both are set up only on the DHCP server. The computer gets everything in the answer: address, `Subnet-Mask`, `Default-Gateway`, DNS, lease time.

**To see what your computer received:**

```bash
sudo cat /run/systemd/netif/leases/*          # ADDRESS=, NETMASK=, SERVER_ADDRESS=, ROUTER=, DNS=
sudo tcpdump -i vlan3032 -n -v port 67 or port 68
#   Server-ID → who answered;  giaddr / relay → came through a relay;  Your-IP → the offered address
```
