"""
chat/models.py
==============
Modelos de base de datos para el sistema de chat interno de LF Carpinter.

Permite:
  - ChatRoom: Sala de chat única asociada a cada SolicitudProyecto (relación 1-a-1).
  - Message: Mensaje individual dentro de un ChatRoom, con soporte para texto y/o imágenes.
"""

from django.db import models
from django.conf import settings
from proyectos.models import SolicitudProyecto

class ChatRoom(models.Model):
    """
    Representa una sala de conversación privada vinculada a una solicitud de proyecto.

    Relación:
      - OneToOneField con SolicitudProyecto: Cada solicitud tiene exactamente una sala de chat.
        Si la solicitud se elimina, se borra la sala de chat en cascada (on_delete=models.CASCADE).
    """
    solicitud = models.OneToOneField(
        SolicitudProyecto,
        on_delete=models.CASCADE,
        related_name='chat_room',
        verbose_name='Solicitud Asociada'
    )
    created_at = models.DateTimeField('Fecha de Creación', auto_now_add=True)

    def __str__(self):
        return f"Chat Sala - Solicitud #{self.solicitud.id}"

class Message(models.Model):
    """
    Mensaje enviado por un cliente o un carpintero dentro de una sala de chat.

    Soporte:
      - Contenido de texto ('content').
      - Contenido de imagen ('image'), subido a la carpeta media/chat_images/.
        (Ambos campos son opcionales a nivel de BD, permitiendo enviar solo texto,
         solo imagen, o ambos).

    Meta:
      - Ordenamiento canónico: Ordenado cronológicamente por 'timestamp' ascendente
        para que al cargar el historial aparezca en el orden correcto de envío.
    """
    room = models.ForeignKey(
        ChatRoom,
        on_delete=models.CASCADE,
        related_name='messages',
        verbose_name='Sala de Chat'
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        verbose_name='Remitente'
    )
    content = models.TextField('Contenido', blank=True, null=True)
    image = models.ImageField('Imagen Adjunta', upload_to='chat_images/', blank=True, null=True)
    timestamp = models.DateTimeField('Fecha de Envío', auto_now_add=True)

    class Meta:
        ordering = ['timestamp']
        verbose_name = 'Mensaje'
        verbose_name_plural = 'Mensajes'

    def __str__(self):
        text_preview = self.content[:20] if self.content else "[Imagen]"
        return f"De {self.sender.full_name} en {self.room}: {text_preview}"
