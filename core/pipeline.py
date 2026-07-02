"""
core/pipeline.py
================
Pipeline personalizado de Social Auth para el login y registro con Google OAuth2.

Cada función en este módulo es un "paso" del pipeline que se ejecuta en secuencia
al autenticar a un usuario con Google. El orden de ejecución se configura en
settings.py bajo SOCIAL_AUTH_PIPELINE.

Flujo general del pipeline:
  1. social_details / social_uid / auth_allowed / social_user  → Pasos estándar de social-auth
  2. get_username / associate_by_email / create_user           → Crea o busca el usuario
  3. require_extra_data      → Pausa para completar perfil (rol, teléfono, ciudad, CV)
  4. block_inactive_returning_user → Bloquea cuentas sin confirmar email
  5. block_unapproved_carpenter    → Bloquea carpinteros pendientes de aprobación admin
  6. associate_user / load_extra_data / user_details           → Asocia la cuenta social
  7. notify_successful_registration → Envía email de bienvenida al nuevo usuario
  8. save_avatar_from_google         → Descarga y guarda la foto de perfil de Google
"""

import os

from django.contrib.auth import logout
from django.shortcuts import redirect
from social_core.pipeline.partial import partial


def _is_protected_admin_user(user):
    """
    Verifica si el usuario es una cuenta de administración protegida.

    Los usuarios admin/superusuario no deben pasar por el flujo de confirmación
    de correo ni por las restricciones del pipeline normal.

    Comprueba tres condiciones:
        1. is_superuser o is_staff (flags de Django Admin)
        2. role == 'admin' (rol personalizado del proyecto)
        3. El email coincide con SUPERUSER_EMAIL en el .env

    Returns:
        bool: True si es un usuario de administración protegido.
    """
    if not user:
        return False
    if user.is_superuser or user.is_staff or user.role == 'admin':
        return True
    # Verificar también por email de superusuario configurado en .env
    admin_email = (os.environ.get('SUPERUSER_EMAIL') or '').strip().lower()
    return bool(admin_email and user.email.lower() == admin_email)


@partial
def require_extra_data(strategy, details, user=None, is_new=False, *args, **kwargs):
    """
    Paso del pipeline: recopilar datos adicionales del perfil para nuevos usuarios.

    El decorador @partial permite "pausar" el pipeline y reanudar más tarde.
    Esto es necesario cuando el usuario aún no ha completado su formulario de
    datos adicionales (rol, teléfono, ciudad, etc.).

    Flujo:
        - Si is_new=True y hay datos guardados en sesión (saved_role):
            → Aplica los datos al objeto User y continúa.
            → Si el rol es 'carpenter', crea también el perfil Carpintero
              y adjunta la hoja de vida si fue subida temporalmente.
        - Si is_new=True pero NO hay datos en sesión:
            → Redirige al formulario de completar perfil social.
        - Si is_new=False (usuario existente):
            → No hace nada; continúa el pipeline normalmente.

    Datos guardados en sesión por la vista `completar_registro_social`:
        - saved_role          : 'user' o 'carpenter'
        - saved_phone         : Teléfono del usuario
        - saved_city          : Ciudad del usuario
        - saved_especialidad  : Especialidad del carpintero
        - saved_experiencia   : Años de experiencia del carpintero
        - saved_descripcion   : Descripción profesional del carpintero
        - saved_hoja_vida_path: Ruta temporal del archivo PDF de hoja de vida
    """
    if is_new:
        saved_role = strategy.session_get('saved_role')
        if saved_role:
            # Aplicar datos básicos del usuario guardados en sesión
            user.role = saved_role
            user.phone = strategy.session_get('saved_phone', '')
            user.city = strategy.session_get('saved_city', '')
            # Google verifica el email, así que la cuenta se activa directamente
            user.is_active = True
            user.save()

            # Limpiar datos de sesión para no reutilizarlos en futuros logins
            strategy.session_pop('saved_role')
            strategy.session_pop('saved_phone')
            strategy.session_pop('saved_city')

            if saved_role == 'carpenter':
                from carpinteros.models import Carpintero

                # Recuperar datos específicos del carpintero desde la sesión
                especialidad    = strategy.session_get('saved_especialidad', '')
                experiencia_raw = strategy.session_get('saved_experiencia', '0')
                descripcion     = strategy.session_get('saved_descripcion', '')
                hoja_vida_path  = strategy.session_get('saved_hoja_vida_path', None)

                # Limpiar datos del carpintero de la sesión
                strategy.session_pop('saved_especialidad')
                strategy.session_pop('saved_experiencia')
                strategy.session_pop('saved_descripcion')
                strategy.session_pop('saved_hoja_vida_path')

                # Convertir años de experiencia a entero de forma segura
                try:
                    experiencia = int(experiencia_raw)
                except (ValueError, TypeError):
                    experiencia = 0

                # Crear perfil de carpintero si no existe aún
                # approved=False: requiere aprobación del administrador
                carpintero, created = Carpintero.objects.get_or_create(
                    user=user,
                    defaults={
                        'specialties': especialidad,
                        'experience_years': experiencia,
                        'description': descripcion,
                        'is_verified': False,
                        'approved': False,
                    }
                )

                # Adjuntar hoja de vida si fue guardada en disco temporalmente
                if hoja_vida_path and created:
                    import os
                    from django.core.files import File
                    if os.path.exists(hoja_vida_path):
                        with open(hoja_vida_path, 'rb') as f:
                            carpintero.hoja_vida.save(
                                os.path.basename(hoja_vida_path),
                                File(f),
                                save=True
                            )
                        # Eliminar el archivo temporal del disco
                        try:
                            os.remove(hoja_vida_path)
                        except OSError:
                            pass

            # Pipeline completado exitosamente; continúa al siguiente paso
            return

        # No hay datos en sesión → redirigir al formulario de completar perfil
        return redirect('completar_registro_social')


def block_inactive_returning_user(strategy, user=None, is_new=False, *args, **kwargs):
    """
    Paso del pipeline: bloquear usuarios existentes con cuenta inactiva.

    Aplica cuando un usuario ya registrado manualmente (con email/contraseña)
    intenta hacer login con Google pero aún no confirmó su correo.

    En este caso, el usuario tiene is_active=False y NO debería poder entrar.
    Se muestra un mensaje de advertencia y se redirige al login.
    """
    if user and not is_new and not user.is_active:
        from django.contrib import messages

        messages.warning(
            strategy.request,
            'Tu cuenta aún no está activa. Revisa tu correo (incluida la carpeta de spam) y confirma el enlace.',
        )
        # Cerrar la sesión parcialmente iniciada por social-auth
        logout(strategy.request)
        return redirect('login')


def block_unapproved_carpenter(strategy, user=None, is_new=False, *args, **kwargs):
    """
    Paso del pipeline: bloquear carpinteros sin aprobación del administrador.

    Aunque el carpintero haya confirmado su email y Google lo autentique,
    no puede ingresar a la plataforma hasta que el administrador apruebe
    su perfil en el Dashboard de Administración.

    Accede al perfil mediante la related_name 'perfil_carpintero' (OneToOne).
    Si el perfil no existe aún (carpintero recién creado en este mismo
    pipeline), el bloque except captura el error y permite continuar.
    """
    if user and user.role == 'carpenter':
        try:
            if not user.perfil_carpintero.approved:
                from django.contrib import messages
                messages.warning(
                    strategy.request,
                    'Tu cuenta está pendiente de aprobación por el administrador. Recibirás un correo cuando sea aprobada.',
                )
                logout(strategy.request)
                return redirect('login')
        except Exception:
            # El perfil carpintero podría no existir aún en este punto del pipeline
            pass


def notify_successful_registration(strategy, details, user=None, is_new=False, *args, **kwargs):
    """
    Paso del pipeline: enviar email de bienvenida al nuevo usuario de Google.

    Solo se ejecuta para registros nuevos (is_new=True).
    Los administradores protegidos son excluidos de este flujo.

    Comportamiento:
        - Asegura que la cuenta quede activa (Google verifica el email).
        - Envía el correo de bienvenida SOLO si el usuario NO es carpintero.
          (Los carpinteros reciben un correo diferente cuando son aprobados.)
        - Si el envío falla, el error se silencia para no interrumpir el login.

    Al retornar None (sin redirect), el pipeline continúa e inicia sesión.
    """
    if not (is_new and user):
        return  # Solo aplica para nuevos registros

    if _is_protected_admin_user(user):
        return  # Los admins no reciben correo de bienvenida

    from core.email_utils import email_service

    # Garantizar que la cuenta esté activa
    user.is_active = True
    user.save(update_fields=['is_active'])

    # Enviar email de bienvenida solo a usuarios generales (no carpinteros)
    try:
        if user.role != 'carpenter':
            email_service.send_welcome_email(user)
    except Exception:
        pass  # No interrumpir el login si el correo falla


def save_avatar_from_google(strategy, details, response, user=None, *args, **kwargs):
    """
    Paso del pipeline: descargar y guardar la foto de perfil de Google.

    Solo se ejecuta si el usuario aún no tiene avatar asignado.
    La URL de la foto de perfil viene en el campo 'picture' de la respuesta
    de la API de Google OAuth2.

    Proceso:
        1. Verifica que el usuario no tenga avatar.
        2. Obtiene la URL de la imagen desde la respuesta de Google.
        3. Descarga la imagen a un archivo temporal.
        4. Guarda el archivo en el campo avatar del usuario.
        5. Si cualquier paso falla, el error se silencia (no es crítico).

    El archivo se guarda como: media/avatars/google_avatar_{user.id}.jpg
    """
    if user and not user.avatar:
        picture_url = response.get('picture')
        if picture_url:
            import urllib.request
            from django.core.files.temp import NamedTemporaryFile
            from django.core.files import File
            try:
                # Crear archivo temporal para la descarga
                img_temp = NamedTemporaryFile(delete=True)

                # Hacer la petición con User-Agent para evitar bloqueos
                req = urllib.request.Request(
                    picture_url,
                    headers={'User-Agent': 'Mozilla/5.0'}
                )
                with urllib.request.urlopen(req) as u:
                    img_temp.write(u.read())
                img_temp.flush()

                # Guardar en el modelo del usuario
                filename = f"google_avatar_{user.id}.jpg"
                user.avatar.save(filename, File(img_temp), save=True)
            except Exception:
                pass  # Si falla la descarga, el usuario simplemente no tendrá avatar
