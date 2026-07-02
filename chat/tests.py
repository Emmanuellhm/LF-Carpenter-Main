from django.test import TestCase

from core.models import User
from carpinteros.models import Carpintero
from proyectos.models import SolicitudProyecto
from chat.models import ChatRoom, Message


class ChatModelsTestCase(TestCase):
    def setUp(self):
        self.client_user = User.objects.create_user(
            username='cliente@example.com',
            email='cliente@example.com',
            password='testpassword123',
            full_name='Cliente Test',
            role='user',
        )
        self.carpenter_user = User.objects.create_user(
            username='carpintero@example.com',
            email='carpintero@example.com',
            password='testpassword123',
            full_name='Carpintero Test',
            role='carpenter',
        )
        self.carpenter = Carpintero.objects.create(
            user=self.carpenter_user,
            experience_years=5,
            approved=True,
        )
        self.solicitud = SolicitudProyecto.objects.create(
            user=self.client_user,
            carpenter=self.carpenter,
            title='Mesa de centro',
            description='Mesa de roble 120x60cm',
            status='pending',
        )

    def test_chat_room_creation(self):
        room = ChatRoom.objects.create(solicitud=self.solicitud)
        self.assertEqual(room.solicitud.title, 'Mesa de centro')
        self.assertIn(str(self.solicitud.id), str(room))

    def test_message_creation(self):
        room = ChatRoom.objects.create(solicitud=self.solicitud)
        msg = Message.objects.create(
            room=room,
            sender=self.client_user,
            content='Hola, ¿cuándo podrías empezar?',
        )
        self.assertEqual(msg.content, 'Hola, ¿cuándo podrías empezar?')
        self.assertEqual(msg.sender, self.client_user)
