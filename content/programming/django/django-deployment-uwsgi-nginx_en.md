---
title: "V-E-01 uWSGI and Nginx"
permalink: notes/linux_handbook/django_deployment_uwsgi_nginx_en
---

[[django-deployment-uwsgi-nginx_zh|V-E-01 中文版]] · [[programming/django/index|V-E Django deployment]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

Django is a Python framework for building websites. Its built-in test server is fine on your own computer, but not for a real, public site.

This page sets up a Django project properly on Ubuntu. **Nginx**, a fast web server, sends files that never change (images, CSS) straight from disk. Everything else it passes to **uWSGI**, which runs the Django code in several worker processes. **systemd**, the service manager in Ubuntu, keeps uWSGI running. Adding HTTPS afterwards is covered in [[linux-tls-certificates-in-practice_en#1. Public site: Let's Encrypt with Certbot|VI-B-02 TLS Certificates §1]]. Reference: [uWSGI Django + Nginx tutorial](https://uwsgi-docs.readthedocs.io/en/latest/tutorials/Django_and_nginx.html).

## 1. Architecture

```mermaid
flowchart LR
  B["Browser"] -->|"HTTP"| N["Nginx"]
  N -->|"/static/, /media/"| D["Files on disk"]
  N -->|"everything else:<br/>uwsgi protocol"| S["Unix socket<br/>/run/uwsgi/project.sock"]
  S --> U["uWSGI workers"] --> DJ["Django"]
```

Nginx and uWSGI talk through a **Unix socket**, a special file that works like a private phone line between two programs on the same machine. The examples below use these values:

| Item | Value |
|---|---|
| App user | `user` |
| Nginx group | `www-data` |
| Project | `/srv/project` |
| Virtual environment | `/srv/project/.venv` |

## 2. Install and test uWSGI

Install it inside the project's virtual environment. It gets compiled during the install, so you may need `build-essential python3-dev` first. Never use `sudo pip`, which installs into the system's own Python and can break it:

```bash
/srv/project/.venv/bin/python -m pip install uwsgi
cd /srv/project
/srv/project/.venv/bin/uwsgi --http 127.0.0.1:8000 --module project.wsgi    # test, then Ctrl-C
```

## 3. uWSGI configuration

`/etc/uwsgi/project.ini`:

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

## 4. systemd service and socket permissions

`/etc/systemd/system/uwsgi.service`:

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

How the permissions fit together:

1. systemd creates the folder `/run/uwsgi`, owned by `user:www-data` (mode 0750).
2. uWSGI creates the socket in it with mode 660, so only its owner and the `www-data` group can use it.
3. Nginx runs as `www-data`, so it's allowed to connect. No one else can write to the socket.

`die-on-term` makes uWSGI shut down when systemd asks it to stop (with SIGTERM), which is what systemd expects. Without it, uWSGI would reload instead.

## 5. Nginx site

`/etc/nginx/sites-available/project`:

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

Nginx needs permission to read the static and media folders, and to open (execute) every folder above them. Don't put private uploads in a public `/media/` folder, because anyone could download them.

## 6. Django settings

In the project settings, set `DEBUG = False` (so error pages don't reveal internals), set `ALLOWED_HOSTS` to your site's name, set `STATIC_ROOT = "/srv/project/static"` and read passwords and keys from environment variables instead of the code. Then copy the static files into place and run Django's own production check:

```bash
/srv/project/.venv/bin/python manage.py collectstatic
/srv/project/.venv/bin/python manage.py check --deploy
```

## 7. Start everything

```bash
sudo ln -s /etc/nginx/sites-available/project /etc/nginx/sites-enabled/
sudo systemctl daemon-reload
sudo systemctl enable --now uwsgi
sudo nginx -t && sudo systemctl reload nginx
journalctl -u uwsgi -f                    # follow the logs
```

Add HTTPS before the site goes live ([[linux-tls-certificates-in-practice_en#1. Public site: Let's Encrypt with Certbot|VI-B-02 TLS Certificates §1]]).
