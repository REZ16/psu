# PSU Student Skill Record

Django 5.1 · PostgreSQL (SQLite fallback) · Bootstrap 5 (vendored) · Pillow

## Run locally
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# Windows PowerShell: $env:DJANGO_DEBUG="1"   |   cmd: set DJANGO_DEBUG=1
export DJANGO_DEBUG=1
python manage.py migrate
python manage.py seed_skills
python manage.py createsuperuser
python manage.py runserver
python manage.py test            # 12 security-focused tests
```
Production env vars: `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_ORIGINS`, `POSTGRES_DB/USER/PASSWORD/HOST`,
`ALLOWED_EMAIL_DOMAINS` (default `psu.edu.eg`, subdomains like eng.psu.edu.eg included), `DJANGO_BEHIND_PROXY=1` when TLS terminates at a proxy.
Install `requirements-prod.txt` (PostgreSQL driver + gunicorn, Linux). Run with `gunicorn config.wsgi` and `python manage.py collectstatic`.

Full server setup: see **DEPLOYMENT.md**. Testing through ngrok: run with `DJANGO_DEBUG=1`, then `ngrok http 8000`.

## Serving uploads safely (nginx)
```nginx
location /media/ {
    alias /srv/psu/media/;
    autoindex off;
    default_type application/octet-stream;
    types { image/webp webp; }
    add_header X-Content-Type-Options nosniff always;
    add_header Content-Security-Policy "default-src 'none'; img-src 'self'" always;
}
```

## Security verification checklist
- [x] Uploads checked by content (Pillow `open` + `verify`), only JPEG/PNG/WebP, 2 MB raw cap  (`core/validators.py`)
- [x] Re-encoded to WebP: EXIF/ICC dropped, <= 1200px (avatar 400x400), <= 500 KB, `uuid4` filename  (`core/utils.py`)
- [x] Runs in `save()`, so admin and shell uploads are sanitized too; replaced/deleted files are removed
- [x] HTTPS-only URL allowlist: no IPs, userinfo, odd ports, shorteners, lookalike hosts; per-platform lists in settings
- [x] Controlled choices for category, major, platform, skill; `max_length` + live counters
- [x] No `|safe` / `autoescape off` in any template
- [x] IDOR: all update/delete querysets filtered by owner (404 for others); owner bound server-side on create
- [x] DB constraints: unique (student, skill), unique (student, platform), end_date >= start_date, grad-year range
- [x] CSRF, HttpOnly/SameSite/Secure cookies, HSTS, `X-Frame-Options: DENY`, nosniff, strict CSP (no inline JS/CSS)
- [x] Logout is POST-only; private profiles return 404
- [ ] Add before launch: login rate limiting (e.g. django-axes), email verification, SRI/CDN review if you stop vendoring Bootstrap
