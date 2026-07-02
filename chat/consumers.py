"""
chat/consumers.py
=================
WebSocket Consumer para el chat en tiempo real de LF Carpinter.

Usa Django Channels con AsyncWebsocketConsumer para manejar conexiones
WebSocket de forma asíncrona. Cada sala de chat corresponde a una
SolicitudProyecto específica, y solo los dos participantes (cliente
y carpintero) tienen acceso a ella.

Canal de Django Channels:
    - Cada sala tiene un nombre de grupo: 'chat_{room_id}'
    - Los mensajes se envían al grupo y todos los conectados los reciben

Capa de canales (CHANNEL_LAYERS en settings.py):
    - Desarrollo : InMemoryChannelLayer (sin Redis)
    - Producción : RedisChannelLayer (configurado con REDIS_URL en .env)
"""

import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from .models import ChatRoom, Message
from django.contrib.auth import get_user_model

User = get_user_model()


class ChatConsumer(AsyncWebsocketConsumer):
    """
    Consumer WebSocket para el chat en tiempo real.

    Gestiona el ciclo de vida completo de una conexión WebSocket:
        connect()    → Valida acceso y une al grupo de la sala
        disconnect() → Sale del grupo al cerrar la conexión
        receive()    → Recibe mensaje, lo guarda en BD y lo retransmite al grupo
        chat_message() → Enviado por el grupo a todos los conectados
    """

    async def connect(self):
        """
        Maneja la conexión inicial WebSocket.

        Pasos:
            1. Extrae el room_name desde la URL (configurada en routing.py)
            2. Verifica que el usuario esté autenticado
            3. Verifica que el usuario tenga acceso a la sala (cliente o carpintero)
            4. Une el canal al grupo de la sala
            5. Acepta la conexión WebSocket

        Si el usuario es anónimo o no tiene acceso, cierra la conexión.
        """
        # Extraer ID de sala desde la URL: /ws/chat/<room_name>/
        self.room_name = self.scope['url_route']['kwargs']['room_name']
        self.room_group_name = f'chat_{self.room_name}'
        self.user = self.scope['user']

        # Rechazar conexiones de usuarios no autenticados
        if self.user.is_anonymous:
            await self.close()
            return

        # Verificar que el usuario pertenece a esta sala (cliente o carpintero)
        has_access = await self.check_room_access(self.room_name, self.user)
        if not has_access:
            await self.close()
            return

        # Agregar este canal al grupo de la sala (para broadcast)
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )

        # Aceptar la conexión WebSocket
        await self.accept()

    async def disconnect(self, close_code):
        """
        Maneja la desconexión del WebSocket.

        Elimina el canal del grupo de la sala para que no reciba
        más mensajes broadcast. Verifica que room_group_name exista
        para evitar errores si la conexión falló antes de connect().

        Args:
            close_code (int): Código de cierre WebSocket (1000=normal, etc.)
        """
        if hasattr(self, 'room_group_name'):
            await self.channel_layer.group_discard(
                self.room_group_name,
                self.channel_name
            )

    async def receive(self, text_data):
        """
        Maneja la recepción de un mensaje desde el WebSocket del cliente.

        Pasos:
            1. Parsea el JSON recibido
            2. Valida que el mensaje no esté vacío
            3. Guarda el mensaje en la base de datos
            4. Envía el mensaje al grupo de la sala (broadcast a todos los conectados)
            5. Crea una notificación para el destinatario

        El formato esperado del JSON enviado desde el frontend:
            {"message": "Hola, ¿cómo estás?"}

        Args:
            text_data (str): JSON en formato string recibido del WebSocket.
        """
        text_data_json = json.loads(text_data)
        message = text_data_json.get('message', '')

        # Ignorar mensajes vacíos o que solo contienen espacios
        if message.strip() == '':
            return

        # Guardar el mensaje en la base de datos (operación sync → async)
        saved_msg = await self.save_message(self.room_name, self.user, message)

        # Enviar el mensaje al grupo de la sala para broadcast a todos
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                'type': 'chat_message',     # Llama al método chat_message() en cada consumer
                'message': message,
                'sender': self.user.full_name,
                'sender_id': self.user.id,
                'timestamp': saved_msg.timestamp.strftime('%H:%M')
            }
        )

        # Notificar al destinatario si no está conectado en la sala
        await self.notify_recipient(self.room_name, self.user, message)

    async def chat_message(self, event):
        """
        Recibe un mensaje del grupo y lo reenvía al WebSocket del cliente.

        Este método es llamado automáticamente por Django Channels cuando
        el grupo envía un evento de tipo 'chat_message' (ver receive()).

        El frontend recibe el JSON y renderiza el mensaje en la UI.

        Args:
            event (dict): Datos del mensaje enviado por el grupo.
                          Incluye: message, sender, sender_id, timestamp.
        """
        message = event['message']
        image_url = event.get('image_url', None)
        sender = event['sender']
        sender_id = event['sender_id']
        timestamp = event['timestamp']

        # Enviar el mensaje JSON al WebSocket del cliente
        await self.send(text_data=json.dumps({
            'message': message,
            'image_url': image_url,
            'sender': sender,
            'sender_id': sender_id,
            'timestamp': timestamp
        }))

    @database_sync_to_async
    def check_room_access(self, room_id, user):
        """
        Verifica que el usuario tenga acceso a la sala de chat.

        La sala pertenece a una SolicitudProyecto. Solo el cliente
        (solicitud.user) y el carpintero (solicitud.carpenter.user)
        pueden conectarse.

        Usa select_related para cargar las relaciones en una sola consulta.

        Args:
            room_id (str): ID de la sala (ChatRoom.pk).
            user (User)  : Usuario que intenta conectarse.

        Returns:
            bool: True si el usuario es el cliente o el carpintero de la solicitud.
        """
        try:
            room = ChatRoom.objects.select_related(
                'solicitud__user',
                'solicitud__carpenter__user'
            ).get(id=room_id)

            is_client = user == room.solicitud.user
            is_carpenter = user == room.solicitud.carpenter.user
            return is_client or is_carpenter
        except ChatRoom.DoesNotExist:
            return False

    @database_sync_to_async
    def save_message(self, room_id, user, content):
        """
        Guarda un mensaje en la base de datos.

        Decorado con @database_sync_to_async para que operaciones ORM
        síncronas puedan ejecutarse desde el contexto async del consumer.

        Args:
            room_id (str) : ID de la sala (ChatRoom.pk).
            user (User)   : Usuario que envía el mensaje.
            content (str) : Contenido del mensaje.

        Returns:
            Message: Instancia del mensaje guardado (con timestamp).
        """
        room = ChatRoom.objects.get(id=room_id)
        return Message.objects.create(room=room, sender=user, content=content)

    @database_sync_to_async
    def notify_recipient(self, room_id, sender, message_text):
        """
        Crea una notificación interna para el destinatario del mensaje.

        Determina quién es el destinatario (el que NO envió el mensaje)
        y crea una Notification en la BD con un preview del mensaje.

        Usa crear_notificacion() de core/utils/notifications.py
        para centralizar la lógica de creación de notificaciones.

        El preview del mensaje se trunca a 60 caracteres para la UI.

        Si algo falla (sala no existe, error de BD), el error se silencia
        para no interrumpir el flujo del chat.

        Args:
            room_id (str)      : ID de la sala de chat.
            sender (User)      : Usuario que envió el mensaje.
            message_text (str) : Texto completo del mensaje enviado.
        """
        from core.utils.notifications import crear_notificacion
        try:
            room = ChatRoom.objects.select_related(
                'solicitud__user',
                'solicitud__carpenter__user'
            ).get(id=room_id)

            solicitud = room.solicitud

            # El destinatario es el participante que NO envió el mensaje
            recipient = (
                solicitud.user
                if sender == solicitud.carpenter.user
                else solicitud.carpenter.user
            )

            # Truncar el preview del mensaje a 60 caracteres
            preview = message_text[:60] + ('…' if len(message_text) > 60 else '')

            crear_notificacion(
                user=recipient,
                title=f"💬 Nuevo mensaje de {sender.full_name}",
                message=preview,
                link=f"/chat/sala/{room_id}/",
                notification_type='message'
            )
        except Exception:
            pass  # No bloquear el chat si la notificación falla
