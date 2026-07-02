import json

from django.test import TestCase, Client
from django.urls import reverse

from core.models import User, Notification
from carpinteros.models import Carpintero
from proyectos.models import SolicitudProyecto


class CoreViewsTestCase(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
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
            specialties='Muebles',
        )

    def test_health_check(self):
        response = self.client.get(reverse('health_check'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], 'ok')

    def test_home_view_status_code(self):
        response = self.client.get(reverse('home'))
        self.assertEqual(response.status_code, 200)

    def test_explorar_view_status_code(self):
        response = self.client.get(reverse('explorar_carpinteros'))
        self.assertEqual(response.status_code, 200)

    def test_login_view_status_code(self):
        response = self.client.get(reverse('login'))
        self.assertEqual(response.status_code, 200)

    def test_perfil_publico_status_code(self):
        response = self.client.get(
            reverse('perfil_publico_carpintero', args=[self.carpenter.id])
        )
        self.assertEqual(response.status_code, 200)

    def test_static_pages_return_200(self):
        for url_name in ('sobre_nosotros', 'faq', 'contactanos'):
            response = self.client.get(reverse(url_name))
            self.assertEqual(response.status_code, 200, msg=url_name)

    def test_sitemap_returns_200(self):
        response = self.client.get('/sitemap.xml')
        self.assertEqual(response.status_code, 200)

    def test_login_redirects_client_to_panel(self):
        response = self.client.post(
            reverse('login'),
            {'email': 'cliente@example.com', 'password': 'testpassword123'},
        )
        self.assertRedirects(response, reverse('usuarios:panel'))

    def test_carpenter_panel_forbidden_for_client(self):
        self.client.login(email='cliente@example.com', password='testpassword123')
        response = self.client.get(reverse('carpinteros:panel'))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('home'))

    def test_perfil_publico_logs_interaction_when_authenticated(self):
        from contrataciones.models import Interaccion

        self.client.login(email='cliente@example.com', password='testpassword123')
        self.client.get(reverse('perfil_publico_carpintero', args=[self.carpenter.id]))
        self.assertTrue(
            Interaccion.objects.filter(
                user=self.user,
                carpenter=self.carpenter,
                action='viewed',
            ).exists()
        )

    def test_create_solicitud_notifies_carpenter(self):
        self.client.login(email='cliente@example.com', password='testpassword123')
        self.client.post(
            reverse('perfil_publico_carpintero', args=[self.carpenter.id]),
            {
                'titulo': 'Mesa de comedor',
                'descripcion': 'Roble macizo 180x90',
                'presupuesto': '2500000',
            },
        )
        self.assertEqual(SolicitudProyecto.objects.count(), 1)
        self.assertTrue(
            Notification.objects.filter(
                user=self.carpenter_user,
                notification_type='solicitud',
            ).exists()
        )

    def test_marcar_notificacion_leida(self):
        notif = Notification.objects.create(
            user=self.user,
            title='Test',
            message='Mensaje',
        )
        self.client.login(email='cliente@example.com', password='testpassword123')
        response = self.client.post(
            reverse('marcar_notificacion_leida', args=[notif.id])
        )
        self.assertEqual(response.status_code, 200)
        notif.refresh_from_db()
        self.assertTrue(notif.is_read)


class KanbanApiTestCase(TestCase):
    def setUp(self):
        self.client = Client()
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
            experience_years=3,
            approved=True,
        )
        self.solicitud = SolicitudProyecto.objects.create(
            user=self.client_user,
            carpenter=self.carpenter,
            title='Proyecto Kanban',
            description='Detalle del proyecto',
            status='pending',
        )

    def test_kanban_api_updates_status_for_carpenter(self):
        self.client.login(email='carpintero@example.com', password='testpassword123')
        url = reverse(
            'carpinteros:api_actualizar_estado',
            args=[self.solicitud.id],
        )
        response = self.client.post(
            url,
            data=json.dumps({'status': 'budgeting'}),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        self.solicitud.refresh_from_db()
        self.assertEqual(self.solicitud.status, 'budgeting')

    def test_kanban_api_forbidden_for_client(self):
        self.client.login(email='cliente@example.com', password='testpassword123')
        url = reverse(
            'carpinteros:api_actualizar_estado',
            args=[self.solicitud.id],
        )
        response = self.client.post(
            url,
            data=json.dumps({'status': 'budgeting'}),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 403)
