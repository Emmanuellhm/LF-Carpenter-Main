#!/usr/bin/env bash
# Build script para Render (runtime Python nativo, no Docker).
set -o errexit

pip install -r requirements.txt

python manage.py collectstatic --no-input
python manage.py migrate --noinput

python manage.py ensure_superuser
