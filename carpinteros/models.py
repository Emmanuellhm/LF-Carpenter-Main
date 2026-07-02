"""
carpinteros/models.py
=====================
Modelos del módulo de carpinteros para LF Carpinter.

Modelos definidos:
    - EspecialidadTag  : Catálogo de especialidades disponibles (con ícono y orden).
    - Carpintero       : Perfil profesional de un carpintero; relacionado 1:1 con User.
    - Portafolio       : Proyectos/trabajos del carpintero con imagen y precio.
    - Comentario       : Comentarios y calificaciones en proyectos del portafolio.
    - Certificacion    : Certificaciones profesionales del carpintero.
    - Review           : Reseñas de clientes hacia carpinteros (con rating 1-5).

Relaciones principales:
    User (1) ──── (1) Carpintero ──── (N) Portafolio ──── (N) Comentario
                       │
                       └──── (N) Certificacion
                       └──── (N) Review  ←──── User (N)
                       └──── (M:N) EspecialidadTag
"""

from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from core.models import User


class EspecialidadTag(models.Model):
    """
    Catálogo de especialidades disponibles para carpinteros.

    Funciona como un sistema de etiquetas (tags) que se asignan al perfil
    del carpintero para facilitar filtrados y búsquedas. Se auto-siembran
    las 20 especialidades estándar al correr migraciones (ver signals.py).

    Campos:
        nombre : Nombre de la especialidad (único). Ej: 'Muebles a medida'.
        icono  : Clase de Font Awesome sin 'fa-'. Ej: 'fa-couch'.
        orden  : Número entero para ordenar las especialidades en la UI.
    """
    nombre = models.CharField('Nombre', max_length=100, unique=True)
    icono = models.CharField('Ícono FontAwesome', max_length=50, default='fa-hammer')
    orden = models.IntegerField('Orden', default=0)

    class Meta:
        verbose_name = 'Etiqueta de Especialidad'
        verbose_name_plural = 'Etiquetas de Especialidades'
        ordering = ['orden', 'nombre']

    def __str__(self):
        return self.nombre


class Carpintero(models.Model):
    """
    Perfil profesional de un carpintero.

    Cada usuario con role='carpenter' tiene exactamente un Carpintero asociado
    a través de una relación OneToOne. El perfil se crea al momento del registro
    (manual o vía Google OAuth2).

    Flujo de aprobación:
        1. El carpintero se registra → approved=False, is_active=False
        2. Confirma su email → is_active=True, pero approved sigue en False
        3. El administrador aprueba desde el Dashboard → approved=True, is_active=True
        4. El carpintero recibe email de aprobación y puede iniciar sesión.

    Campos clave:
        user           : Usuario base (related_name='perfil_carpintero').
        specialties    : Texto libre de especialidades (para búsqueda y display).
        tags_especialidades: Tags M2M del catálogo EspecialidadTag.
        hoja_vida      : PDF del currículum (obligatorio en el registro manual).
        approved       : True cuando el admin aprueba el perfil.
        is_verified    : True cuando el admin verifica los documentos.
        rating_avg     : Promedio calculado automáticamente desde las Reviews.
                         Se actualiza mediante señales en signals.py.
    """
    # Relación 1:1 con el usuario base; al borrar el User se borra el Carpintero
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='perfil_carpintero'
    )

    # Especialidad principal en texto libre (también se usan tags M2M)
    specialties = models.CharField('Especialidades', max_length=255, blank=True)

    # Etiquetas del catálogo (para filtrado avanzado en la plataforma)
    tags_especialidades = models.ManyToManyField(
        EspecialidadTag,
        blank=True,
        related_name='carpinteros',
        verbose_name='Etiquetas de especialidad'
    )

    # Años de experiencia profesional declarados por el carpintero
    experience_years = models.IntegerField('Años de experiencia', default=0)

    # Descripción libre del carpintero (bio, especialidades, forma de trabajo)
    description = models.TextField('Descripción', blank=True)

    # URL externa del portafolio (sitio web, Behance, Instagram, etc.)
    portfolio_url = models.URLField('URL Portafolio', blank=True)

    # Archivo de hoja de vida/CV (obligatorio para registro manual)
    # Se sube a la carpeta media/cvs/
    hoja_vida = models.FileField('Hoja de vida', upload_to='cvs/', blank=True, null=True)

    # Flag de verificación documental (el admin revisó los documentos)
    is_verified = models.BooleanField('Verificado', default=False)

    # Flag de aprobación (el admin autorizó al carpintero para operar)
    approved = models.BooleanField('Aprobado', default=False)

    # Metadatos de la aprobación (quién aprobó y cuándo)
    approved_at = models.DateTimeField('Fecha aprobación', null=True, blank=True)
    approved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='carpinteros_aprobados'
    )

    # Promedio de calificación calculado automáticamente por la señal update_carpintero_rating
    rating_avg = models.DecimalField(
        'Calificación promedio',
        max_digits=3,
        decimal_places=1,
        null=True,
        blank=True
    )

    # Presupuesto base referencial del carpintero (en pesos COP)
    budget_range = models.DecimalField(
        'Presupuesto base',
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True
    )

    # Timestamps automáticos
    created_at = models.DateTimeField('Fecha de registro', auto_now_add=True)
    updated_at = models.DateTimeField('Fecha de actualización', auto_now=True)

    class Meta:
        verbose_name = 'Carpintero'
        verbose_name_plural = 'Carpinteros'

    def __str__(self):
        return f'{self.user.username} - {self.specialties or "Carpintero"}'

    @property
    def is_approved(self):
        """Alias de conveniencia que retorna el estado de aprobación."""
        return self.approved


class Portafolio(models.Model):
    """
    Proyecto individual del portafolio de un carpintero.

    Representa un trabajo realizado o en exhibición. Cada entrada
    incluye una imagen, descripción, título y precio referencial.

    Acceso desde el carpintero: carpintero.portafolio.all()
    (usando related_name='portafolio')
    """
    # Carpintero dueño de este proyecto
    carpenter = models.ForeignKey(
        Carpintero,
        on_delete=models.CASCADE,
        related_name='portafolio'
    )

    title = models.CharField('Título', max_length=255)
    description = models.TextField('Descripción')

    # Imagen del proyecto; se sube a media/portafolio/
    image = models.ImageField('Imagen', upload_to='portafolio/')

    # Precio referencial del trabajo en pesos COP
    price = models.DecimalField('Precio', max_digits=12, decimal_places=2, default=0)

    created_at = models.DateTimeField('Fecha de creación', auto_now_add=True)

    class Meta:
        verbose_name = 'Proyecto de portafolio'
        verbose_name_plural = 'Portafolios'

    def __str__(self):
        return self.title


class Comentario(models.Model):
    """
    Comentario/calificación en un proyecto del portafolio.

    Permite a los usuarios dejar opiniones sobre trabajos específicos.
    El usuario puede ser None si fue eliminado (SET_NULL).
    """
    # Proyecto al que pertenece este comentario
    proyecto = models.ForeignKey(
        Portafolio,
        on_delete=models.CASCADE,
        related_name='comentarios'
    )

    # Usuario que comenta; None si el usuario fue eliminado
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)

    comment = models.TextField('Comentario')

    # Calificación numérica (por defecto 5 estrellas)
    rating = models.IntegerField('Calificación', default=5)

    created_at = models.DateTimeField('Fecha', auto_now_add=True)

    class Meta:
        verbose_name = 'Comentario'
        verbose_name_plural = 'Comentarios'
        ordering = ['-created_at']

    def __str__(self):
        return f'Comentario en {self.proyecto.title}'


class Certificacion(models.Model):
    """
    Certificación profesional de un carpintero.

    Permite documentar cursos, diplomas o reconocimientos obtenidos.
    El administrador puede marcar una certificación como verified=True.
    """
    # Carpintero al que pertenece la certificación
    carpenter = models.ForeignKey(
        Carpintero,
        on_delete=models.CASCADE,
        related_name='certificaciones'
    )

    name = models.CharField('Nombre', max_length=100)

    # Entidad o institución que emitió la certificación
    issuer = models.CharField('Emisor', max_length=100, blank=True)

    issued_date = models.DateField('Fecha de emisión', null=True, blank=True)

    # True si el admin verificó que la certificación es auténtica
    verified = models.BooleanField('Verificada', default=False)

    created_at = models.DateTimeField('Fecha de creación', auto_now_add=True)
    updated_at = models.DateTimeField('Fecha de actualización', auto_now=True)

    class Meta:
        verbose_name = 'Certificación'
        verbose_name_plural = 'Certificaciones'

    def __str__(self):
        return f'{self.name} - {self.carpenter.user.full_name}'


class Review(models.Model):
    """
    Reseña de un cliente hacia un carpintero.

    El rating se valida entre 1 y 5 estrellas mediante validators de Django.
    Cada vez que se crea, edita o elimina una Review, la señal
    update_carpintero_rating (en signals.py) recalcula automáticamente
    el promedio (rating_avg) del carpintero.
    """
    # Usuario que escribe la reseña
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reviews')

    # Carpintero evaluado
    carpenter = models.ForeignKey(Carpintero, on_delete=models.CASCADE, related_name='reviews')

    # Calificación de 1 a 5 estrellas (validación en BD y formulario)
    rating = models.IntegerField(
        'Calificación',
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )

    comment = models.TextField('Comentario', blank=True)

    created_at = models.DateTimeField('Fecha', auto_now_add=True)
    updated_at = models.DateTimeField('Fecha de actualización', auto_now=True)

    class Meta:
        verbose_name = 'Reseña'
        verbose_name_plural = 'Reseñas'
        ordering = ['-created_at']

    def __str__(self):
        return f'Reseña de {self.user.full_name} para {self.carpenter.user.full_name}'
