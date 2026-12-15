---
title: "IV-I-02 Ubuntu DNS Resolver"
permalink: notes/linux_handbook/ubuntu_dns_resolver_configuration_en
---

[[ubuntu-dns-resolver-configuration_zh|IV-I-02 中文版]] · [[networking/dns/index|IV-I DNS]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

<!-- Merged from Linux_DNS_Resolution.org (Org ID C28DE385-19F7-4B66-AB36-7A12DD2CF6DA). -->

This page goes through how Ubuntu turns names into addresses, one file at a time. It covers the path a lookup takes through NSS, mDNS and systemd-resolved, what each settings file does, how to check and troubleshoot it, and how to change DNS servers so the change sticks. What DNS is and where it fits next to routing is explained in [[dns-and-name-resolution_en|IV-I-01 DNS and Name Resolution]]; routes, gateways and NAT are mapped in [[network-overview_en|IV-A-01 Networking Overview]].

## 1. How a lookup works

```mermaid
flowchart LR
  APP["Application<br/>getaddrinfo()"] --> NSS["glibc NSS<br/>reads 'hosts:' in /etc/nsswitch.conf"]
  NSS -->|"files"| H["/etc/hosts"]
  NSS -->|"mdns4_minimal"| M["*.local names via Avahi (mDNS)"]
  NSS -->|"dns"| R["/etc/resolv.conf → 127.0.0.53<br/>(systemd-resolved stub)"]
  R --> UP["Upstream DNS servers<br/>(per interface / VPN)"]
```

1. Programs that use the system's lookup function (`getaddrinfo()`) follow the `hosts:` line in `/etc/nsswitch.conf`, trying each source from left to right.
2. Each source either answers, says *not found* or is *unavailable*. By default the lookup **stops once it gets an answer** and **carries on** otherwise.
3. A rule in square brackets changes that: `[NOTFOUND=return]` stops if the source before it said "not found".

Ubuntu's default line:

```conf
hosts: files mdns4_minimal [NOTFOUND=return] dns
```

That is: check `/etc/hosts`; then mDNS (lookup on the local network) for `.local` names, and stop there if mDNS says the `.local` name doesn't exist; then DNS. See [nsswitch.conf(5)](https://man7.org/linux/man-pages/man5/nsswitch.conf.5.html).

## 2. Configuration files

| File | Role |
|---|---|
| `/etc/nsswitch.conf` | The `hosts:` line = which sources, in which order |
| `/etc/hosts` | A fixed list of names and addresses: `IP canonical_name [aliases…]`. Good for local overrides and labs. Programs with their own lookup may ignore it, so it's not a reliable way to block websites. |
| `/etc/resolv.conf` | DNS servers, search domains, options. On Ubuntu it's a shortcut (symlink) to `/run/systemd/resolve/stub-resolv.conf`, which points at `127.0.0.53`. **It's written automatically: don't edit it.** |
| `/etc/networks` | An old table of network names; it doesn't set anything. |

## 3. systemd-resolved

- `127.0.0.53` is resolved's local helper (a **stub** resolver) on the machine itself. `resolvectl status` lists the real DNS servers behind it.
- resolved sends each question to the right connection's DNS servers based on the domain name. That's how names that only exist inside a VPN work.
- It also answers from `/etc/hosts` itself.
- If `/etc/resolv.conf` points to `/run/systemd/resolve/resolv.conf` instead, programs skip the helper and talk to the real servers directly.
- `.local` is reserved for mDNS; use `example.com` or your real domain when testing DNS.

See [systemd-resolved(8)](https://www.man7.org/linux/man-pages/man8/systemd-resolved.service.8.html).

## 4. Inspect and troubleshoot

```bash
grep '^hosts:' /etc/nsswitch.conf
readlink -f /etc/resolv.conf
resolvectl status                        # upstream DNS per interface

getent ahosts example.com                # the full system path (NSS): what apps see
resolvectl query example.com             # through systemd-resolved
dig example.com                          # raw DNS query to the configured server
dig @1.1.1.1 example.com                 # ask a public server directly (bypasses local/VPN DNS)
sudo resolvectl flush-caches             # clear resolved's cache
```

| Tool | Path it tests |
|---|---|
| `getent ahosts` | The full NSS path, including `/etc/hosts` and mDNS: what programs see |
| `resolvectl query` | systemd-resolved only |
| `dig` | DNS only: skips `/etc/hosts` and mDNS |

- So `getent` and `dig` can both be right and still disagree. Browsers using DNS-over-HTTPS skip the system's lookup completely.
- A public server like `1.1.1.1` can't look up private names that only exist inside a VPN.
- `dig` comes from the `bind9-dnsutils` package.

## 5. Change DNS servers permanently

Change the setting in the network manager, not in `/etc/resolv.conf` (which gets overwritten). With NetworkManager (Ubuntu desktop):

```bash
nmcli connection show                                       # find the connection name
nmcli connection modify "CONNECTION" ipv4.dns "1.1.1.1 9.9.9.9" ipv4.ignore-auto-dns yes
nmcli connection up "CONNECTION"
```

On servers, set `nameservers:` in the Netplan settings file (YAML) and run `sudo netplan apply`.
