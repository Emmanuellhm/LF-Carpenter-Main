# Checklist entrega de fase — LF Carpinter

**Meta del programa:** >80 % requerimientos + demo desplegada en Docker/Render.

## Avance estimado (Junio 2026)

| Área | % | Estado |
|------|---|--------|
| Requerimientos funcionales (Taiga) | **~92 %** | 38/41 completos; 3 parciales menores |
| Requerimientos no funcionales | **~90 %** | Responsivo, SEO, seguridad base |
| Infra Docker + Render | **Listo** | Dockerfile, compose, `render.yaml` |
| Tests automatizados | **15 tests** | `python manage.py test core chat` |
| Documentación | **Completa** | README, migración, despliegue |

## Demo obligatoria (15 min)

1. **URL pública** — `https://tu-app.onrender.com` (Render + Docker o Python).
2. **Cliente:** explorar → perfil → solicitud → mis solicitudes → chat.
3. **Carpintero:** panel → Kanban → cambiar estado → notificación.
4. **Admin:** aprobar carpintero pendiente.
5. **Técnico:** mencionar PostgreSQL, Channels/WebSocket, Docker.

## Despliegue Docker (Render)

1. Repo GitHub: `Chamba718/Proyecto_sena`, rama `main`.
2. Render → **Docker** → Dockerfile `./Dockerfile`.
3. Variables: `DEBUG=False`, `SERVE_MEDIA=True`, `DATABASE_URL`, `SECRET_KEY`.
4. Health check: `/health/`.
5. Push: `git push origin main` → deploy automático.

Guía: [DEPLOY_RENDER_DOCKER.md](DEPLOY_RENDER_DOCKER.md)

## Docker local (respaldo en presentación)

```bash
docker compose up --build
python manage.py seed_demo_data   # en otro terminal, dentro del contenedor o local con DB
```

Usuarios demo: ver [README.md](../README.md).

## Antes de presentar (30 min)

```bash
git push origin main
# En Render: Manual Deploy si no hay auto-deploy
curl https://TU-URL.onrender.com/health/
```

- [ ] La home muestra estadísticas reales (no números inventados).
- [ ] Subir al menos 1 foto de portafolio en demo.
- [ ] Probar login cliente + carpintero + admin.
- [ ] `sitemap.xml` y `/faq/` abren sin error.

## Gaps honestos (si preguntan)

- RF08.3: admin no edita perfil ajeno (solo aprobar/bloquear).
- Media en plan free de Render no persiste tras redeploy.
- Celery/Redis en roadmap post-fase.

## Repositorios

| Remoto | Uso |
|--------|-----|
| `origin` → Proyecto_sena | Evidencia SENA + Render |
| `emmanuel` → LF_carpenter original | Solo lectura (no push) |
