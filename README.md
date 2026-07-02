# LF Carpinter

Plataforma web que conecta **clientes** con **carpinteros** verificados: exploración de perfiles, portafolio, solicitudes de proyecto, tablero Kanban, chat en tiempo real y panel de administración.

## Stack

- Python 3.12 · Django 6 · PostgreSQL
- Django Channels + Daphne (WebSockets)
- Tailwind CSS · Crispy Forms
- WhiteNoise (estáticos) · Google OAuth (`social-auth-app-django`)

## Requisitos

- Python 3.12+
- PostgreSQL 15+ (desarrollo y producción)
- Opcional: Docker y Docker Compose

## Instalación local

```bash
git clone <url-del-repositorio>
cd LF_carpenter-main
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Editar .env: SECRET_KEY, DATABASE_URL, EMAIL_BACKEND
```

### Base de datos

Con Docker:

```bash
docker compose up -d db
```

Migraciones y servidor:

```bash
python manage.py migrate
python manage.py seed_demo_data   # datos de demostración (opcional)
python manage.py runserver
# WebSockets en desarrollo:
daphne -b 0.0.0.0 -p 8000 lf_carpinter.asgi:application
```

### Variables de entorno principales

| Variable | Descripción |
|----------|-------------|
| `SECRET_KEY` | Clave Django (obligatoria en producción) |
| `DEBUG` | `True` en local, `False` en producción |
| `DATABASE_URL` | URL PostgreSQL |
| `ALLOWED_HOSTS` | Dominios permitidos (coma separada) |
| `EMAIL_BACKEND` | Usar `django.core.mail.backends.console.EmailBackend` en demos |
| `SERVE_MEDIA` | `True` en PaaS si no hay S3 aún |
| `REDIS_URL` | Capa de Channels en multi-instancia |

## Entrega de fase (>80 %)

Checklist completo: [docs/ENTREGA_DE_FASE.md](docs/ENTREGA_DE_FASE.md)

## Demo / usuarios de prueba

Tras `seed_demo_data`:

| Rol | Email | Contraseña |
|-----|-------|------------|
| Cliente | `cliente.demo@lfcarpinter.com` | `Demo2026!` |
| Carpintero | `artesano.demo@lfcarpinter.com` | `Demo2026!` |
| Admin | `admin.demo@lfcarpinter.com` | `Demo2026!` |

## Tests

```bash
python manage.py check
python manage.py test core chat
```

Los tests usan SQLite automáticamente (`test` en `sys.argv`).

## Despliegue

### Render con Docker (recomendado)

Guía paso a paso en **[docs/DEPLOY_RENDER_DOCKER.md](docs/DEPLOY_RENDER_DOCKER.md)**.

Resumen en el panel de Render:

1. **Runtime:** Docker  
2. **Dockerfile Path:** `Dockerfile`  
3. **Sin** Build Command ni Start Command (usa [`docker-entrypoint.sh`](docker-entrypoint.sh))  
4. Blueprint: [`render.yaml`](render.yaml)

### Docker en local

```bash
cp .env.example .env
docker compose up --build
```

http://localhost:8000

### Alternativa: Render sin Docker

[`render.python.yaml`](render.python.yaml) + [`build.sh`](build.sh) (runtime Python nativo).

## Documentación adicional

- [`PLAN_REVISION_LF_CARPINTER.md`](PLAN_REVISION_LF_CARPINTER.md) — checklist de requerimientos (Taiga)
- [`PLAN_DE_MEJORA_V3.md`](PLAN_DE_MEJORA_V3.md) — roadmap técnico
- [`DOCUMENTACION_MIGRACION.md`](DOCUMENTACION_MIGRACION.md) — modelos y estructura

## Repositorio Git

- **Desarrollo:** carpeta local `LF_carpenter-main`.
- **GitHub (evidencia / Render):** [Chamba718/Proyecto_sena](https://github.com/Chamba718/Proyecto_sena) — remoto `origin`.

```bash
git push origin main
```

Detalle: [docs/GIT_Y_REPOSITORIOS.md](docs/GIT_Y_REPOSITORIOS.md).

## Licencia

Proyecto académico / equipo LF Carpinter.
