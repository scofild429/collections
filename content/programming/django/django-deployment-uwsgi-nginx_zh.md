---
title: "V-E-01 uWSGI 与 Nginx 部署"
unlisted: true
permalink: notes/linux_handbook/django_deployment_uwsgi_nginx_zh
---

[[django-deployment-uwsgi-nginx_en|V-E-01 English]] · [[programming/django/index|V-E Django 部署]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

Django 是一个用来做网站的 Python 框架。它自带的测试服务器在你自己电脑上用没问题，但不适合真正对外开放的网站。

这一篇讲在 Ubuntu 上正式部署一个 Django 项目。**Nginx** 是一个很快的网页服务器，它直接从硬盘发送那些永远不变的文件（图片、CSS）。其他请求它都转给 **uWSGI**，由 uWSGI 用几个工作进程来运行 Django 代码。**systemd** 是 Ubuntu 的服务管理器，负责让 uWSGI 一直运行着。之后怎么加上 HTTPS，见 [[linux-tls-certificates-in-practice_zh#1. 公开站点：用 Certbot 申请 Let's Encrypt 证书|VI-B-02 TLS 证书 §1]]。参考：[uWSGI Django + Nginx 教程](https://uwsgi-docs.readthedocs.io/en/latest/tutorials/Django_and_nginx.html)。

## 1. 架构

```mermaid
flowchart LR
  B["浏览器"] -->|"HTTP"| N["Nginx"]
  N -->|"/static/、/media/"| D["磁盘上的文件"]
  N -->|"其余请求：<br/>uwsgi 协议"| S["Unix 套接字<br/>/run/uwsgi/project.sock"]
  S --> U["uWSGI 工作进程"] --> DJ["Django"]
```

Nginx 和 uWSGI 通过一个 **Unix 套接字**（Unix socket）通信。它是一种特殊的文件，就像同一台机器上两个程序之间的一条专线电话。下面的例子用这些值：

| 项目 | 值 |
|---|---|
| 应用用户 | `user` |
| Nginx 用户组 | `www-data` |
| 项目目录 | `/srv/project` |
| 虚拟环境 | `/srv/project/.venv` |

## 2. 安装并测试 uWSGI

在项目的虚拟环境里安装。安装时要编译，所以可能需要先装 `build-essential python3-dev`。绝不要用 `sudo pip`，它会装进系统自己的 Python 里，可能把系统弄坏：

```bash
/srv/project/.venv/bin/python -m pip install uwsgi
cd /srv/project
/srv/project/.venv/bin/uwsgi --http 127.0.0.1:8000 --module project.wsgi    # 测试，然后 Ctrl-C
```

## 3. uWSGI 配置

`/etc/uwsgi/project.ini`：

```ini
[uwsgi]
chdir = /srv/project
module = project.wsgi:application
home = /srv/project/.venv
master = true
processes = 2
socket = /run/uwsgi/project.sock
chmod-socket = 660
vacuum = true
die-on-term = true
```

## 4. systemd 服务与套接字权限

`/etc/systemd/system/uwsgi.service`：

```ini
[Unit]
Description=Django application via uWSGI
After=network.target

[Service]
User=user
Group=www-data
WorkingDirectory=/srv/project
RuntimeDirectory=uwsgi
RuntimeDirectoryMode=0750
ExecStart=/srv/project/.venv/bin/uwsgi --ini /etc/uwsgi/project.ini
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

权限是这样配合的：

1. systemd 创建文件夹 `/run/uwsgi`，属于 `user:www-data`（权限 0750）。
2. uWSGI 在里面创建权限为 660 的套接字，所以只有它的属主和 `www-data` 组能用。
3. Nginx 以 `www-data` 身份运行，所以允许它连接。其他人谁也写不了这个套接字。

`die-on-term` 让 uWSGI 在 systemd 要它停下时（发 SIGTERM）真的退出，这正是 systemd 期望的。没有这个设置，uWSGI 会改成重新加载。

## 5. Nginx 站点

`/etc/nginx/sites-available/project`：

```nginx
server {
    listen 80;
    server_name example.com;

    location /static/ { alias /srv/project/static/; }
    location /media/  { alias /srv/project/media/; }
    location / {
        include /etc/nginx/uwsgi_params;
        uwsgi_pass unix:/run/uwsgi/project.sock;
    }
}
```

Nginx 需要有读取 static 和 media 文件夹的权限，还要能进入它们上面的每一级文件夹（执行权限）。不要把私密的上传文件放在公开的 `/media/` 文件夹里，因为谁都能下载它们。

## 6. Django 设置

在项目设置里，设 `DEBUG = False`（这样出错页面不会泄露内部细节），把 `ALLOWED_HOSTS` 设成你网站的名字，设 `STATIC_ROOT = "/srv/project/static"`，并且从环境变量里读取密码和密钥，而不是写在代码里。然后把静态文件复制到位，再运行 Django 自带的上线前检查：

```bash
/srv/project/.venv/bin/python manage.py collectstatic
/srv/project/.venv/bin/python manage.py check --deploy
```

## 7. 启动所有服务

```bash
sudo ln -s /etc/nginx/sites-available/project /etc/nginx/sites-enabled/
sudo systemctl daemon-reload
sudo systemctl enable --now uwsgi
sudo nginx -t && sudo systemctl reload nginx
journalctl -u uwsgi -f                    # 跟踪日志
```

网站正式上线之前，先加上 HTTPS（[[linux-tls-certificates-in-practice_zh#1. 公开站点：用 Certbot 申请 Let's Encrypt 证书|VI-B-02 TLS 证书 §1]]）。
