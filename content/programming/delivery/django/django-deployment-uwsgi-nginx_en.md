---
title: "V.E.01 Deploy Django with uWSGI and Nginx"
permalink: notes/linux_handbook/django_deployment_uwsgi_nginx_en
---

[[django-deployment-uwsgi-nginx_zh|V.E.01 中文版]] · [[programming/delivery/django/index|V.E.00 Django deployment]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

A production setup for a Django project on Ubuntu: Nginx serves static files and forwards everything else over a Unix socket to uWSGI workers managed by systemd. Adding HTTPS afterwards is in [[linux-tls-certificates-in-practice_en#1. Public site: Let's Encrypt with Certbot|VI.B.02 TLS Certificates §1]]. Reference: [uWSGI Django + Nginx tutorial](https://uwsgi-docs.readthedocs.io/en/latest/tutorials/Django_and_nginx.html).

## 1. Architecture

```mermaid
flowchart LR
  B["Browser"] -->|"HTTP"| N["Nginx"]
  N -->|"/static/, /media/"| D["Files on disk"]
  N -->|"everything else:<br/>uwsgi protocol"| S["Unix socket<br/>/run/uwsgi/project.sock"]
  S --> U["uWSGI workers"] --> DJ["Django"]
```

Example values used below:

| Item | Value |
|---|---|
| App user | `user` |
| Nginx group | `www-data` |
| Project | `/srv/project` |
| Virtual environment | `/srv/project/.venv` |

## 2. Install and test uWSGI

Install it inside the virtualenv (it compiles, so `build-essential python3-dev` may be needed; never `sudo pip`):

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

How the permissions fit:

1. systemd creates `/run/uwsgi` owned by `user:www-data` (mode 0750).
2. uWSGI creates the socket there with mode 660.
3. Nginx runs as `www-data` and therefore may connect. Nothing is world-writable.

`die-on-term` makes uWSGI exit on SIGTERM (as systemd expects) instead of reloading.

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

Nginx needs read access to the static/media directories (and execute on every parent directory). Don't serve private uploads from a public `/media/`.

## 6. Django settings

Set `DEBUG = False`, set `ALLOWED_HOSTS`, `STATIC_ROOT = "/srv/project/static"`, read secrets from the environment, then:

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

Add HTTPS before production ([[linux-tls-certificates-in-practice_en#1. Public site: Let's Encrypt with Certbot|VI.B.02 TLS Certificates §1]]).
