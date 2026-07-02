# Git: LF Carpinter local y Proyecto_sena en GitHub

## Cómo está organizado

| Ubicación | Qué es |
|-----------|--------|
| **Carpeta local** `LF_carpenter-main` | Proyecto real donde desarrollas (esta carpeta). |
| **`origin`** → `git@github.com:Chamba718/Proyecto_sena.git` | Tu repo en GitHub (evidencia SENA + Render). **Aquí haces `git push`.** |
| **`emmanuel`** → `Emmanuellhm/LF_carpenter` | Repo original del equipo. No hagas `push` si no eres dueño. |

## Flujo de trabajo habitual

```bash
cd /home/miguel/Documentos/LF_carpenter-main

# 1. Ver cambios
git status

# 2. Guardar en Git
git add .
git commit -m "Descripción del cambio"

# 3. Subir a TU repo (evidencia + Render)
git push origin main
```

Si HTTPS falla con “could not read Username”, usa SSH (recomendado):

```bash
git remote set-url origin git@github.com:Chamba718/Proyecto_sena.git
git push origin main
```

Render debe estar conectado a **`Chamba718/Proyecto_sena`**, rama **`main`**, runtime **Docker**.

Tras el push, en Render: **Manual Deploy** → **Deploy latest commit** si no arranca solo.

## Si recibes cambios del repo original (opcional)

Solo si tienes permiso de lectura en `Emmanuellhm/LF_carpenter`:

```bash
git fetch emmanuel
git merge emmanuel/main   # o rebase, según acuerdo del equipo
# Resolver conflictos si los hay
git push origin main
```

## No mezclar

- No subas `.env` (está en `.gitignore`).
- No hagas `git push emmanuel` si el repo no es tuyo.
