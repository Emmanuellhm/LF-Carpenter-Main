"""
core/email_utils.py
===================
Servicio centralizado de envío de correos electrónicos para LF Carpinter.

Todos los correos del sistema se envían a través de la clase LFEmailService,
que usa plantillas HTML ubicadas en templates/emails/.

Plantillas disponibles:
    - confirm_email.html      → Confirmación de cuenta al registrarse manualmente
    - bienvenida.html         → Bienvenida al usuario general al registrarse
    - registro_google.html    → Registro con Google (confirmación + bienvenida)
    - password_reset.html     → Recuperación de contraseña
    - carpenter_approved.html → Notificación al carpintero cuando es aprobado
    - new_solicitud.html      → Notificación al carpintero de nueva solicitud
    - estado_actualizado.html → Notificación al cliente de cambio de estado del proyecto
    - contact_form.html       → Notificación al admin de mensaje de contacto

Instancia global:
    email_service = LFEmailService()  → Importar desde aquí en cualquier parte del proyecto.

Configuración SMTP en .env:
    EMAIL_HOST_USER     = soporte.lfcarpinter@gmail.com
    EMAIL_HOST_PASSWORD = [contraseña de aplicación de Gmail]
    DEFAULT_FROM_EMAIL  = LF Carpinter <soporte.lfcarpinter@gmail.com>
"""

from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode
from django.utils.encoding import force_bytes
import logging

logger = logging.getLogger(__name__)


class LFEmailService:
    """
    Servicio profesional de envío de emails para LF Carpinter.

    Encapsula toda la lógica de construcción y envío de correos HTML
    con fallback a texto plano. Cada método público corresponde a
    un evento específico del sistema.
    """

    def __init__(self):
        """Inicializa el servicio con los datos globales del sitio."""
        self.from_email = settings.DEFAULT_FROM_EMAIL
        self.site_name = settings.SITE_NAME
        self.site_url = settings.SITE_URL

    def _send_email(self, to_email, subject, template_name, context):
        """
        Método privado base que envía un email HTML con versión texto plano.

        Agrega automáticamente las variables globales 'site_name' y 'site_url'
        al contexto para que todas las plantillas puedan usarlas.

        El asunto se prefija con '[LF Carpinter] ' (EMAIL_SUBJECT_PREFIX en settings).

        Args:
            to_email (str)     : Dirección de email del destinatario.
            subject (str)      : Asunto del correo (sin el prefijo global).
            template_name (str): Nombre del template sin extensión ni ruta.
                                 Ej: 'confirm_email' → templates/emails/confirm_email.html
            context (dict)     : Variables disponibles en el template.

        Returns:
            bool: True si el envío fue exitoso, False si ocurrió un error.
        """
        try:
            # Agregar variables globales del sitio al contexto
            context.update({
                'site_name': self.site_name,
                'site_url': self.site_url,
            })

            # Renderizar el HTML del template con el contexto
            html_content = render_to_string(f'emails/{template_name}.html', context)

            # Generar versión texto plano eliminando etiquetas HTML
            text_content = strip_tags(html_content)

            # Crear el email con ambas versiones (texto plano + HTML)
            email = EmailMultiAlternatives(
                subject=f'{settings.EMAIL_SUBJECT_PREFIX}{subject}',
                body=text_content,
                from_email=self.from_email,
                to=[to_email],
            )
            # Adjuntar la versión HTML como alternativa preferida
            email.attach_alternative(html_content, 'text/html')

            # Enviar el correo mediante el backend SMTP configurado
            email.send()
            logger.info(f'Email enviado exitosamente a {to_email}: {subject}')
            return True

        except Exception as e:
            logger.error(f'Error al enviar email a {to_email}: {str(e)}')
            return False

    def send_welcome_email(self, user):
        """
        Envía el correo de bienvenida a un nuevo usuario general.

        Se llama en dos momentos:
            1. Al registrarse manualmente como usuario (core/views.py → registro_usuario)
            2. Al completar el registro con Google OAuth2 (core/pipeline.py → notify_successful_registration)

        Template: templates/emails/bienvenida.html
        Variables del template: user, site_name, site_url

        Args:
            user (User): Instancia del usuario recién registrado.

        Returns:
            bool: True si el envío fue exitoso.
        """
        context = {
            'user': user,
        }
        return self._send_email(
            to_email=user.email,
            subject=f'¡Bienvenido a LF Carpinter, {user.full_name}! 🪵',
            template_name='bienvenida',
            context=context
        )

    def send_google_registration_email(self, user):
        """
        Envía correo personalizado tras registro con Google (confirmación + bienvenida).

        Nota: Este método genera un token de confirmación aunque Google ya verificó
        el email. Se mantiene por compatibilidad pero el flujo principal de Google
        activa la cuenta directamente sin requerir confirmación adicional.

        Template: templates/emails/registro_google.html
        Variables: user, confirmation_url, expiration_hours, role_label, login_url

        Args:
            user (User): Usuario recién registrado con Google.

        Returns:
            bool: True si el envío fue exitoso.
        """
        token = default_token_generator.make_token(user)
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        confirmation_url = f"{self.site_url}/confirmar-email/{uid}/{token}/"

        role_label = 'Carpintero' if user.role == 'carpenter' else 'Cliente'
        context = {
            'user': user,
            'confirmation_url': confirmation_url,
            'expiration_hours': 24,
            'role_label': role_label,
            'login_url': f"{self.site_url}/login/",
        }
        return self._send_email(
            to_email=user.email,
            subject=f'{user.full_name}, confirma tu cuenta en LF Carpinter',
            template_name='registro_google',
            context=context,
        )

    def send_confirmation_email(self, user, request=None):
        """
        Envía el correo de confirmación de cuenta para registro manual.

        Genera un token seguro usando el generador estándar de Django
        (default_token_generator) con expiración de 24 horas (PASSWORD_RESET_TIMEOUT).

        El enlace de confirmación apunta a la vista confirmar_email en core/urls.py:
            /confirmar-email/<uidb64>/<token>/

        Al hacer clic en el enlace:
            - Se activa la cuenta (is_active = True)
            - Si es usuario general: puede iniciar sesión inmediatamente
            - Si es carpintero: debe esperar aprobación del administrador

        Template: templates/emails/confirm_email.html
        Variables: user, title, confirmation_url, expiration_hours

        Args:
            user (User)        : Usuario cuya cuenta se está confirmando.
            request (HttpRequest): No se usa actualmente pero se mantiene por compatibilidad.

        Returns:
            bool: True si el envío fue exitoso.
        """
        token = default_token_generator.make_token(user)
        uid = urlsafe_base64_encode(force_bytes(user.pk))

        # Construir URL absoluta de confirmación con UID codificado y token
        confirmation_url = f"{self.site_url}/confirmar-email/{uid}/{token}/"

        context = {
            'user': user,
            'title': 'Confirma tu cuenta',
            'confirmation_url': confirmation_url,
            'expiration_hours': 24,
        }
        return self._send_email(
            to_email=user.email,
            subject='Confirma tu cuenta en LF Carpinter',
            template_name='confirm_email',
            context=context
        )

    def send_password_reset_email(self, user, request=None):
        """
        Envía el correo de recuperación de contraseña.

        El enlace generado apunta a la vista restablecer_contrasena en core/urls.py:
            /restablecer-contrasena/<uidb64>/<token>/

        El token expira en 24 horas (PASSWORD_RESET_TIMEOUT en settings.py).

        Template: templates/emails/password_reset.html
        Variables: user, title, reset_url, expiration_hours

        Args:
            user (User)        : Usuario que solicitó el restablecimiento.
            request (HttpRequest): No se usa actualmente pero se mantiene por compatibilidad.

        Returns:
            bool: True si el envío fue exitoso.
        """
        token = default_token_generator.make_token(user)
        uid = urlsafe_base64_encode(force_bytes(user.pk))

        # Construir URL de restablecimiento con token seguro
        reset_url = f"{self.site_url}/restablecer-contrasena/{uid}/{token}/"

        context = {
            'user': user,
            'title': 'Restablece tu contraseña',
            'reset_url': reset_url,
            'expiration_hours': 24,
        }
        return self._send_email(
            to_email=user.email,
            subject='Restablece tu contraseña - LF Carpinter',
            template_name='password_reset',
            context=context
        )

    def send_carpenter_approval_email(self, carpenter):
        """
        Envía notificación al carpintero cuando el administrador aprueba su cuenta.

        Se llama de forma SINCRÓNICA (no en hilo secundario) desde:
            - core/views.py         → Acción 'approve_carpenter' del Dashboard
            - carpinteros/admin.py  → Acción bulk 'aprobar_carpinteros' del Admin Django

        IMPORTANTE: Este método se llama sincrónicamente para evitar problemas
        de conexión a base de datos en hilos secundarios con SQLite.

        Template: templates/emails/carpenter_approved.html
        Variables: user, carpenter, title, login_url, panel_url

        Args:
            carpenter (Carpintero): Instancia del perfil de carpintero aprobado.
                                    Debe tener el user ya cargado (select_related).

        Returns:
            bool: True si el envío fue exitoso.
        """
        context = {
            'user': carpenter.user,
            'carpenter': carpenter,
            'title': '¡Tu cuenta ha sido aprobada!',
            'login_url': f"{self.site_url}/login/",
            'panel_url': f"{self.site_url}/carpinteros/panel/",
        }
        return self._send_email(
            to_email=carpenter.user.email,
            subject='¡Tu cuenta ha sido aprobada! - LF Carpinter',
            template_name='carpenter_approved',
            context=context
        )

    def send_project_status_email(self, solicitud, new_status=None):
        """
        Envía notificación al cliente cuando cambia el estado de su solicitud.

        Los estados del Kanban del proyecto son:
            pending → budgeting → accepted → in_progress → finishing → ready → completed

        Se llama desde carpinteros/views.py al actualizar el estado de una solicitud.

        Template: templates/emails/estado_actualizado.html
        Variables: user, solicitud (incluye get_status_display())

        Args:
            solicitud (SolicitudProyecto): Solicitud cuyo estado cambió.
            new_status (str)             : Nuevo estado (no se usa en template, disponible para extensión).

        Returns:
            bool: True si el envío fue exitoso.
        """
        context = {
            'user': solicitud.user,
            'solicitud': solicitud,
        }
        return self._send_email(
            to_email=solicitud.user.email,
            subject=f'Actualización de tu proyecto: {solicitud.get_status_display()}',
            template_name='estado_actualizado',
            context=context
        )

    def send_new_solicitud_email(self, solicitud):
        """
        Envía notificación al carpintero cuando recibe una nueva solicitud de proyecto.

        Se llama desde carpinteros/views.py al crear una nueva SolicitudProyecto.

        Template: templates/emails/new_solicitud.html
        Variables: user, solicitud, client, title, solicitudes_url

        Args:
            solicitud (SolicitudProyecto): La nueva solicitud recibida.
                                           Debe tener carpenter.user accesible.

        Returns:
            bool: True si el envío fue exitoso.
        """
        context = {
            'user': solicitud.carpenter.user,
            'solicitud': solicitud,
            'client': solicitud.user,
            'title': '¡Tienes una nueva solicitud!',
            'solicitudes_url': f"{self.site_url}/carpinteros/solicitudes/",
        }
        return self._send_email(
            to_email=solicitud.carpenter.user.email,
            subject=f'Nueva solicitud de proyecto - LF Carpinter',
            template_name='new_solicitud',
            context=context
        )

    def send_contact_form_email(self, nombre, email, mensaje):
        """
        Envía al administrador el mensaje recibido desde el formulario de contacto público.

        El destinatario es EMAIL_HOST_USER del settings (el correo SMTP configurado).

        Template: templates/emails/contact_form.html
        Variables: nombre, email, mensaje, title

        Args:
            nombre (str) : Nombre de quien envía el mensaje.
            email (str)  : Email de quien envía el mensaje.
            mensaje (str): Contenido del mensaje de contacto.

        Returns:
            bool: True si el envío fue exitoso.
        """
        context = {
            'nombre': nombre,
            'email': email,
            'mensaje': mensaje,
            'title': 'Nuevo mensaje de contacto',
        }
        # Enviar al correo del administrador configurado en settings
        return self._send_email(
            to_email=settings.EMAIL_HOST_USER or 'admin@lfcarpinter.com',
            subject=f'Nuevo mensaje de contacto de {nombre}',
            template_name='contact_form',
            context=context
        )


# ─── Instancia global del servicio ───────────────────────────────────────────
# Importar esta instancia directamente en lugar de instanciar la clase:
#   from core.email_utils import email_service
email_service = LFEmailService()