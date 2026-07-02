# Desplegar LF Carpinter en Render con Docker

## Cambiar tu servicio actual (tenías Python + `./build.sh`)

1. Entra en [dashboard.render.com](https://dashboard.render.com) → tu servicio web.
2. **Settings** → sección **Build & Deploy**.
3. Cambia **Language** / **Runtime** de **Python** a **Docker**.
4. Configura:
   - **Dockerfile Path:** `Dockerfile`
   - **Docker Context:** `.` (raíz del repo)
5. **Borra o deja vacíos** estos campos (Docker no los usa):
   - **Build Command** (antes: `./build.sh`)
   - **Start Command** (lo define `docker-entrypoint.sh`)
6. Guarda cambios → **Manual Deploy** → **Deploy latest commit**.

Si Render no te deja cambiar de Python a Docker en el mismo servicio, crea un **nuevo Web Service** con Docker y apunta al mismo repo; luego borra el antiguo.

## Variables de entorno (Environment)

Mantén o añade:

| Variable | Valor |
|----------|--------|
| `DATABASE_URL` | Enlazada a tu PostgreSQL de Render |
| `SECRET_KEY` | Generada (no subas la del código) |
| `DEBUG` | `False` |
| `SERVE_MEDIA` | `True` |
| `ALLOWED_HOSTS` | Tu URL, ej. `tu-app.onrender.com` |

`PORT` la inyecta Render automáticamente; el contenedor la usa en `docker-entrypoint.sh`.

## Qué hace el contenedor

1. `collectstatic`
2. `migrate` (incluye extensiones `pg_trgm` / `unaccent`)
3. `daphne` en `0.0.0.0:$PORT`

## Probar en local antes de subir

```bash
cp .env.example .env
docker compose up --build
```

Abre http://localhost:8000

## Subir cambios

```bash
git add .
git commit -m "Config Render Docker"
git push origin main
```

Render construirá la imagen con `docker build` (verás en los logs: *Building Docker image*).

## Plan free — aviso

Las imágenes en `media/` se pierden al redeploy. Para producción estable usa después un bucket S3/R2.
