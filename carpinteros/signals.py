"""
carpinteros/signals.py
======================
Señales de Django para el módulo de carpinteros.

Señales registradas:
    1. update_carpintero_rating : Recalcula el rating_avg del carpintero
                                  al crear, editar o eliminar una Review.
    2. auto_seed_especialidades : Auto-siembra el catálogo de EspecialidadTag
                                  después de correr las migraciones de esta app.

Las señales permiten reaccionar a eventos del modelo sin acoplar la lógica
directamente en las vistas o en el modelo.
"""

from django.db.models.signals import post_save, post_delete, post_migrate
from django.dispatch import receiver
from django.db.models import Avg
from .models import Review, EspecialidadTag


@receiver(post_save, sender=Review)
@receiver(post_delete, sender=Review)
def update_carpintero_rating(sender, instance, **kwargs):
    """
    Recalcula automáticamente el promedio de calificación de un carpintero.

    Se dispara en dos situaciones:
        - post_save  : Cuando se crea o edita una Review.
        - post_delete: Cuando se elimina una Review.

    Utiliza aggregation de Django (Avg) para calcular el promedio de todas
    las reseñas del carpintero en una sola consulta SQL eficiente.

    Si el carpintero no tiene reseñas, rating_avg queda en None (NULL en BD).

    Solo se actualiza el campo rating_avg para evitar triggers innecesarios
    en otros campos del modelo.

    Args:
        sender   : Modelo que disparó la señal (Review).
        instance : Instancia de Review que fue guardada o eliminada.
        **kwargs : Argumentos adicionales de Django (created, etc.).
    """
    carpintero = instance.carpenter

    # Calcular el nuevo promedio con una sola consulta SQL (AVG)
    promedio = Review.objects.filter(
        carpenter=carpintero
    ).aggregate(Avg('rating'))['rating__avg']

    # Actualizar solo el campo rating_avg para no disparar otras señales
    carpintero.rating_avg = promedio
    carpintero.save(update_fields=['rating_avg'])


@receiver(post_migrate)
def auto_seed_especialidades(sender, **kwargs):
    """
    Auto-siembra el catálogo de EspecialidadTag después de las migraciones.

    Solo se ejecuta cuando la app que corrió migraciones es 'carpinteros'.
    Solo siembra si la tabla está completamente vacía (primer despliegue).

    Esto garantiza que las especialidades estén disponibles inmediatamente
    después de un 'python manage.py migrate' sin requerir fixtures manuales.

    Las 20 especialidades sembradas corresponden exactamente a las opciones
    del formulario de registro de carpinteros (ESPECIALIDADES_CHOICES en forms.py).

    Formato de cada tupla: (nombre, icono_fontawesome, orden_de_visualización)

    Si ocurre algún error (ej: tabla no existe aún), se silencia para no
    interrumpir el proceso de migración.

    Args:
        sender  : App que disparó la señal post_migrate.
        **kwargs: Argumentos adicionales de Django.
    """
    if sender.name == 'carpinteros':
        try:
            # Solo siembra si no hay ninguna especialidad registrada aún
            if not EspecialidadTag.objects.exists():
                especialidades = [
                    ("Muebles a medida",    "fa-couch",         1),
                    ("Cocinas",             "fa-sink",          2),
                    ("Puertas y ventanas",  "fa-door-open",     3),
                    ("Escaleras",           "fa-stairs",        4),
                    ("Pisos de madera",     "fa-border-all",    5),
                    ("Closets y armarios",  "fa-box-open",      6),
                    ("Decks y Terrazas",    "fa-square",        7),
                    ("Restauración",        "fa-toolbox",       8),
                    ("Acabados y Barniz",   "fa-brush",         9),
                    ("Tallado artístico",   "fa-palette",       10),
                    ("Muebles de oficina",  "fa-briefcase",     11),
                    ("Marcos y molduras",   "fa-crop-alt",      12),
                    ("Techos y cielos rasos","fa-arrow-up",     13),
                    ("Muebles de baño",     "fa-bath",          14),
                    ("Comedores",           "fa-utensils",      15),
                    ("Alcobas",             "fa-bed",           16),
                    ("Muebles infantiles",  "fa-baby-carriage", 17),
                    ("Decoración rústica",  "fa-tree",          18),
                    ("Madera exterior",     "fa-sun",           19),
                    ("Estructuras",         "fa-warehouse",     20),
                ]
                for nombre, icono, orden in especialidades:
                    # get_or_create evita duplicados si se corre migrate dos veces
                    EspecialidadTag.objects.get_or_create(
                        nombre=nombre,
                        defaults={'icono': icono, 'orden': orden}
                    )
        except Exception:
            pass  # No interrumpir el proceso de migración si hay un error
