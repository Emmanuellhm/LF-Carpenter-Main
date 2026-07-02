#!/usr/bin/env bash
set -o errexit

echo "Recopilando estáticos..."
python manage.py collectstatic --noinput

echo "Aplicando migraciones..."
python manage.py migrate --noinput

echo "Sincronizando superusuario (SUPERUSER_EMAIL)..."
python manage.py ensure_superuser

echo "Iniciando Daphne en puerto ${PORT:-8000}..."
exec daphne -b 0.0.0.0 -p "${PORT:-8000}" lf_carpinter.asgi:application
