---
title: "VI-B-02 TLS 证书实践"
unlisted: true
permalink: notes/linux_handbook/linux_tls_certificates_in_practice_zh
---

[[linux-tls-certificates-in-practice_en|VI-B-02 English]] · [[security/tls/index|VI-B TLS]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

**TLS 证书** 让浏览器能显示那把小锁：它证明一个网站确实是它自称的那个网站，并让连接可以加密。

这一篇汇总在 Linux 机器上获取、生成、信任和查看证书的命令：公开网站用 Let's Encrypt；在自己电脑上测试时用自签名证书或 `mkcert`；把一个证书颁发机构（CA）加进系统信任的名单；以及读懂一张证书。证书、证书链和 TLS 握手怎样工作，见 [[pki-and-x509-certificates_zh|VI-A-04 PKI 与 X.509 证书]] 和 [[tls-handshake-and-verification_zh|VI-B-01 TLS 握手与验证]]。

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

你需要：`example.com` 的公共 DNS 指向这台服务器，并且从互联网能访问到 80 端口。

不用 Nginx 插件时：

| 命令 | 怎样工作 |
|---|---|
| `certbot certonly --webroot -w /var/www/html -d example.com` | 和正在运行的 Web 服务器一起工作 |
| `certbot certonly --standalone -d example.com` | Certbot 在 80 端口运行自己的服务器，所以签发或续期证书时得先停掉 Nginx |

用 `certonly` 时，Web 服务器要你自己设置，每次续期后也要自己重新加载它。和它配合的 Nginx 站点见 [[django-deployment-uwsgi-nginx_zh#5. Nginx 站点|V-E-01 Django 部署 §5]]。

## 2. 本地开发：自签名证书

浏览器要求证书里有一个和服务器名字匹配的**主题备用名称**（Subject Alternative Name，SAN）；只有旧的 CN 字段是不够的。

```bash
(umask 077; openssl req -x509 -newkey rsa:2048 -noenc -sha256 -days 365 \
  -keyout key.pem -out cert.pem -subj "/CN=example.test" \
  -addext "subjectAltName=DNS:example.test" \
  -addext "basicConstraints=critical,CA:FALSE")
```

- `umask 077` 让 `key.pem` 只有你能读。`-noenc`（OpenSSL 3；旧版本是 `-nodes`）让私钥不带口令。
- 更省事的办法：[`mkcert`](https://github.com/FiloSottile/mkcert) 会创建一个你自己的本地 CA，信任它，再签发证书：先 `mkcert -install`，再 `mkcert example.test localhost 127.0.0.1`。
- 服务器自己的证书（叶子证书）不能当 CA 用。要有自己的 CA，就另外生成一把 CA 私钥和一张 CA 证书（`CA:TRUE`），再用它签发服务器证书。参见 [openssl-req](https://docs.openssl.org/master/man1/openssl-req/)。

## 3. 在系统范围信任 CA 证书

```bash
# Ubuntu/Debian：PEM 格式，文件名必须以 .crt 结尾
sudo cp my-root-ca.crt /usr/local/share/ca-certificates/
sudo update-ca-certificates

# Rocky Linux
sudo cp my-root-ca.crt /etc/pki/ca-trust/source/anchors/
sudo update-ca-trust
```

Firefox、Java 和 Python 的 `certifi` 各有**自己的**受信任 CA 名单，和系统的分开。Rocky Linux 10 上这些文件放在哪里，以及安全加入私有根证书的规则，见[[pki-and-x509-certificates_zh#7. 信任库与 CA 服务器|VI-A-04 PKI 与 X.509 证书第 7 节]]。

## 4. 检查证书

```bash
openssl x509 -in cert.pem -noout -subject -issuer -dates -ext subjectAltName
openssl s_client -connect example.com:443 -servername example.com </dev/null | openssl x509 -noout -dates
```

更多查看证书内容的命令，比如显示全部、指纹，以及证书包里的每一张证书，见[[pki-and-x509-certificates_zh#10. 用 OpenSSL 检查证书|VI-A-04 PKI 与 X.509 证书第 10 节]]。怎样开启验证、正确地测试服务器的证书链和名字，见[[tls-handshake-and-verification_zh#5. 测试 TLS 端点|VI-B-01 TLS 握手与证书验证第 5 节]]。
