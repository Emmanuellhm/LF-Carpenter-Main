"""
core/context_processors.py
===========================
Context processors globales de LF Carpinter.

Los context processors son funciones que se ejecutan en CADA petición HTTP
y agregan variables al contexto de TODAS las plantillas automáticamente.

Se configuran en settings.py bajo:
    TEMPLATES[0]['OPTIONS']['context_processors']

Processors registrados:
    - notificaciones_globales : Inyecta el conteo y lista de notificaciones no leídas.
"""

from .models import Notification


def notificaciones_globales(request):
    """
    Inyecta datos de notificaciones en el contexto global de todas las plantillas.

    Solo se ejecuta para usuarios autenticados. Para usuarios anónimos,
    retorna contadores en cero y listas vacías.

    Variables disponibles en TODAS las plantillas:
        - notificaciones_unread_count (int)  : Número de notificaciones no leídas.
                                               Se usa para el badge rojo en el navbar.
        - notificaciones_latest (QuerySet)   : Las últimas 10 notificaciones no leídas,
                                               ordenadas de más reciente a más antigua.
                                               Se usan en el dropdown del navbar.

    Rendimiento:
        Se realizan 2 consultas SQL por petición autenticada:
            1. COUNT para el badge
            2. SELECT LIMIT 10 para el dropdown
        Ambas están indexadas por user y is_read para eficiencia.

    Args:
        request (HttpRequest): Petición HTTP actual.

    Returns:
        dict: Contexto con variables de notificaciones para las plantillas.
    """
    if request.user.is_authenticated:
        # Contar notificaciones no leídas para el badge del navbar
        unread_count = request.user.notifications.filter(is_read=False).count()

        # Obtener las últimas 10 notificaciones no leídas para el dropdown
        latest_notifications = (
            request.user.notifications
            .filter(is_read=False)
            .order_by('-created_at')[:10]
        )

        return {
            'notificaciones_unread_count': unread_count,
            'notificaciones_latest': latest_notifications,
        }

    # Usuario no autenticado: retornar valores vacíos para evitar errores en templates
    return {
        'notificaciones_unread_count': 0,
        'notificaciones_latest': [],
    }
