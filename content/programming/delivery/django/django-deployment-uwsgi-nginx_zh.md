---
title: "V.E.01 用 uWSGI 和 Nginx 部署 Django"
unlisted: true
permalink: notes/linux_handbook/django_deployment_uwsgi_nginx_zh
---

[[django-deployment-uwsgi-nginx_en|V.E.01 English]] · [[programming/delivery/django/index|V.E.00 Django 部署]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

在 Ubuntu 上为 Django 项目搭建生产环境：Nginx 提供静态文件，其余请求经 Unix 套接字转发给由 systemd 管理的 uWSGI 工作进程。之后添加 HTTPS 见 [[linux-tls-certificates-in-practice_zh#1. 公开站点：用 Certbot 申请 Let's Encrypt 证书|VI.B.02 TLS 证书 §1]]。参考：[uWSGI Django + Nginx 教程](https://uwsgi-docs.readthedocs.io/en/latest/tutorials/Django_and_nginx.html)。

## 1. 架构

```mermaid
flowchart LR
  B["浏览器"] -->|"HTTP"| N["Nginx"]
  N -->|"/static/、/media/"| D["磁盘上的文件"]
  N -->|"其余请求：<br/>uwsgi 协议"| S["Unix 套接字<br/>/run/uwsgi/project.sock"]
  S --> U["uWSGI 工作进程"] --> DJ["Django"]
```

下文使用的示例值：

| 项目 | 值 |
|---|---|
| 应用用户 | `user` |
| Nginx 用户组 | `www-data` |
| 项目目录 | `/srv/project` |
| 虚拟环境 | `/srv/project/.venv` |

## 2. 安装并测试 uWSGI

在虚拟环境中安装（它需要编译，因此可能要先装 `build-essential python3-dev`；绝不要用 `sudo pip`）：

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

1. systemd 创建 `/run/uwsgi`，属主为 `user:www-data`（权限 0750）。
2. uWSGI 在其中创建权限为 660 的套接字。
3. Nginx 以 `www-data` 身份运行，因此可以连接。没有任何东西是所有人可写的。

`die-on-term` 让 uWSGI 收到 SIGTERM 时退出（这正是 systemd 所期望的），而不是重新加载。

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

Nginx 需要对 static/media 目录有读权限（并对每一级父目录有执行权限）。不要从公开的 `/media/` 提供私密的上传文件。

## 6. Django 设置

设置 `DEBUG = False`、`ALLOWED_HOSTS`、`STATIC_ROOT = "/srv/project/static"`，从环境变量读取机密，然后：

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

上线生产环境之前先加上 HTTPS（[[linux-tls-certificates-in-practice_zh#1. 公开站点：用 Certbot 申请 Let's Encrypt 证书|VI.B.02 TLS 证书 §1]]）。
