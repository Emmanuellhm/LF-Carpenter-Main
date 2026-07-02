from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model

from carpinteros.models import Carpintero, Portafolio

User = get_user_model()

DEMO_PASSWORD = 'Demo2026!'


class Command(BaseCommand):
    help = 'Crea usuarios y carpinteros de demostración para la entrega de fase.'

    def _ensure_user(self, email, defaults, password=None):
        """Crea o actualiza un usuario demo garantizando is_active y contraseña correcta."""
        user, created = User.objects.get_or_create(email=email, defaults=defaults)
        # Garantizar siempre activo, staff/superuser si corresponde
        user.is_active = True
        if defaults.get('is_staff'):
            user.is_staff = True
        if defaults.get('is_superuser'):
            user.is_superuser = True
        if defaults.get('role'):
            user.role = defaults['role']
        # Siempre resetear contraseña para evitar hashes corruptos
        user.set_password(password or DEMO_PASSWORD)
        user.save()
        return user, created

    def handle(self, *args, **options):
        # ── Cliente demo ──────────────────────────────────────────────────────
        self._ensure_user(
            'cliente.demo@lfcarpinter.com',
            {
                'username': 'cliente.demo@lfcarpinter.com',
                'full_name': 'María Cliente Demo',
                'role': 'user',
                'city': 'Bogotá',
                'phone': '3001112233',
                'is_active': True,
            },
        )

        # ── Carpintero demo ───────────────────────────────────────────────────
        carpenter_user, created_cu = self._ensure_user(
            'artesano.demo@lfcarpinter.com',
            {
                'username': 'artesano.demo@lfcarpinter.com',
                'full_name': 'Carlos Ebanista Demo',
                'role': 'carpenter',
                'city': 'Medellín',
                'phone': '3004445566',
                'is_active': True,
            },
        )

        # ── Etiquetas de especialidad ─────────────────────────────────────────
        especialidades = [
            ("Muebles a medida", "fa-couch", 1),
            ("Cocinas", "fa-sink", 2),
            ("Puertas y ventanas", "fa-door-open", 3),
            ("Escaleras", "fa-stairs", 4),
            ("Pisos de madera", "fa-border-all", 5),
            ("Closets y armarios", "fa-box-open", 6),
            ("Decks y Terrazas", "fa-square", 7),
            ("Restauración", "fa-toolbox", 8),
            ("Acabados y Barniz", "fa-brush", 9),
            ("Tallado artístico", "fa-palette", 10),
            ("Muebles de oficina", "fa-briefcase", 11),
            ("Marcos y molduras", "fa-crop-alt", 12),
            ("Techos y cielos rasos", "fa-arrow-up", 13),
            ("Muebles de baño", "fa-bath", 14),
            ("Comedores", "fa-utensils", 15),
            ("Alcobas", "fa-bed", 16),
            ("Muebles infantiles", "fa-baby-carriage", 17),
            ("Decoración rústica", "fa-tree", 18),
            ("Madera exterior", "fa-sun", 19),
            ("Estructuras", "fa-warehouse", 20),
        ]

        from carpinteros.models import EspecialidadTag
        for nombre, icono, orden in especialidades:
            EspecialidadTag.objects.get_or_create(
                nombre=nombre,
                defaults={'icono': icono, 'orden': orden}
            )

        # ── Perfil carpintero ─────────────────────────────────────────────────
        carpenter, _ = Carpintero.objects.get_or_create(
            user=carpenter_user,
            defaults={
                'specialties': 'Muebles a medida, restauración',
                'experience_years': 12,
                'description': 'Ebanistería artesanal con acabados premium.',
                'approved': True,
            },
        )
        if not carpenter.approved:
            carpenter.approved = True
            carpenter.save(update_fields=['approved'])

        tags_para_carpintero = EspecialidadTag.objects.filter(
            nombre__in=["Muebles a medida", "Restauración"]
        )
        carpenter.tags_especialidades.set(tags_para_carpintero)

        Portafolio.objects.get_or_create(
            carpenter=carpenter,
            title='Mesa de comedor en roble',
            defaults={
                'description': 'Mesa 180x90 cm, barniz mate natural.',
                'price': 3500000,
            },
        )

        # ── Admin demo ────────────────────────────────────────────────────────
        self._ensure_user(
            'admin.demo@lfcarpinter.com',
            {
                'username': 'admin.demo@lfcarpinter.com',
                'full_name': 'Admin Demo',
                'role': 'admin',
                'is_staff': True,
                'is_superuser': True,
                'is_active': True,
            },
        )

        # ── AdminLF (usuario admin personalizado del proyecto) ─────────────────
        adminlf, _ = User.objects.get_or_create(
            email='adminlf@lfcarpinter.com',
            defaults={
                'username': 'AdminLF',
                'full_name': 'AdminLF',
                'role': 'admin',
                'is_staff': True,
                'is_superuser': True,
                'is_active': True,
            },
        )
        adminlf.is_active = True
        adminlf.is_staff = True
        adminlf.is_superuser = True
        adminlf.role = 'admin'
        adminlf.set_password('admincarpenter2026')
        adminlf.save()

        self.stdout.write(self.style.SUCCESS('OK Datos de demo listos.'))
        self.stdout.write(f'  Cliente:    cliente.demo@lfcarpinter.com  / {DEMO_PASSWORD}')
        self.stdout.write(f'  Carpintero: artesano.demo@lfcarpinter.com / {DEMO_PASSWORD}')
        self.stdout.write(f'  Admin demo: admin.demo@lfcarpinter.com    / {DEMO_PASSWORD}')
        self.stdout.write(f'  AdminLF:    adminlf@lfcarpinter.com       / admincarpenter2026')
