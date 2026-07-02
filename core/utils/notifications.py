import threading

from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from django.urls import reverse

from core.models import Notification


def crear_notificacion(user, title, message, link='', notification_type='system'):
    """
    Crea una notificación en BD y la envía en tiempo real vía WebSocket.
    """
    notif = Notification.objects.create(
        user=user,
        title=title,
        message=message,
        link=link,
        notification_type=notification_type
    )
    
    channel_layer = get_channel_layer()
    if channel_layer:
        # Preparamos los datos para enviar al frontend
        data = {
            'id': notif.id,
            'title': notif.title,
            'message': notif.message,
            'link': notif.link,
            'type': notif.notification_type,
            # Se usa un formato genérico que el JS o la plantilla puedan usar
            'created_at': 'Justo ahora',
        }
        
        async_to_sync(channel_layer.group_send)(
            f"user_{user.id}_notifications",
            {
                "type": "notification_message", # Must match consumer method name replacing underscores if needed (actually it maps exactly)
                "data": data
            }
        )
    return notif


def notify_carpenter_new_solicitud(solicitud):
    """RF15: notificación en app y correo al carpintero por nueva solicitud."""
    from core.email_utils import email_service

    carpenter_user = solicitud.carpenter.user
    link = reverse('carpinteros:detalle_solicitud', args=[solicitud.id])

    crear_notificacion(
        user=carpenter_user,
        title='Nueva solicitud de proyecto',
        message=f'{solicitud.user.full_name} envió: {solicitud.title}',
        link=link,
        notification_type='solicitud',
    )

    threading.Thread(
        target=email_service.send_new_solicitud_email,
        args=(solicitud,),
        daemon=True,
    ).start()
