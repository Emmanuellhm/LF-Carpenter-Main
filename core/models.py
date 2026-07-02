"""
core/models.py
==============
Define los modelos principales del sistema LF Carpinter:
  - User  : Modelo de usuario personalizado (extiende AbstractUser).
  - Notification : Notificaciones internas del sistema.

Estos modelos son la base sobre la que se construyen las demás aplicaciones.
"""

from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """
    Modelo de usuario personalizado para LF Carpinter.

    Extiende AbstractUser de Django para agregar campos adicionales como
    teléfono, ciudad, avatar y rol. El campo de autenticación principal
    es el email en lugar del username tradicional.

    Roles disponibles:
        - 'user'      : Cliente/usuario general de la plataforma.
        - 'carpenter' : Carpintero registrado (requiere aprobación del admin).
        - 'admin'     : Administrador con acceso al panel de control.
    """

    ROLE_CHOICES = (
        ('user', 'Usuario'),
        ('carpenter', 'Carpintero'),
        ('admin', 'Administrador'),
    )

    # Identificador único y principal de autenticación
    email = models.EmailField('Correo electrónico', unique=True)

    # Nombre completo del usuario (reemplaza first_name + last_name)
    full_name = models.CharField('Nombre completo', max_length=255)

    # Datos de contacto opcionales
    phone = models.CharField('Teléfono', max_length=20, blank=True)
    city = models.CharField('Ciudad', max_length=100, blank=True)

    # Foto de perfil; se sube a la carpeta 'media/avatars/'
    avatar = models.ImageField('Foto de perfil', upload_to='avatars/', null=True, blank=True)

    # Rol del usuario dentro de la plataforma
    role = models.CharField('Rol', max_length=20, choices=ROLE_CHOICES, default='user')

    # Indica si la cuenta está activa; False mientras el email no sea confirmado
    is_active = models.BooleanField('Activo', default=True)

    # Timestamps automáticos
    created_at = models.DateTimeField('Fecha de registro', auto_now_add=True)
    updated_at = models.DateTimeField('Fecha de actualización', auto_now=True)

    # El username es opcional; se rellena automáticamente con el email si no se proporciona
    username = models.CharField(
        'Nombre de usuario',
        max_length=150,
        unique=True,
        blank=True,
        null=True,
        help_text='Nombre de usuario (opcional)'
    )

    # Configurar el email como campo de login principal
    USERNAME_FIELD = 'email'

    # Campos requeridos al crear un superusuario por consola
    REQUIRED_FIELDS = ['full_name', 'username']

    class Meta:
        verbose_name = 'Usuario'
        verbose_name_plural = 'Usuarios'
        # Orden por defecto: los más recientes primero
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.full_name} ({self.email})'

    def save(self, *args, **kwargs):
        """
        Sobreescribe save() para garantizar que el username nunca sea nulo.
        Si el usuario no proporcionó un username, se asigna el email como valor.
        Esto es necesario porque AbstractUser requiere username único.
        """
        if not self.username:
            self.username = self.email
        super().save(*args, **kwargs)

    @property
    def is_carpenter(self):
        """Retorna True si el usuario tiene el rol de carpintero."""
        return self.role == 'carpenter'

    @property
    def is_admin(self):
        """
        Retorna True si el usuario es administrador.
        Considera tanto el rol 'admin' como el flag is_superuser de Django.
        """
        return self.role == 'admin' or self.is_superuser


class Notification(models.Model):
    """
    Modelo para notificaciones internas del sistema.

    Cada notificación pertenece a un usuario y puede ser de distintos tipos
    (mensaje, solicitud, cotización, etc.). Se muestran en el panel de
    notificaciones y se marcan como leídas al hacer clic.

    Se crean programáticamente desde:
        - chat/consumers.py       → Mensajes de chat
        - carpinteros/signals.py  → Actualizaciones de reseñas
        - core/utils/notifications.py → Función centralizada crear_notificacion()
    """

    TYPE_CHOICES = (
        ('tracking', 'Actualización de Tracking'),
        ('quote', 'Nueva Cotización'),
        ('solicitud', 'Nueva Solicitud'),
        ('message', 'Nuevo Mensaje'),
        ('system', 'Aviso del Sistema'),
    )

    # Usuario destinatario de la notificación
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='notifications',
        verbose_name='Usuario'
    )

    # Título corto mostrado en el panel de notificaciones
    title = models.CharField('Título', max_length=255)

    # Cuerpo del mensaje de la notificación
    message = models.TextField('Mensaje')

    # Ruta URL relativa a la que se redirige al hacer clic en la notificación
    link = models.CharField(
        'Enlace de redirección',
        max_length=255,
        blank=True,
        help_text='Ruta URL donde ir al hacer clic'
    )

    # Tipo de notificación (define el ícono/color en la UI)
    notification_type = models.CharField(
        'Tipo',
        max_length=20,
        choices=TYPE_CHOICES,
        default='system'
    )

    # False = no leída (aparece como badge); True = ya fue vista
    is_read = models.BooleanField('Leída', default=False)

    # Timestamp automático de creación
    created_at = models.DateTimeField('Fecha de creación', auto_now_add=True)

    class Meta:
        verbose_name = 'Notificación'
        verbose_name_plural = 'Notificaciones'
        # Las notificaciones más recientes aparecen primero
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} - {self.user.email}"