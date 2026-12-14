---
title: "VI.B.02 TLS Certificates in Practice"
permalink: notes/linux_handbook/linux_tls_certificates_in_practice_en
---

[[linux-tls-certificates-in-practice_zh|VI.B.02 中文版]] · [[security/cryptography/tls/index|VI.B.00 TLS]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

The commands for getting, making, trusting and inspecting TLS certificates on a Linux host: Let's Encrypt for a public site, a self-signed certificate or `mkcert` for local development, adding a CA to the system trust store, and reading a certificate. How certificates, chains and the TLS handshake work is explained in [[pki-and-x509-certificates_en|VI.A.04 PKI and X.509 Certificates]] and [[tls-handshake-and-verification_en|VI.B.01 TLS Handshake and Verification]].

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

Requirements: public DNS for `example.com` points to this server, and port 80 is reachable from the internet.

Without the Nginx plugin:

| Command | Works how |
|---|---|
| `certbot certonly --webroot -w /var/www/html -d example.com` | Next to a running web server |
| `certbot certonly --standalone -d example.com` | Certbot runs its own server on port 80, so Nginx must be stopped during issuance and renewal |

With `certonly`, you configure the web server and reload it after each renewal yourself. The Nginx site this is used with is in [[django-deployment-uwsgi-nginx_en#5. Nginx site|V.E.01 Django Deployment §5]].

## 2. Local development: self-signed certificate

Browsers require a **Subject Alternative Name** (SAN) matching the hostname; the CN alone is ignored.

```bash
(umask 077; openssl req -x509 -newkey rsa:2048 -noenc -sha256 -days 365 \
  -keyout key.pem -out cert.pem -subj "/CN=example.test" \
  -addext "subjectAltName=DNS:example.test" \
  -addext "basicConstraints=critical,CA:FALSE")
```

- `umask 077` keeps `key.pem` private. `-noenc` (OpenSSL 3; older: `-nodes`) leaves the key without a passphrase.
- Simpler: [`mkcert`](https://github.com/FiloSottile/mkcert) creates a local CA, trusts it, and issues certificates: `mkcert -install` then `mkcert example.test localhost 127.0.0.1`.
- A leaf certificate is not a CA. For your own CA, create a separate CA key and certificate (`CA:TRUE`), then sign server certificates with it. See [openssl-req](https://docs.openssl.org/master/man1/openssl-req/).

## 3. Trust a CA certificate system-wide

```bash
# Ubuntu/Debian: PEM format, file name must end in .crt
sudo cp my-root-ca.crt /usr/local/share/ca-certificates/
sudo update-ca-certificates

# Fedora/RHEL
sudo cp my-root-ca.crt /etc/pki/ca-trust/source/anchors/
sudo update-ca-trust
```

Firefox, Java, and Python's `certifi` keep **their own** trust stores. Where the files live on Rocky Linux 10, and the rules for adding a private root safely, are in [[pki-and-x509-certificates_en#7. Trust store versus CA server|VI.A.04 PKI and X.509 Certificates, section 7]].

## 4. Inspect certificates

```bash
openssl x509 -in cert.pem -noout -subject -issuer -dates -ext subjectAltName
openssl s_client -connect example.com:443 -servername example.com </dev/null | openssl x509 -noout -dates
```

More inspection commands, such as a full dump, fingerprints and every certificate in a bundle, are in [[pki-and-x509-certificates_en#10. Inspecting certificates with OpenSSL|VI.A.04 PKI and X.509 Certificates, section 10]]. Testing a server's chain and host name properly, with verification switched on, is in [[tls-handshake-and-verification_en#5. Testing a TLS endpoint|VI.B.01 TLS Handshake and Verification, section 5]].
