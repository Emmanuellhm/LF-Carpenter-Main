"""
chat/views.py
=============
Vistas del módulo de Chat en tiempo real de LF Carpinter.

Maneja:
  - abrir_chat   : Crea o recupera la sala de chat de una solicitud y redirige al usuario.
  - sala_chat    : Carga el historial de mensajes de la sala y renderiza la interfaz.
  - upload_image : Recibe y procesa imágenes subidas en el chat por AJAX, transmitiéndolas
                   a través del canal del grupo de WebSockets (Django Channels).

Seguridad:
  - Todas las vistas requieren inicio de sesión (@login_required).
  - Valida estrictamente que el usuario autenticado sea el cliente de la solicitud
    o el carpintero asignado; en caso contrario, deniega el acceso con error 403 (PermissionDenied).
"""

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

from .models import ChatRoom
from proyectos.models import SolicitudProyecto


@login_required
def abrir_chat(request, solicitud_id):
    """
    Crea o recupera la sala de chat asociada a una solicitud de proyecto específica.

    Verificación de acceso:
      - Solo el cliente creador de la solicitud o el carpintero asignado pueden ingresar.
      - Si otra persona intenta entrar, se levanta la excepción PermissionDenied (HTTP 403).

    GET: Redirige a la vista 'sala_chat' pasándole el ID de la sala encontrada o creada.
    """
    solicitud = get_object_or_404(SolicitudProyecto, id=solicitud_id)
    
    # Verificar acceso: solo el cliente creador o el carpintero asignado
    is_client = request.user == solicitud.user
    is_carpenter = request.user == solicitud.carpenter.user
    
    if not (is_client or is_carpenter):
        raise PermissionDenied("No tienes acceso a esta sala de chat.")
    
    # Obtener o crear la sala de chat asociada a la solicitud (OneToOneField)
    chat_room, created = ChatRoom.objects.get_or_create(solicitud=solicitud)
    
    return redirect('chat:sala_chat', room_id=chat_room.id)


@login_required
def sala_chat(request, room_id):
    """
    Renderiza la interfaz gráfica del chat.

    Carga:
      - Los mensajes de la base de datos pre-cargando la información del remitente
        (select_related('sender')) para evitar consultas extras (N+1).
      - El objeto de la persona con la que se habla (other_user) para mostrar
        su nombre/avatar en la cabecera.

    Template: templates/chat/sala.html
    """
    chat_room = get_object_or_404(ChatRoom, id=room_id)
    
    # Verificar acceso
    is_client = request.user == chat_room.solicitud.user
    is_carpenter = request.user == chat_room.solicitud.carpenter.user
    
    if not (is_client or is_carpenter):
        raise PermissionDenied("No tienes acceso a esta sala de chat.")
        
    # Identificar la "otra persona" para la interfaz
    if is_client:
        other_user = chat_room.solicitud.carpenter.user
    else:
        other_user = chat_room.solicitud.user
        
    mensajes = chat_room.messages.select_related('sender').all()
    
    context = {
        'room_id': room_id,
        'chat_room': chat_room,
        'other_user': other_user,
        'mensajes': mensajes,
    }
    return render(request, 'chat/sala.html', context)


@login_required
@csrf_exempt
def upload_image(request, room_id):
    """
    Endpoint AJAX para subir imágenes dentro de la sala de chat.

    Seguridad:
      - Valida acceso del usuario actual al chat.
      - @csrf_exempt permite invocar la subida desde llamados Javascript asíncronos.

    Comportamiento:
      - Crea una instancia de Message con la imagen adjunta.
      - Obtiene la capa de canales de Django Channels (get_channel_layer()).
      - Envía el mensaje con la URL de la imagen y los metadatos al grupo de WebSocket
        para que se renderice instantáneamente a todos los miembros de la sala.

    Returns:
        JsonResponse con los datos de éxito o código de error 400/403.
    """
    if request.method == 'POST' and request.FILES.get('image'):
        chat_room = get_object_or_404(ChatRoom, id=room_id)
        
        # Verificar acceso
        is_client = request.user == chat_room.solicitud.user
        is_carpenter = request.user == chat_room.solicitud.carpenter.user
        if not (is_client or is_carpenter):
            return JsonResponse({'error': 'No tienes acceso'}, status=403)
            
        from .models import Message
        image = request.FILES['image']
        msg = Message.objects.create(
            room=chat_room,
            sender=request.user,
            content='',
            image=image
        )
        
        # Enviar notificación en tiempo real a través del WebSocket Group
        from channels.layers import get_channel_layer
        from asgiref.sync import async_to_sync
        
        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)(
            f'chat_{room_id}',
            {
                'type': 'chat_message',
                'message': '',
                'image_url': msg.image.url,
                'sender': request.user.full_name,
                'sender_id': request.user.id,
                'timestamp': msg.timestamp.strftime('%H:%M')
            }
        )
        
        return JsonResponse({
            'success': True,
            'image_url': msg.image.url,
            'timestamp': msg.timestamp.strftime('%H:%M')
        })
    return JsonResponse({'error': 'No image provided'}, status=400)
