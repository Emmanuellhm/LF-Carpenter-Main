"""
proyectos/models.py
===================
Modelos del módulo de proyectos/solicitudes para LF Carpinter.

Este módulo gestiona todo el ciclo de vida de un proyecto entre
un cliente y un carpintero, desde la solicitud inicial hasta la entrega.

Modelos definidos:
    - SolicitudProyecto  : Solicitud principal de un proyecto.
    - Material           : Lista de materiales de una solicitud.
    - CotizacionOficial  : Cotización formal enviada por el carpintero.
    - EstadoFabricacion  : Registro de la línea de tiempo de fabricación.

Flujo de estados de una SolicitudProyecto (Kanban):
    pending → budgeting → accepted → in_progress → finishing → ready → completed
    (o rejected en cualquier punto)

Relaciones:
    User (N) ──── (N) SolicitudProyecto ──── (1) Carpintero
                         │
                         ├──── (N) Material
                         ├──── (1) CotizacionOficial
                         └──── (N) EstadoFabricacion
"""

from django.db import models
from core.models import User
from carpinteros.models import Carpintero


class SolicitudProyecto(models.Model):
    """
    Solicitud de proyecto personalizado enviada por un cliente a un carpintero.

    Es el modelo central del sistema de proyectos. Representa el contrato
    informal entre cliente y carpintero, con seguimiento de estado tipo Kanban.

    Tipos de solicitud:
        - 'custom'   : Encargo personalizado desde cero (por diseño del cliente).
        - 'purchase' : Compra directa de un item del portafolio del carpintero.

    Estados del Kanban:
        pending     → Nueva solicitud recibida
        budgeting   → El carpintero está preparando la cotización
        accepted    → La cotización fue aceptada; en preparación de materiales
        in_progress → El proyecto está en taller (fabricación activa)
        finishing   → Últimos acabados y detalles
        ready       → Listo para entrega al cliente
        completed   → Entregado y cerrado
        rejected    → Rechazado por el carpintero o cancelado

    Al cambiar de estado, se envía un email automático al cliente
    (ver carpinteros/views.py → actualizar_estado_solicitud).
    """

    STATUS_CHOICES = (
        ('pending',     'Nueva Solicitud'),
        ('budgeting',   'Cotizando'),
        ('accepted',    'Materiales / Inicio'),
        ('in_progress', 'En Taller'),
        ('finishing',   'Acabados'),
        ('ready',       'Listo para Entrega'),
        ('completed',   'Entregado'),
        ('rejected',    'Rechazada'),
    )

    PROJECT_TYPE_CHOICES = (
        ('custom',   'Encargo Personalizado'),
        ('purchase', 'Compra Directa'),
    )

    # Cliente que envía la solicitud
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='solicitudes'
    )

    # Carpintero que recibe y gestiona la solicitud
    carpenter = models.ForeignKey(
        Carpintero,
        on_delete=models.CASCADE,
        related_name='solicitudes_recibidas'
    )

    # Si es una compra directa, referencia al item del portafolio comprado
    portafolio_item = models.ForeignKey(
        'carpinteros.Portafolio',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='compras_directas'
    )

    # Información del proyecto
    title = models.CharField('Título del proyecto', max_length=255)
    description = models.TextField('Descripción del proyecto')

    # Presupuesto estimado del cliente (referencial, no vinculante)
    budget = models.DecimalField(
        'Presupuesto',
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True
    )

    # Fecha límite deseada por el cliente
    deadline = models.DateField('Fecha límite', null=True, blank=True)

    # Especificaciones técnicas del proyecto
    dimensions = models.CharField('Dimensiones', max_length=255, blank=True)
    materials = models.CharField('Materiales preferidos', max_length=255, blank=True)

    # Imagen de referencia subida por el cliente
    # Se guarda en media/solicitudes/
    reference_image = models.ImageField(
        'Imagen de referencia',
        upload_to='solicitudes/',
        blank=True,
        null=True
    )

    # Datos de contacto adicionales del cliente para esta solicitud
    contact_info = models.CharField('Información de contacto', max_length=255, blank=True)

    # Tipo de proyecto: encargo personalizado o compra directa de portafolio
    project_type = models.CharField(
        'Tipo de proyecto',
        max_length=20,
        choices=PROJECT_TYPE_CHOICES,
        default='custom'
    )

    # Mensaje de respuesta del carpintero al cliente (visible en tracking)
    response_message = models.TextField('Mensaje de respuesta', blank=True)

    # Estado actual del proyecto en el Kanban
    status = models.CharField(
        'Estado',
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending'
    )

    # Timestamps automáticos
    created_at = models.DateTimeField('Fecha de creación', auto_now_add=True)
    updated_at = models.DateTimeField('Fecha de actualización', auto_now=True)

    class Meta:
        verbose_name = 'Solicitud de proyecto'
        verbose_name_plural = 'Solicitudes de proyectos'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.title} - {self.user.username} -> {self.carpenter.user.username}'


class Material(models.Model):
    """
    Material individual asociado a una solicitud de proyecto.

    El carpintero puede registrar los materiales necesarios para fabricar
    el proyecto. Cada material tiene nombre, cantidad, unidad y costo.

    Se accede desde la solicitud como: solicitud.materiales.all()
    """
    # Solicitud a la que pertenecen estos materiales
    solicitud = models.ForeignKey(
        SolicitudProyecto,
        on_delete=models.CASCADE,
        related_name='materiales'
    )

    name = models.CharField('Nombre del material', max_length=100)

    # Cantidad del material (puede ser decimal para kg, m², litros, etc.)
    quantity = models.DecimalField(
        'Cantidad',
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True
    )

    # Unidad de medida: 'kg', 'm²', 'unidades', 'litros', etc.
    unit = models.CharField('Unidad', max_length=50, blank=True)

    # Costo del material en pesos COP
    cost = models.DecimalField(
        'Costo',
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True
    )

    created_at = models.DateTimeField('Fecha de creación', auto_now_add=True)
    updated_at = models.DateTimeField('Fecha de actualización', auto_now=True)

    class Meta:
        verbose_name = 'Material'
        verbose_name_plural = 'Materiales'

    def __str__(self):
        return f'{self.name} - {self.quantity} {self.unit}'


class CotizacionOficial(models.Model):
    """
    Cotización formal enviada por el carpintero al cliente.

    Una solicitud puede tener máximo una cotización (OneToOne).
    El cliente puede aceptarla o rechazarla. Al aceptarla (is_accepted=True),
    el estado de la solicitud avanza a 'accepted'.

    Puede incluir un archivo de plano o boceto como soporte visual.

    Se accede desde la solicitud como: solicitud.cotizacion
    """
    # Solicitud a la que pertenece esta cotización (1:1)
    solicitud = models.OneToOneField(
        SolicitudProyecto,
        on_delete=models.CASCADE,
        related_name='cotizacion'
    )

    # Precio total acordado en pesos COP
    total_price = models.DecimalField(
        'Precio Total',
        max_digits=12,
        decimal_places=2
    )

    # Tiempo estimado de fabricación en días calendario
    estimated_days = models.PositiveIntegerField('Días estimados de entrega')

    # Archivo PDF o imagen de plano/boceto del proyecto
    # Se guarda en media/planos/
    blueprint_file = models.FileField(
        'Plano o Boceto',
        upload_to='planos/',
        blank=True,
        null=True
    )

    # Descripción detallada: materiales, acabados, condiciones, etc.
    details = models.TextField('Detalles y Especificaciones')

    # True cuando el cliente acepta la cotización
    is_accepted = models.BooleanField('Aceptada por el cliente', default=False)

    created_at = models.DateTimeField('Fecha de creación', auto_now_add=True)
    updated_at = models.DateTimeField('Fecha de actualización', auto_now=True)

    class Meta:
        verbose_name = 'Cotización Oficial'
        verbose_name_plural = 'Cotizaciones Oficiales'

    def __str__(self):
        return f'Cotización para: {self.solicitud.title}'


class EstadoFabricacion(models.Model):
    """
    Registro histórico de la línea de tiempo de fabricación de un proyecto.

    Cada vez que el carpintero cambia el estado de una solicitud,
    se crea un registro en EstadoFabricacion con el nuevo estado,
    notas opcionales y una foto de avance.

    Esto permite al cliente ver el historial completo de su proyecto
    en la página de seguimiento/tracking.

    Se accede desde la solicitud como: solicitud.estados_fabricacion.all()
    (ordenados por fecha de creación → línea de tiempo cronológica)
    """
    # Solicitud a la que pertenece este registro de estado
    solicitud = models.ForeignKey(
        SolicitudProyecto,
        on_delete=models.CASCADE,
        related_name='estados_fabricacion'
    )

    # Estado al que se cambió (usa los mismos choices que SolicitudProyecto)
    status = models.CharField(
        'Estado',
        max_length=20,
        choices=SolicitudProyecto.STATUS_CHOICES
    )

    # Notas del carpintero sobre este cambio de estado (visible al cliente)
    notes = models.TextField('Notas', blank=True)

    # Foto de avance del proyecto (se guarda en media/tracking/)
    photo = models.ImageField(
        'Foto de avance',
        upload_to='tracking/',
        blank=True,
        null=True
    )

    # Fecha exacta del cambio de estado (para la línea de tiempo)
    created_at = models.DateTimeField('Fecha de actualización', auto_now_add=True)

    class Meta:
        verbose_name = 'Estado de Fabricación'
        verbose_name_plural = 'Estados de Fabricación'
        # Orden cronológico para la línea de tiempo del tracking
        ordering = ['created_at']

    def __str__(self):
        return f'{self.get_status_display()} - {self.solicitud.title}'
