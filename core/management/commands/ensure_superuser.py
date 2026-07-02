"""
Crea o repara el usuario administrador desde SUPERUSER_EMAIL y SUPERUSER_PASSWORD.
Útil en Render (Docker o Python): si el email ya existía por registro con Google,
sincroniza contraseña, activa la cuenta y asigna permisos de admin.
"""
import os

from django.core.management.base import BaseCommand

from core.models import User


class Command(BaseCommand):
    help = 'Crea o actualiza el superusuario definido en variables de entorno'

    def handle(self, *args, **options):
        email = (os.environ.get('SUPERUSER_EMAIL') or '').strip()
        password = os.environ.get('SUPERUSER_PASSWORD') or ''

        if not email or not password:
            self.stdout.write(
                self.style.WARNING(
                    'Omitido: define SUPERUSER_EMAIL y SUPERUSER_PASSWORD en el entorno.'
                )
            )
            return

        user = User.objects.filter(email__iexact=email).first()
        if user is None:
            user = User.objects.create_superuser(
                email=email,
                username=email,
                password=password,
                full_name='Administrador',
                role='admin',
            )
            self.stdout.write(self.style.SUCCESS(f'Superusuario creado: {email}'))
            return

        user.email = email
        user.username = user.username or email
        user.full_name = user.full_name or 'Administrador'
        user.role = 'admin'
        user.is_active = True
        user.is_staff = True
        user.is_superuser = True
        user.set_password(password)
        user.save()
        self.stdout.write(
            self.style.SUCCESS(
                f'Superusuario actualizado (activo, rol admin, contraseña sincronizada): {email}'
            )
        )
