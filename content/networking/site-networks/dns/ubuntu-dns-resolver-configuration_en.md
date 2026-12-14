---
title: "IV.H.02 DNS Resolver Configuration on Ubuntu"
permalink: notes/linux_handbook/ubuntu_dns_resolver_configuration_en
---

[[ubuntu-dns-resolver-configuration_zh|IV.H.02 中文版]] · [[networking/site-networks/dns/index|IV.H.00 DNS]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

<!-- Merged from Linux_DNS_Resolution.org (Org ID C28DE385-19F7-4B66-AB36-7A12DD2CF6DA). -->

The file-by-file reference for name resolution on Ubuntu: the lookup path through NSS, mDNS and systemd-resolved, what each configuration file does, how to inspect and troubleshoot it, and how to change DNS servers permanently. What DNS is and where it fits next to routing is explained in [[dns-and-name-resolution_en|IV.H.01 DNS and Name Resolution]]; routes, gateways and NAT are mapped in [[network-overview_en|IV.B.01 Networking Overview]].

## 1. How a lookup works

```mermaid
flowchart LR
  APP["Application<br/>getaddrinfo()"] --> NSS["glibc NSS<br/>reads 'hosts:' in /etc/nsswitch.conf"]
  NSS -->|"files"| H["/etc/hosts"]
  NSS -->|"mdns4_minimal"| M["*.local names via Avahi (mDNS)"]
  NSS -->|"dns"| R["/etc/resolv.conf → 127.0.0.53<br/>(systemd-resolved stub)"]
  R --> UP["Upstream DNS servers<br/>(per interface / VPN)"]
```

1. Applications using the system resolver (`getaddrinfo()`) follow the `hosts:` line in `/etc/nsswitch.conf`, trying sources from left to right.
2. A source either answers, says *not found*, or is *unavailable*. By default lookup **stops on success** and **continues** otherwise.
3. A bracketed action overrides that: `[NOTFOUND=return]` stops if the previous source said "not found".

Ubuntu's default line:

```conf
hosts: files mdns4_minimal [NOTFOUND=return] dns
```

That is: check `/etc/hosts`; then mDNS for `.local` names (and stop there if mDNS says the `.local` name doesn't exist); then DNS. See [nsswitch.conf(5)](https://man7.org/linux/man-pages/man5/nsswitch.conf.5.html).

## 2. Configuration files

| File | Role |
|---|---|
| `/etc/nsswitch.conf` | `hosts:` line = which sources, in which order |
| `/etc/hosts` | Static name → address map: `IP canonical_name [aliases…]`. Good for local overrides and labs. Applications with their own resolver may ignore it, so it is not a reliable website blocker. |
| `/etc/resolv.conf` | DNS servers, search domains, options. On Ubuntu a symlink to `/run/systemd/resolve/stub-resolv.conf` pointing at `127.0.0.53`. **Generated: don't edit it.** |
| `/etc/networks` | Legacy network-name table; configures nothing. |

## 3. systemd-resolved

- `127.0.0.53` is resolved's local **stub** resolver. The real upstream servers are listed by `resolvectl status`.
- resolved routes each query to the right interface's DNS servers by domain, which is how VPN-only names work.
- It also answers from `/etc/hosts` itself.
- If `/etc/resolv.conf` instead links to `/run/systemd/resolve/resolv.conf`, programs bypass the stub and talk to the upstream servers directly.
- `.local` is reserved for mDNS; use `example.com` or your real domain for DNS tests.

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
| `getent ahosts` | Full NSS path, including `/etc/hosts` and mDNS: what applications see |
| `resolvectl query` | systemd-resolved only |
| `dig` | DNS only: skips `/etc/hosts` and mDNS |

- `getent` and `dig` can therefore legitimately disagree. Browsers using DNS-over-HTTPS bypass the system resolver entirely.
- A public server like `1.1.1.1` can't resolve private, VPN-only names.
- `dig` comes from the `bind9-dnsutils` package.

## 5. Change DNS servers permanently

Configure the network manager, not `/etc/resolv.conf`. With NetworkManager (Ubuntu desktop):

```bash
nmcli connection show                                       # find the connection name
nmcli connection modify "CONNECTION" ipv4.dns "1.1.1.1 9.9.9.9" ipv4.ignore-auto-dns yes
nmcli connection up "CONNECTION"
```

On servers, set `nameservers:` in the Netplan YAML and run `sudo netplan apply`.
