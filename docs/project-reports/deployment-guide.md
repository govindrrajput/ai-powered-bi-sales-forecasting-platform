# Production Deployment Guide

## 1. Environment Configuration
1. Copy `.env.example` to `.env`.
2. Set `DJANGO_SETTINGS_MODULE=config.settings.production` and `DEBUG=False`.
3. Generate a 50+ character cryptographic `SECRET_KEY`:
   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(50))"
   ```
4. Configure PostgreSQL (`DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`), Redis (`CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`), `CELERY_TASK_ALWAYS_EAGER=False`, `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, and SMTP settings.

## 2. Containerized Deployment (`docker-compose.yml`)
Start PostgreSQL, Redis, Gunicorn API backend, Celery Worker, Celery Beat scheduler, and Nginx frontend:
```bash
docker compose up --build -d
```

Verify container health:
```bash
docker compose ps
curl -f http://localhost/api/v1/health/
```

## 3. Database Migrations & Demo Seeding
`scripts/entrypoint.sh` automatically runs `python manage.py migrate --noinput` and `collectstatic --noinput` on container startup.

To populate a 60-day demo workspace:
```bash
docker compose exec backend python /app/scripts/seed_demo_data.py
```

## 4. Production Security Checklist
- [x] `DEBUG=False` enforced in `config/settings/production.py` with mandatory `SECRET_KEY`.
- [x] SSL redirect, HSTS (`31536000`s), `Secure` session/CSRF cookies, `X_FRAME_OPTIONS=DENY`.
- [x] JWT refresh rotation & token blacklisting enabled.
- [x] Scoped rate limiting enabled (`anon`, `user`, `auth`).
- [x] Non-root container user (`appuser`) in `docker/backend/Dockerfile`.
- [x] Organization-level data isolation enforced at queryset & service layers.
