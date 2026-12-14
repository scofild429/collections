---
title: "IV.E.02 DHCP: Exchange, Relay and Scope Selection"
permalink: vlan/dhcp_exchange_relay_and_scopes_en
---

[[dhcp-exchange-relay-and-scopes_zh|IV.E.02 中文版]] · [[networking/site-networks/dhcp/index|IV.E.00 DHCP]] · [[networking/site-networks/vlans/index|IV.F.00 VLAN 3032 Notes]]

`dhcp4: true` is all a client needs, yet it ends up with an address from the right pool of the right server. This note explains who decides a VLAN's subnet, the DORA exchange, how a broadcast finds its server through a relay, how servers pick a scope, and what the client receives. How to troubleshoot a client that gets no answer is in [[vlan-interface-dhcp-troubleshooting_en|IV.F.06 Troubleshooting a VLAN Interface]]; the netplan side is in [[netplan-vlan-interface_en#3. The vlans block|IV.F.05 Netplan VLAN Interface, section 3]]. The basics, the four settings every host needs and static configuration versus DHCP, are in [[host-network-configuration-and-dhcp_en|IV.E.01 Host Network Configuration and DHCP]].

## 1. Who decides the subnet of a VLAN

Neither the VLAN nor DHCP. **The network administrator** decides, and implements it in two places:

| Where | What is configured | Effect |
|---|---|---|
| Router / L3 switch | An interface in VLAN 3032 with e.g. `10.107.32.1/24` | Defines the subnet on the network side, and acts as its gateway |
| DHCP server | A **scope** for `10.107.32.0/24`: pool, reservations, options (gateway, DNS, domain, lease time) | Hands out addresses from that subnet |

## 2. The DORA exchange

| Message | From → to | Meaning |
|---|---|---|
| **D**ISCOVER | client `0.0.0.0:68` → `255.255.255.255:67` | "Is there a DHCP server? I need an address" |
| **O**FFER | server → client | "You can have `10.107.32.y`, mask, gateway, DNS, lease time" |
| **R**EQUEST | client → broadcast | "I take the offer from server X" (other servers withdraw theirs) |
| **A**CK | server → client | "Confirmed, the lease starts now" |
| Renew at T1 (50 % of lease) | client → server, **unicast** | Extend the lease directly |
| Rebind at T2 (87.5 %) | client → broadcast | The server didn't answer the renewal; ask anyone |

## 3. Renewals do not prove that new clients are served

A host that keeps its lease does **not** prove new clients are answered. A client *renews* by unicast straight to the server's IP (at T1, half the lease time). A brand-new client uses the broadcast/relay path instead. So a broken relay can go unnoticed for a long time.

## 4. How a client reaches the right server and pool

**How does `dhcp4: true` find the right server and pool, with nothing configured?** The client can't name a server: it has no IP and knows nothing about the network yet. It **broadcasts into the VLAN of the interface it asks on**, and the network decides:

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

*(⚠️ In the VLAN 3032 case the relay is inferred, not seen: the central server is probably not inside VLAN 3032.)*

| Case | How the server learns which subnet the request is for |
|---|---|
| **A. Server inside the VLAN** | It hears the broadcast directly and knows which of its interfaces received it |
| **B. Relay ("ip helper")** on the VLAN's gateway | The relay forwards the broadcast as unicast to the central server and writes its own address in that VLAN into the **`giaddr`** field. The server picks the scope that contains `giaddr` |

So: **which server answers** is decided by the network (who is in the VLAN, where the relay forwards). **Which pool is used** is decided by the server (scope matching). The client decides only **which interface to ask on**. That choice is the link between your config and the right pool. It's like asking a question out loud in a room: you only need to be in the right room.

## 5. Several servers, scopes and pools

| Situation | How it works |
|---|---|
| One server, many scopes (most common) | One scope per VLAN/subnet; `giaddr` or the receiving interface picks it |
| One scope, several rules | Order: **reservation** (MAC/client-ID → fixed IP) → **client classes** (e.g. by vendor ID) → next free IP from the **pool** |
| Failover / HA pair (Kea HA, ISC failover, Windows failover) | Two servers share one lease database: either may answer, no duplicates |
| Split scope (e.g. 80/20) | Each server hands out a different part of the range |
| Relay with several targets | The relay forwards each request to two servers (combined with one of the above) |
| Rogue or uncoordinated server ⚠️ | Clients get random wrong settings. **DHCP snooping** on switches allows server replies only from trusted ports |

One machine often runs both DNS and DHCP (Windows Server with both roles, Infoblox, dnsmasq, Kea, …).

## 6. Reservations

A reservation binds a MAC (or client ID) to a fixed IP inside a scope. Some scopes, common in storage networks, answer **only** reserved clients. Syntax, for reference:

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

`dhcp-identifier: mac` in netplan makes the client send its MAC as client ID, so MAC-based reservations match (see [[netplan-vlan-interface_en#3. The vlans block|IV.F.05 Netplan, section 3]]).

## 7. What the client knows and what it receives

**Your summary, confirmed:** the client never needs to know the subnet or the pool. Both are configured only on the DHCP server. The client receives everything in the answer: address, `Subnet-Mask`, `Default-Gateway`, DNS, lease time.

**Seeing what your client received:**

```bash
sudo cat /run/systemd/netif/leases/*          # ADDRESS=, NETMASK=, SERVER_ADDRESS=, ROUTER=, DNS=
sudo tcpdump -i vlan3032 -n -v port 67 or port 68
#   Server-ID → who answered;  giaddr / relay → came through a relay;  Your-IP → the offered address
```
