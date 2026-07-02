"""
carpinteros/admin.py
====================
Configuración del panel de administración de Django para el módulo de carpinteros.

Registra los modelos con sus configuraciones de visualización y define
acciones bulk que el administrador puede ejecutar sobre múltiples registros.

Modelos registrados:
    - EspecialidadTag : Gestión del catálogo de especialidades.
    - Carpintero      : Gestión de perfiles (con acciones de aprobación).
    - Portafolio      : Gestión de proyectos del portafolio.
    - Comentario      : Gestión de comentarios en proyectos.

Acciones de administración disponibles para Carpintero:
    - aprobar_carpinteros  : Aprueba la cuenta y envía email de notificación.
    - rechazar_carpinteros : Marca los carpinteros como no aprobados.
"""

from django.contrib import admin
from .models import Carpintero, Portafolio, Comentario, EspecialidadTag


@admin.register(EspecialidadTag)
class EspecialidadTagAdmin(admin.ModelAdmin):
    """
    Admin para el catálogo de especialidades.

    Permite al admin gestionar las especialidades disponibles para
    asignar a carpinteros. Las especialidades se auto-siembran al
    migrar (ver signals.py), pero se pueden agregar/editar aquí.
    """
    list_display = ('nombre', 'icono', 'orden')
    search_fields = ('nombre',)


@admin.register(Carpintero)
class CarpinteroAdmin(admin.ModelAdmin):
    """
    Admin para gestión de perfiles de carpinteros.

    Configuraciones:
        - list_display  : Columnas visibles en el listado.
        - list_filter   : Filtros laterales para filtrar por aprobación, verificación, etc.
        - search_fields : Permite buscar por username, email y especialidades.
        - filter_horizontal: Widget de selección dual para tags M2M.
        - readonly_fields  : Campos de timestamp que no se pueden editar manualmente.
        - actions       : Acciones bulk disponibles en el listado.
    """
    list_display = ('user', 'specialties', 'experience_years', 'is_verified', 'approved', 'created_at')
    list_filter = ('approved', 'is_verified', 'created_at', 'tags_especialidades')
    search_fields = ('user__username', 'user__email', 'specialties')
    filter_horizontal = ('tags_especialidades',)
    readonly_fields = ('created_at', 'updated_at')
    actions = ['aprobar_carpinteros', 'rechazar_carpinteros']

    def aprobar_carpinteros(self, request, queryset):
        """
        Acción bulk: aprobar uno o más carpinteros seleccionados.

        Para cada carpintero en el queryset seleccionado:
            1. Marca approved=True e is_verified=True en el perfil.
            2. Activa la cuenta de usuario (is_active=True).
            3. Envía email de aprobación SI el carpintero no estaba ya aprobado.

        IMPORTANTE: El email se envía de forma SINCRÓNICA (no en hilo secundario)
        para evitar problemas de conexión a base de datos con SQLite en threads.

        Los errores de envío de email se silencian individualmente con try/except
        para que la aprobación de otros carpinteros en el batch no se interrumpa.

        Args:
            request  : HttpRequest de la petición del administrador.
            queryset : QuerySet de carpinteros seleccionados en el admin.
        """
        from core.email_utils import email_service
        count = 0
        for carpintero in queryset:
            # Guardar estado previo para saber si ya estaba aprobado
            was_approved = carpintero.approved

            # Actualizar flags de aprobación y verificación
            carpintero.approved = True
            carpintero.is_verified = True
            carpintero.save()

            # Activar la cuenta del usuario asociado
            carpintero.user.is_active = True
            carpintero.user.save(update_fields=['is_active'])

            # Enviar email de aprobación solo si no estaba ya aprobado
            if not was_approved:
                try:
                    # Envío sincrónico para evitar problemas de thread + SQLite
                    email_service.send_carpenter_approval_email(carpintero)
                except Exception:
                    pass  # No interrumpir la aprobación si el email falla

            count += 1

        self.message_user(
            request,
            f'{count} carpintero(s) aprobado(s) y notificado(s) por email.'
        )

    aprobar_carpinteros.short_description = 'Aprobar carpinteros seleccionados'

    def rechazar_carpinteros(self, request, queryset):
        """
        Acción bulk: rechazar uno o más carpinteros seleccionados.

        Simplemente marca approved=False en todos los carpinteros del queryset.
        No desactiva la cuenta ni envía email de notificación.

        Args:
            request  : HttpRequest de la petición del administrador.
            queryset : QuerySet de carpinteros seleccionados en el admin.
        """
        queryset.update(approved=False)
        self.message_user(
            request,
            f'{queryset.count()} carpinteros rechazados.'
        )

    rechazar_carpinteros.short_description = 'Rechazar carpinteros seleccionados'


@admin.register(Portafolio)
class PortafolioAdmin(admin.ModelAdmin):
    """
    Admin para gestión del portafolio de carpinteros.

    Permite al admin ver y gestionar todos los proyectos del portafolio.
    """
    list_display = ('title', 'carpenter', 'price', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('title', 'description', 'carpenter__user__username')


@admin.register(Comentario)
class ComentarioAdmin(admin.ModelAdmin):
    """
    Admin para gestión de comentarios en proyectos del portafolio.

    Permite moderar comentarios inapropiados o revisar calificaciones.
    """
    list_display = ('proyecto', 'user', 'rating', 'created_at')
    list_filter = ('rating', 'created_at')
    search_fields = ('comment', 'user__username')
