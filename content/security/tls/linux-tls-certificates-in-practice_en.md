---
title: "VI-B-02 TLS in Practice"
permalink: notes/linux_handbook/linux_tls_certificates_in_practice_en
---

[[linux-tls-certificates-in-practice_zh|VI-B-02 中文版]] · [[security/tls/index|VI-B TLS]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

A **TLS certificate** is what lets a browser show the padlock: it proves a website is who it says it is and lets the connection be encrypted.

This page has the commands for getting, making, trusting and inspecting certificates on a Linux machine: Let's Encrypt for a public site, a self-signed certificate or `mkcert` for testing on your own computer, adding a certificate authority (CA) to the system's list of trusted ones, and reading a certificate. How certificates, chains and the TLS handshake work is explained in [[pki-and-x509-certificates_en|VI-A-04 PKI and X.509 Certificates]] and [[tls-handshake-and-verification_en|VI-B-01 TLS Handshake and Verification]].

```mermaid
flowchart TD
  Q{"Who must trust the certificate?"} -->|"anyone on the internet"| LE["§1 Let's Encrypt with Certbot"]
  Q -->|"only my machines, for development"| SS["§2 self-signed or mkcert"]
  SS --> TR["§3 trust the CA system-wide"]
  LE --> IN["§4 inspect"]
  TR --> IN
```

## 1. Public site: Let's Encrypt with Certbot

```bash
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d example.com       # get the certificate AND configure Nginx
sudo certbot renew --dry-run              # test automatic renewal (systemd timer certbot.timer)
```

You need: public DNS for `example.com` pointing to this server, and port 80 reachable from the internet.

Without the Nginx plugin:

| Command | Works how |
|---|---|
| `certbot certonly --webroot -w /var/www/html -d example.com` | Works alongside a running web server |
| `certbot certonly --standalone -d example.com` | Certbot runs its own server on port 80, so Nginx must be stopped while the certificate is issued or renewed |

With `certonly`, you set up the web server yourself and reload it after each renewal. The Nginx site this is used with is in [[django-deployment-uwsgi-nginx_en#5. Nginx site|V-E-01 Django Deployment §5]].

## 2. Local development: self-signed certificate

Browsers need a **Subject Alternative Name** (SAN) that matches the server's name; the older CN field on its own is ignored.

```bash
(umask 077; openssl req -x509 -newkey rsa:2048 -noenc -sha256 -days 365 \
  -keyout key.pem -out cert.pem -subj "/CN=example.test" \
  -addext "subjectAltName=DNS:example.test" \
  -addext "basicConstraints=critical,CA:FALSE")
```

- `umask 077` keeps `key.pem` private. `-noenc` (OpenSSL 3; older versions: `-nodes`) leaves the key without a passphrase.
- Easier: [`mkcert`](https://github.com/FiloSottile/mkcert) creates your own local CA, trusts it, and issues certificates: `mkcert -install` then `mkcert example.test localhost 127.0.0.1`.
- A server's own certificate (a leaf) can't act as a CA. For your own CA, create a separate CA key and certificate (`CA:TRUE`), then sign server certificates with it. See [openssl-req](https://docs.openssl.org/master/man1/openssl-req/).

## 3. Trust a CA certificate system-wide

```bash
# Ubuntu/Debian: PEM format, file name must end in .crt
sudo cp my-root-ca.crt /usr/local/share/ca-certificates/
sudo update-ca-certificates

# Rocky Linux
sudo cp my-root-ca.crt /etc/pki/ca-trust/source/anchors/
sudo update-ca-trust
```

Firefox, Java, and Python's `certifi` keep **their own** lists of trusted CAs, separate from the system's. Where the files live on Rocky Linux 10, and the rules for adding a private root safely, are in [[pki-and-x509-certificates_en#7. Trust store versus CA server|VI-A-04 PKI and X.509 Certificates, section 7]].

## 4. Inspect certificates

```bash
openssl x509 -in cert.pem -noout -subject -issuer -dates -ext subjectAltName
openssl s_client -connect example.com:443 -servername example.com </dev/null | openssl x509 -noout -dates
```

More commands for looking inside, such as showing everything, fingerprints and every certificate in a bundle, are in [[pki-and-x509-certificates_en#10. Inspecting certificates with OpenSSL|VI-A-04 PKI and X.509 Certificates, section 10]]. Testing a server's certificate chain and name properly, with checking switched on, is in [[tls-handshake-and-verification_en#5. Testing a TLS endpoint|VI-B-01 TLS Handshake and Verification, section 5]].
