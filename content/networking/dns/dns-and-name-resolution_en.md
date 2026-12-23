---
title: "IV-I-01 DNS Name Resolution"
permalink: network/dns_and_name_resolution_en
---

[[dns-and-name-resolution_zh|IV-I-01 中文版]] · [[networking/dns/index|IV-I DNS]] · [[network-overview_en|IV-A-01 Networking Overview]]

People use names like `google.com`; networks use numbers like `198.51.100.80`. **Name resolution** turns one into the other, and **DNS** is the Internet's phone book for doing it.

This page explains where name lookup fits in, what DNS does and how programs on Linux turn a name into an address, using NSS, `/etc/hosts`, `/etc/resolv.conf` and systemd-resolved. A file-by-file reference, Ubuntu's defaults and how to change DNS servers permanently are in the Linux handbook note [[ubuntu-dns-resolver-configuration_en|IV-I-02 DNS Resolver Configuration on Ubuntu]]. The DNS records an IdM/FreeIPA domain needs are in [[freeipa-dns-records_en|VI-E-02 FreeIPA DNS Records]].

## 1. Name resolution and routing are separate

| Mechanism | Question it answers | Detail |
|---|---|---|
| Name resolution | **Which address?** | This page |
| Routing | **Which connection, and which device next?** | [[routing-tables-and-route-selection_en\|IV-C-01 Routing Tables]] |

They're separate jobs, not always "first one, then the other": a question to a DNS server elsewhere needs routing itself, programs can reuse addresses they remember (a **cache**), and proxies can look names up on your behalf. Routers only work with addresses, never with names.

For a typical direct connection, the program looks up the name, picks an address, then asks the operating system to connect. If every lookup fails, it can't connect by name. Typing the IP address skips the lookup, but things like HTTPS may still need the right name, to check the site's certificate and to tell apart several websites sharing one server.

## 2. What DNS does

DNS (Domain Name System) lets programs find the IP address behind a domain name. A browser opening `google.com` first needs an address to send to, either fresh from DNS or remembered from before:

```text
Domain name → DNS answer → destination IP → send data to the service
```

One name can have several addresses, and the answers can change. DNS doesn't carry the website itself; it only answers "what's the address for this name?".

DNS normally uses port 53 over UDP or TCP. **DNS questions are network traffic too**: if the DNS server is in another subnet, the question goes through the gateway and has to get past firewalls like any other packet. So routing doesn't just "start" once a DNS answer has arrived; the DNS question itself needs it.

## 3. How Linux applications resolve names: NSS and the hosts file

Most Linux programs look names up through the system library (glibc), with a function such as `getaddrinfo()`. For them, the `hosts:` line in `/etc/nsswitch.conf` says where to look, in which order, and what to do when a source has no answer. This is the **Name Service Switch (NSS)**. Here's one possible setup, not the same everywhere:

```conf
hosts: files dns
```

`files` checks `/etc/hosts`, a simple local list of names and addresses; `dns` asks DNS. If the name is found in the hosts file, the lookup normally stops there. Other systems add `resolve`, `myhostname` or mDNS modules (Ubuntu's default `mdns4_minimal` handles `.local` names), and rules in square brackets can change what happens when a source has no answer. See [nsswitch.conf(5)](https://man7.org/linux/man-pages/man5/nsswitch.conf.5.html).

```mermaid
flowchart TD
    APP["Application calls getaddrinfo()"] --> NSS["NSS: hosts line in /etc/nsswitch.conf"]
    NSS -->|"files"| HOSTS["/etc/hosts"]
    NSS -->|"dns"| RES["Resolver configured by /etc/resolv.conf"]
    NSS -->|"resolve"| SR["systemd-resolved"]
    RES --> UP["DNS servers"]
    SR --> UP
    BR["Applications with their own DNS, e.g. DNS-over-HTTPS"] -.->|"bypass NSS"| UP
```

```text
# Example /etc/hosts entry
10.0.0.5 node1
```

Local entries are handy for a small lab but have to be kept up to date by hand. They don't prove a server is genuine or make the connection secure. Programs with their own DNS lookup (for example browsers using DNS-over-HTTPS) may skip NSS and `/etc/hosts` altogether.

## 4. Choosing DNS servers: resolv.conf and search domains

`/etc/resolv.conf` usually lists the DNS servers (`nameserver`), search domains (`search`) and a few options. It's often written by a network manager, or it may point at a small DNS helper running on the machine itself (a **local stub resolver**).

- The classic glibc lookup tries the servers in the order listed, trying again or moving on when one doesn't answer in time; `options rotate` changes that.
- Listing several DNS servers is **not** a reliable "try the internal one first, then the public one if the name is missing" chain. A genuine "doesn't exist" answer normally isn't passed on to the next server.
- `NXDOMAIN` means "that name doesn't exist". A search list can still lead to tries with other versions of the name, so it doesn't always end the whole lookup straight away.
- Search suffixes (`search`) and the `ndots` option affect which names are tried. For example, with `search example.com`, a lookup for `node1` may also try `node1.example.com`. A dot at the end, as in `node1.example.com.`, means "this is the full name, don't add anything".

See [resolv.conf(5)](https://man7.org/linux/man-pages/man5/resolv.conf.5.html).

## 5. systemd-resolved

systemd-resolved is the DNS helper on many modern Linux systems, including Ubuntu. With it:

- Each connection can have its own domains, so questions about private names go to a VPN or internal DNS server.
- `127.0.0.53` is usually its local helper on the machine itself, not a real DNS server out on the network.
- `resolvectl status` shows the real DNS servers each connection uses; don't just overwrite a file it manages.

See [systemd-resolved(8)](https://man7.org/linux/man-pages/man8/systemd-resolved.service.8.html).

## 6. Checking name resolution

```bash
getent ahosts example.com        # System NSS result: what most applications see
dig example.com                  # DNS only; may differ from NSS
resolvectl status                # Only if systemd-resolved is used
resolvectl query example.com     # Lookup through systemd-resolved
```

`getent` and `dig` can both be right and still disagree: `getent ahosts` goes through NSS and may find the name in `/etc/hosts` or mDNS first; `dig` only asks DNS. Where name lookup fits in the overall order for hunting down a fault is in [[linux-network-troubleshooting_en#3. Narrowing down a fault|IV-J-01 Troubleshooting, section 3]].

## 7. Common misconceptions

| Common mistake | What's actually true |
|---|---|
| "DNS, then routing, always in that fixed order" | They're separate; DNS questions need routing too, and programs may use caches or proxies |
| "Connecting by IP means the name doesn't matter" | HTTPS certificate checks and shared web servers may still need the right name |
| "With two DNS servers, names the internal one doesn't know get asked of the public one" | A genuine "doesn't exist" normally ends it; the next server is mainly tried when one doesn't answer |
| "`127.0.0.53` is my DNS server out on the network" | It's systemd-resolved's local helper; `resolvectl status` shows the real servers |
| "What `dig` returns is what programs see" | Programs go through NSS and may find the name in `/etc/hosts` or mDNS first; `getent ahosts` shows what the system sees |
| "An `/etc/hosts` entry makes the connection secure" | Local entries don't prove a server is genuine, and some programs skip them |
