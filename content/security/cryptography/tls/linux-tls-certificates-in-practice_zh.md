---
title: "VI.B.02 TLS 证书实践"
unlisted: true
permalink: notes/linux_handbook/linux_tls_certificates_in_practice_zh
---

[[linux-tls-certificates-in-practice_en|VI.B.02 English]] · [[security/cryptography/tls/index|VI.B.00 TLS]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

本篇汇总在 Linux 主机上获取、制作、信任和查看 TLS 证书的命令：公开站点用 Let's Encrypt，本地开发用自签名证书或 `mkcert`，把 CA 加入系统信任库，以及读取证书内容。证书、证书链和 TLS 握手的原理见 [[pki-and-x509-certificates_zh|VI.A.04 PKI 与 X.509 证书]] 和 [[tls-handshake-and-verification_zh|VI.B.01 TLS 握手与验证]]。

```mermaid
flowchart TD
  Q{"谁需要信任这张证书？"} -->|"互联网上的任何人"| LE["第 1 节：用 Certbot 申请 Let's Encrypt"]
  Q -->|"只有我自己的机器，用于开发"| SS["第 2 节：自签名或 mkcert"]
  SS --> TR["第 3 节：在系统范围信任 CA"]
  LE --> IN["第 4 节：检查"]
  TR --> IN
```

## 1. 公开站点：用 Certbot 申请 Let's Encrypt 证书

```bash
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d example.com       # 获取证书并配置 Nginx
sudo certbot renew --dry-run              # 测试自动续期（systemd 定时器 certbot.timer）
```

前提：`example.com` 的公共 DNS 指向这台服务器，并且 80 端口可以从互联网访问。

不使用 Nginx 插件时：

| 命令 | 工作方式 |
|---|---|
| `certbot certonly --webroot -w /var/www/html -d example.com` | 与正在运行的 Web 服务器并存 |
| `certbot certonly --standalone -d example.com` | Certbot 在 80 端口运行自己的服务器，所以签发和续期时必须停止 Nginx |

使用 `certonly` 时，要自己配置 Web 服务器，并在每次续期后重新加载它。配合使用的 Nginx 站点见 [[django-deployment-uwsgi-nginx_zh#5. Nginx 站点|V.E.01 Django 部署 §5]]。

## 2. 本地开发：自签名证书

浏览器要求证书中有与主机名匹配的**主题备用名称**（SAN）；只有 CN 会被忽略。

```bash
(umask 077; openssl req -x509 -newkey rsa:2048 -noenc -sha256 -days 365 \
  -keyout key.pem -out cert.pem -subj "/CN=example.test" \
  -addext "subjectAltName=DNS:example.test" \
  -addext "basicConstraints=critical,CA:FALSE")
```

- `umask 077` 保证 `key.pem` 不被他人读取。`-noenc`（OpenSSL 3；旧版为 `-nodes`）使私钥不设口令。
- 更简单的做法：[`mkcert`](https://github.com/FiloSottile/mkcert) 会创建本地 CA、信任它并签发证书：先 `mkcert -install`，再 `mkcert example.test localhost 127.0.0.1`。
- 叶子证书不是 CA。要建立自己的 CA，需另外创建 CA 私钥和证书（`CA:TRUE`），再用它签发服务器证书。参见 [openssl-req](https://docs.openssl.org/master/man1/openssl-req/)。

## 3. 在系统范围信任 CA 证书

```bash
# Ubuntu/Debian：PEM 格式，文件名必须以 .crt 结尾
sudo cp my-root-ca.crt /usr/local/share/ca-certificates/
sudo update-ca-certificates

# Fedora/RHEL
sudo cp my-root-ca.crt /etc/pki/ca-trust/source/anchors/
sudo update-ca-trust
```

Firefox、Java 和 Python 的 `certifi` 使用**各自的**信任库。Rocky Linux 10 上相关文件的位置，以及安全添加私有根证书的规则，见[[pki-and-x509-certificates_zh#7. 信任库与 CA 服务器|VI.A.04 PKI 与 X.509 证书第 7 节]]。

## 4. 检查证书

```bash
openssl x509 -in cert.pem -noout -subject -issuer -dates -ext subjectAltName
openssl s_client -connect example.com:443 -servername example.com </dev/null | openssl x509 -noout -dates
```

更多检查命令，例如完整输出、指纹以及证书包中的每一张证书，见[[pki-and-x509-certificates_zh#10. 用 OpenSSL 检查证书|VI.A.04 PKI 与 X.509 证书第 10 节]]。开启验证、正确测试服务器的证书链和主机名，见[[tls-handshake-and-verification_zh#5. 测试 TLS 端点|VI.B.01 TLS 握手与证书验证第 5 节]]。
