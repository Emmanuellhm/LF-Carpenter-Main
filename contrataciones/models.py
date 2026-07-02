"""
contrataciones/models.py
========================
Modelos del módulo de contrataciones y trazabilidad para LF Carpinter.

Este módulo registra el comportamiento de los usuarios, los logs de actividad,
los intentos fallidos de login y la trazabilidad de acciones administrativas.

Modelos definidos:
    - Interaccion    : Registro de interacciones usuario ↔ carpintero (ver perfil, contactar, etc.).
    - ActivityLog    : Log general de actividades del sistema.
    - FailedLogin    : Registro de intentos fallidos de autenticación.
    - Traceability   : Trazabilidad detallada de acciones con valores anteriores/nuevos.
    - UserBehavior   : Comportamiento granular del usuario en la plataforma.
    - UserPreference : Preferencias personalizadas del usuario.

Propósito:
    Estos modelos permiten al administrador auditar el uso del sistema,
    detectar patrones de comportamiento y gestionar la seguridad de la plataforma.
"""

from django.db import models
from core.models import User
from carpinteros.models import Carpintero


class Interaccion(models.Model):
    """
    Registro de interacciones de usuarios con perfiles de carpinteros.

    Captura qué acciones realizó un usuario sobre un carpintero específico.
    Útil para analíticas de uso y para mostrar estadísticas al carpintero.

    Tipos de acción:
        'viewed'    : El usuario visitó el perfil del carpintero.
        'contacted' : El usuario envió una solicitud o mensaje al carpintero.
        'saved'     : El usuario guardó el perfil del carpintero como favorito.
    """
    ACTION_CHOICES = (
        ('viewed',    'Visualizó perfil'),
        ('contacted', 'Contactó'),
        ('saved',     'Guardó perfil'),
    )

    # Usuario que realizó la acción
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='interacciones')

    # Carpintero sobre el que se realizó la acción
    carpenter = models.ForeignKey(Carpintero, on_delete=models.CASCADE, related_name='interacciones')

    # Tipo de interacción registrada
    action = models.CharField('Acción', max_length=20, choices=ACTION_CHOICES)

    # Timestamp automático de la interacción
    created_at = models.DateTimeField('Fecha', auto_now_add=True)

    class Meta:
        verbose_name = 'Interacción'
        verbose_name_plural = 'Interacciones'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user.username} - {self.action} - {self.carpenter.user.username}'


class ActivityLog(models.Model):
    """
    Registro general de actividad del sistema.

    Log de alto nivel que captura acciones importantes de usuarios y del sistema.
    Incluye la dirección IP y el User-Agent para auditoría de seguridad.

    El usuario puede ser None si el registro es del sistema (sin usuario asociado).
    """
    # Usuario que realizó la acción (None si es una acción del sistema)
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='activity_logs'
    )

    # Tipo de acción en formato texto. Ej: 'login', 'logout', 'profile_update'
    action_type = models.CharField('Tipo de acción', max_length=100)

    # Descripción detallada de la acción
    description = models.TextField('Descripción', blank=True)

    # Dirección IP desde donde se realizó la acción
    ip_address = models.GenericIPAddressField('Dirección IP', null=True, blank=True)

    # Navegador y sistema operativo del usuario (para análisis)
    user_agent = models.TextField('User Agent', blank=True)

    created_at = models.DateTimeField('Fecha', auto_now_add=True)

    class Meta:
        verbose_name = 'Registro de actividad'
        verbose_name_plural = 'Registros de actividad'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.action_type} - {self.user}'


class FailedLogin(models.Model):
    """
    Registro de intentos fallidos de inicio de sesión.

    Permite detectar ataques de fuerza bruta o intentos de acceso no autorizado.
    Guarda el email intentado (puede ser uno que no existe) y la IP del intento.

    El usuario puede ser None si el email intentado no existe en el sistema.
    """
    # Usuario al que se intentó acceder (None si el email no existe)
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='failed_logins'
    )

    # Email que se intentó usar (puede no existir en BD)
    email_attempted = models.CharField('Email intentado', max_length=100, blank=True)

    # IP desde donde se realizó el intento fallido
    ip_address = models.GenericIPAddressField('Dirección IP', null=True, blank=True)

    user_agent = models.TextField('User Agent', blank=True)

    # Motivo del fallo. Ej: 'wrong_password', 'inactive_account', 'not_found'
    fail_reason = models.CharField('Motivo del fallo', max_length=100, blank=True)

    attempt_time = models.DateTimeField('Hora del intento', auto_now_add=True)

    class Meta:
        verbose_name = 'Login fallido'
        verbose_name_plural = 'Logins fallidos'
        ordering = ['-attempt_time']

    def __str__(self):
        return f'Intento fallido - {self.email_attempted}'


class Traceability(models.Model):
    """
    Trazabilidad detallada de acciones en el sistema.

    Registro de auditoría que captura quién realizó una acción, sobre quién,
    en qué tabla, y cuáles fueron los valores anteriores y nuevos.

    Útil para auditorías de cumplimiento y para revertir cambios erróneos.

    Ejemplo de uso:
        Traceability(
            action_type='approve_carpenter',
            performed_by=admin_user,
            affected_user=carpenter_user,
            affected_table='carpinteros_carpintero',
            affected_id=carpintero.id,
            old_value='approved: False',
            new_value='approved: True',
            authority_level='admin'
        )
    """
    AUTHORITY_CHOICES = (
        ('user',      'Usuario'),
        ('carpenter', 'Carpintero'),
        ('admin',     'Administrador'),
    )

    # Tipo de acción realizada. Ej: 'approve_carpenter', 'delete_portafolio'
    action_type = models.CharField('Tipo de acción', max_length=100)

    # Quién realizó la acción
    performed_by = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='actions_performed'
    )

    # Usuario afectado por la acción (puede ser None para acciones sin destinatario)
    affected_user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='actions_received'
    )

    # Nombre de la tabla de BD afectada
    affected_table = models.CharField('Tabla afectada', max_length=50, blank=True)

    # ID del registro afectado en la tabla
    affected_id = models.IntegerField('ID afectado', null=True, blank=True)

    # Valor o estado anterior al cambio (texto libre para flexibilidad)
    old_value = models.TextField('Valor anterior', blank=True)

    # Valor o estado nuevo después del cambio
    new_value = models.TextField('Valor nuevo', blank=True)

    # Nivel de autoridad de quien realizó la acción
    authority_level = models.CharField(
        'Nivel de autoridad',
        max_length=20,
        choices=AUTHORITY_CHOICES,
        default='user'
    )

    created_at = models.DateTimeField('Fecha', auto_now_add=True)

    class Meta:
        verbose_name = 'Trazabilidad'
        verbose_name_plural = 'Trazabilidad'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.action_type} por {self.performed_by}'


class UserBehavior(models.Model):
    """
    Registro granular del comportamiento del usuario en la plataforma.

    Permite analizar cómo los usuarios interactúan con el sistema:
    qué perfiles ven, cuánto tiempo pasan, qué buscan, qué filtros usan.

    Los datos de acción (action_data) son un JSONField flexible para
    guardar parámetros adicionales específicos de cada tipo de comportamiento.
    Ej: {'query': 'sillas de madera', 'filters': {'city': 'Bogotá'}}

    La duración (duration_seconds) permite saber cuánto tiempo pasó
    el usuario en una sección específica.
    """
    BEHAVIOR_CHOICES = (
        ('view_profile',    'Ver perfil'),
        ('view_portfolio',  'Ver portafolio'),
        ('send_request',    'Enviar solicitud'),
        ('leave_review',    'Dejar reseña'),
        ('search',          'Búsqueda'),
        ('filter',          'Filtro'),
        ('click_whatsapp',  'Click WhatsApp'),
        ('visit_certified', 'Visitar certificado'),
    )
    TARGET_CHOICES = (
        ('carpenter',  'Carpintero'),
        ('portfolio',  'Portafolio'),
        ('request',    'Solicitud'),
        ('review',     'Reseña'),
        ('search',     'Búsqueda'),
    )

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='behaviors')

    # Tipo de acción realizada por el usuario
    behavior_type = models.CharField('Tipo de comportamiento', max_length=30, choices=BEHAVIOR_CHOICES)

    # Tipo de objeto sobre el que se realizó la acción
    target_type = models.CharField('Tipo objetivo', max_length=20, choices=TARGET_CHOICES)

    # ID del objeto específico (carpintero, portafolio, etc.)
    target_id = models.IntegerField('ID objetivo', null=True, blank=True)

    # Datos adicionales en formato JSON (parámetros de búsqueda, filtros, etc.)
    action_data = models.JSONField('Datos de acción', null=True, blank=True)

    # Tiempo que el usuario pasó en la sección (en segundos)
    duration_seconds = models.IntegerField('Duración (s)', null=True, blank=True)

    occurred_at = models.DateTimeField('Fecha', auto_now_add=True)

    class Meta:
        verbose_name = 'Comportamiento de usuario'
        verbose_name_plural = 'Comportamientos de usuario'
        ordering = ['-occurred_at']

    def __str__(self):
        return f'{self.user.username} - {self.behavior_type}'


class UserPreference(models.Model):
    """
    Preferencias personalizadas de un usuario.

    Relacionado 1:1 con User. Permite guardar las preferencias del usuario
    para personalizar su experiencia en la plataforma.

    Actualmente almacena:
        - preferred_materials  : Materiales de madera preferidos (texto libre).
        - preferred_styles     : Estilos de muebles o decoración preferidos.
        - notifications_enabled: Si desea recibir notificaciones del sistema.

    Se accede desde el usuario como: user.preferences
    """
    # Usuario al que pertenecen estas preferencias (1:1)
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='preferences')

    # Materiales favoritos. Ej: 'Roble, Pino, MDF'
    preferred_materials = models.CharField('Materiales preferidos', max_length=255, blank=True)

    # Estilos favoritos. Ej: 'Moderno, Rústico, Minimalista'
    preferred_styles = models.CharField('Estilos preferidos', max_length=255, blank=True)

    # Controla si el usuario recibe notificaciones internas del sistema
    notifications_enabled = models.BooleanField('Notificaciones habilitadas', default=True)

    created_at = models.DateTimeField('Fecha de creación', auto_now_add=True)
    updated_at = models.DateTimeField('Fecha de actualización', auto_now=True)

    class Meta:
        verbose_name = 'Preferencia de usuario'
        verbose_name_plural = 'Preferencias de usuario'

    def __str__(self):
        return f'Preferencias de {self.user.username}'
