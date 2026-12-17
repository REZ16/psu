# Deployment guide (Ubuntu 22.04/24.04 VPS · nginx · gunicorn · PostgreSQL · HTTPS)

Assumptions: a Linux server you control, a domain such as `skills.psu.edu.eg` pointing to its IP
(ask the university IT team for the DNS record), and shell access with sudo.

## 1. Server packages
```bash
sudo apt update && sudo apt install -y python3-venv python3-pip nginx postgresql libpq-dev certbot python3-certbot-nginx ufw
sudo ufw allow OpenSSH && sudo ufw allow "Nginx Full" && sudo ufw enable
```

## 2. PostgreSQL
```bash
sudo -u postgres psql <<'SQL'
CREATE USER skillrecord WITH PASSWORD 'CHANGE_ME_STRONG';
CREATE DATABASE skillrecord OWNER skillrecord;
SQL
```

## 3. Code and virtualenv
```bash
sudo adduser --system --group --home /srv/psu skillrecord
sudo mkdir -p /srv/psu && sudo chown skillrecord:skillrecord /srv/psu
sudo -u skillrecord unzip psu_skill_record.zip -d /srv/        # creates /srv/psu
cd /srv/psu
sudo -u skillrecord python3 -m venv .venv
sudo -u skillrecord .venv/bin/pip install -r requirements-prod.txt
```

## 4. Environment file `/srv/psu/.env`  (chmod 600, owner skillrecord)
```
DJANGO_SECRET_KEY=<run: python3 -c "import secrets;print(secrets.token_urlsafe(60))">
DJANGO_DEBUG=0
DJANGO_ALLOWED_HOSTS=skills.psu.edu.eg
DJANGO_CSRF_ORIGINS=https://skills.psu.edu.eg
DJANGO_BEHIND_PROXY=1
POSTGRES_DB=skillrecord
POSTGRES_USER=skillrecord
POSTGRES_PASSWORD=CHANGE_ME_STRONG
POSTGRES_HOST=localhost
DJANGO_MEDIA_ROOT=/srv/psu/media
ALLOWED_EMAIL_DOMAINS=psu.edu.eg
DEFAULT_EMAIL_DOMAIN=eng.psu.edu.eg
```

## 5. Initialise
```bash
cd /srv/psu
set -a; source .env; set +a
sudo -E -u skillrecord .venv/bin/python manage.py migrate
sudo -E -u skillrecord .venv/bin/python manage.py collectstatic --noinput
sudo -E -u skillrecord .venv/bin/python manage.py seed_skills
sudo -E -u skillrecord .venv/bin/python manage.py createsuperuser
sudo -E -u skillrecord .venv/bin/python manage.py check --deploy      # should report no issues
sudo -u skillrecord mkdir -p /srv/psu/media
```

## 6. gunicorn as a service `/etc/systemd/system/skillrecord.service`
```ini
[Unit]
Description=PSU Skill Record
After=network.target postgresql.service

[Service]
User=skillrecord
Group=skillrecord
WorkingDirectory=/srv/psu
EnvironmentFile=/srv/psu/.env
ExecStart=/srv/psu/.venv/bin/gunicorn config.wsgi --workers 3 --bind unix:/run/skillrecord/skillrecord.sock
RuntimeDirectory=skillrecord
Restart=always

[Install]
WantedBy=multi-user.target
```
Use `--bind 127.0.0.1:8000` if you prefer TCP. Then:
```bash
sudo systemctl daemon-reload && sudo systemctl enable --now skillrecord
```

## 7. nginx `/etc/nginx/sites-available/skillrecord`
```nginx
server {
    listen 80;
    server_name skills.psu.edu.eg;
    client_max_body_size 3m;                       # uploads are capped at 2 MB

    location /media/ {                             # user uploads: never executed
        alias /srv/psu/media/;
        autoindex off;
        default_type application/octet-stream;
        types { image/webp webp; }
        add_header X-Content-Type-Options nosniff always;
        add_header Content-Security-Policy "default-src 'none'; img-src 'self'" always;
    }
    location / {
        proxy_pass http://unix:/run/skillrecord/skillrecord.sock;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```
```bash
sudo ln -s /etc/nginx/sites-available/skillrecord /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d skills.psu.edu.eg       # free HTTPS certificate, auto-renews
```
Static files are served by WhiteNoise from gunicorn, so no extra nginx rule is needed.

## 8. Check it works
Visit `https://skills.psu.edu.eg`, register a test student, upload an image, open `/admin/`.

## 9. Operations
- **Update:** upload new code, then `pip install -r requirements-prod.txt`, `migrate`, `collectstatic`, `sudo systemctl restart skillrecord`.
- **Backups (daily cron):** `pg_dump skillrecord | gzip > /backup/db-$(date +%F).sql.gz` and copy `/srv/psu/media` (rsync).
- **Logs:** `journalctl -u skillrecord -f` and `/var/log/nginx/error.log`.
- **Before real students:** add login rate limiting (django-axes) and email verification; change the admin URL (`ADMIN_URL` in settings); keep the OS patched.

## Managed-hosting alternative
Render/Railway/Fly work too (use their PostgreSQL and set the same env vars), but uploaded images need a persistent
disk or object storage (e.g. S3 via django-storages), because their normal disks are wiped on every deploy.

## ngrok (testing only)
`DJANGO_DEBUG=1 python manage.py runserver`, then `ngrok http 8000`. Any `*.ngrok-free.dev/app/io` address is accepted
automatically in debug mode. Never run production with `DJANGO_DEBUG=1`.
