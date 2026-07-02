"""
usuarios/views.py
=================
Vistas privadas para los clientes (usuarios normales) en LF Carpinter.

Maneja:
  - panel_usuario: Pantalla de inicio del panel privado del cliente.
  - ver_carpinteros: Buscador de carpinteros aprobados con filtros de especialidad, ciudad, experiencia y ordenamientos.
  - ver_carpintero_detalle: Detalle de perfil del carpintero con historial de portafolios, reviews y validación de permisos para calificar.
  - mis_solicitudes: Listado y filtro de solicitudes del cliente.
  - update_profile: Edición del perfil (nombre, teléfono, ciudad, avatar).
  - dejar_resena: Registro de calificación y comentario.
  - tracking_proyecto: Visualización gráfica de la fase de fabricación (fases Kanban).

Todos los endpoints (excepto si se indica) requieren autenticación mediante @login_required y validan el rol de usuario general ('user').
"""

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, Avg, Count

from carpinteros.models import Carpintero, Comentario, Review
from proyectos.models import SolicitudProyecto
from core.pagination_utils import paginate_queryset
from .forms import UserProfileForm


@login_required
def panel_usuario(request):
    """
    Vista de panel principal del cliente.

    Carga:
      - Resumen de solicitudes totales del cliente.
      - Contador de encargos activos y completados.
      - Lista de los últimos 5 encargos creados (solicitudes recientes).

    Template: templates/usuarios/panel_usuario.html
    """
    if request.user.role != 'user':
        return redirect('home')

    todas_solicitudes = SolicitudProyecto.objects.filter(user=request.user)
    solicitudes_recientes = todas_solicitudes.order_by('-created_at')[:5]

    total_solicitudes = todas_solicitudes.count()
    solicitudes_activas = todas_solicitudes.filter(
        status__in=['pending', 'reviewing', 'accepted', 'in_progress', 'finishing', 'ready']
    ).count()
    solicitudes_completadas = todas_solicitudes.filter(status='completed').count()

    context = {
        'solicitudes_recientes': solicitudes_recientes,
        'total_solicitudes': total_solicitudes,
        'solicitudes_activas': solicitudes_activas,
        'solicitudes_completadas': solicitudes_completadas,
    }
    return render(request, 'usuarios/panel_usuario.html', context)


@login_required
def ver_carpinteros(request):
    """
    Catálogo interno de carpinteros para clientes registrados.

    Permite realizar búsqueda por:
      - Nombre, especialidad, descripción y ciudad (filtro 'q').
      - Filtro por especialidad específica ('especialidad').
      - Filtro por ciudad ('ciudad').
      - Rango de años de experiencia ('experiencia_min' y 'experiencia_max').
      - Calificación mínima ('calificacion_min').

    Permite ordenar por:
      - Recientes/Antiguos ('-created_at', 'created_at').
      - Calificación promedio ('-rating_avg', 'rating_avg').
      - Experiencia ('-experience_years', 'experience_years').
      - Nombre alfabético ('user__full_name').

    Paginación: 12 carpinteros por página.

    Template: templates/usuarios/ver_carpinteros.html
    """
    # Queryset base: carpinteros aprobados por el admin, activos y verificados
    carpinteros = Carpintero.objects.filter(
        approved=True,
        is_verified=True,
        user__is_active=True
    ).select_related('user').annotate(
        avg_rating=Avg('reviews__rating')
    ).distinct()

    # Búsqueda por texto libre
    query = request.GET.get('q', '').strip()
    if query:
        carpinteros = carpinteros.filter(
            Q(user__full_name__icontains=query) |
            Q(specialties__icontains=query) |
            Q(description__icontains=query) |
            Q(user__city__icontains=query)
        )

    # Filtro por especialidad
    especialidad = request.GET.get('especialidad', '').strip()
    if especialidad:
        carpinteros = carpinteros.filter(specialties__icontains=especialidad)

    # Filtro por ciudad
    ciudad = request.GET.get('ciudad', '').strip()
    if ciudad:
        carpinteros = carpinteros.filter(user__city__icontains=ciudad)

    # Filtro de experiencia mínima
    experiencia_min = request.GET.get('experiencia_min')
    if experiencia_min and experiencia_min.isdigit():
        carpinteros = carpinteros.filter(experience_years__gte=int(experiencia_min))

    # Filtro de experiencia máxima
    experiencia_max = request.GET.get('experiencia_max')
    if experiencia_max and experiencia_max.isdigit():
        carpinteros = carpinteros.filter(experience_years__lte=int(experiencia_max))

    # Filtro de calificación promedio mínima
    calificacion_min = request.GET.get('calificacion_min')
    if calificacion_min and calificacion_min.replace('.', '').isdigit():
        try:
            calificacion = float(calificacion_min)
            carpinteros = carpinteros.filter(rating_avg__gte=calificacion)
        except ValueError:
            pass

    # Aplicación de ordenamiento
    orden = request.GET.get('orden', '-created_at')
    orden_valido = ['-created_at', 'created_at', '-rating_avg', 'rating_avg',
                    '-experience_years', 'experience_years', 'user__full_name']
    if orden not in orden_valido:
        orden = '-created_at'

    carpinteros = carpinteros.order_by(orden)

    # Paginación del resultado
    page_obj = paginate_queryset(carpinteros, request, per_page=12)

    # Listas dinámicas únicas para alimentar los combos de selección de los filtros
    especialidades = Carpintero.objects.filter(
        approved=True, is_verified=True
    ).values_list('specialties', flat=True).distinct()

    ciudades = Carpintero.objects.filter(
        approved=True, is_verified=True
    ).select_related('user').values_list('user__city', flat=True).distinct()

    context = {
        'page_obj': page_obj,
        'query': query,
        'especialidad': especialidad,
        'ciudad': ciudad,
        'experiencia_min': experiencia_min,
        'experiencia_max': experiencia_max,
        'calificacion_min': calificacion_min,
        'orden': orden,
        'especialidades': especialidades,
        'ciudades': [c for c in ciudades if c],
        'total_resultados': carpinteros.count(),
    }
    return render(request, 'usuarios/ver_carpinteros.html', context)


@login_required
def ver_carpintero_detalle(request, carpintero_id):
    """
    Vista de perfil detallado de un carpintero específico desde la cuenta del cliente.

    Muestra:
      - Información de contacto, años de experiencia, especialidad, biografía.
      - Ítems de su portafolio.
      - Comentarios relacionados a proyectos previos.
      - Reseñas e historial de estrellas (paginado de a 5).
      - Condición para dejar calificación (puede_calificar=True): el usuario tiene
        un proyecto con el estado 'completed' con este carpintero y no ha dejado una review antes.

    Auditoría:
      - Crea un registro de interacción tipo 'viewed' (contrataciones.models.Interaccion)
        para reportes de métricas.

    Template: templates/usuarios/ver_carpintero_detalle.html
    """
    carpintero = get_object_or_404(
        Carpintero.objects.select_related('user').annotate(
            avg_rating=Avg('reviews__rating'),
            total_reviews=Count('reviews')
        ),
        pk=carpintero_id,
        approved=True
    )
    portafolio = carpintero.portafolio.all()
    comentarios = Comentario.objects.filter(
        proyecto__carpenter=carpintero
    ).select_related('user')[:10]

    # Carga de reviews y paginación
    reviews = Review.objects.filter(
        carpenter=carpintero
    ).select_related('user').order_by('-created_at')
    reviews_page = paginate_queryset(reviews, request, per_page=5, param_name='reviews_page')

    # Validación de permisos para permitir calificar
    puede_calificar = False
    if request.user.is_authenticated and request.user.role == 'user':
        # Comprobar si hay al menos una solicitud en estado completado
        proyectos_completados = SolicitudProyecto.objects.filter(
            user=request.user,
            carpenter=carpintero,
            status='completed'
        ).exists()
        # Comprobar si ya existe reseña previa de este cliente al carpintero
        ya_califico = Review.objects.filter(
            user=request.user,
            carpenter=carpintero
        ).exists()
        puede_calificar = proyectos_completados and not ya_califico

    # Registrar la visualización en los logs de interacción
    from contrataciones.models import Interaccion
    Interaccion.objects.create(user=request.user, carpenter=carpintero, action='viewed')

    context = {
        'carpintero': carpintero,
        'portafolio': portafolio,
        'comentarios': comentarios,
        'reviews': reviews_page,
        'puede_calificar': puede_calificar,
    }
    return render(request, 'usuarios/ver_carpintero_detalle.html', context)


@login_required
def mis_solicitudes(request):
    """
    Historial completo de solicitudes realizadas por el cliente.

    Permite filtrar por estado de solicitud.
    Paginación: 10 solicitudes por página.

    Template: templates/usuarios/mis_solicitudes.html
    """
    solicitudes = SolicitudProyecto.objects.filter(
        user=request.user
    ).select_related('carpenter', 'carpenter__user').order_by('-created_at')

    # Aplicación de filtro de estado
    status = request.GET.get('status')
    if status:
        solicitudes = solicitudes.filter(status=status)

    page_obj = paginate_queryset(solicitudes, request, per_page=10)

    context = {
        'page_obj': page_obj,
        'status_filter': status,
    }
    return render(request, 'usuarios/mis_solicitudes.html', context)


@login_required
def update_profile(request):
    """
    Permite al cliente actualizar sus datos de perfil (manual o Google Auth).

    POST: Valida y guarda el formulario.
    GET: Renderiza los datos actuales del usuario instanciados.

    Template: templates/usuarios/update_profile.html
    """
    if request.method == 'POST':
        form = UserProfileForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Perfil actualizado correctamente.')
            return redirect('usuarios:panel')
    else:
        form = UserProfileForm(instance=request.user)

    return render(request, 'usuarios/update_profile.html', {'form': form})


@login_required
def historial(request):
    """
    Muestra la actividad del usuario (historial de solicitudes e interacciones registradas).

    Template: templates/usuarios/historial.html
    """
    solicitudes = SolicitudProyecto.objects.filter(user=request.user)
    interacciones = request.user.interacciones.all()[:20]

    context = {
        'solicitudes': solicitudes,
        'interacciones': interacciones,
    }
    return render(request, 'usuarios/historial.html', context)


@login_required
def dejar_resena(request, carpintero_id):
    """
    Endpoint POST para registrar una calificación y reseña escrita sobre un carpintero.

    Restricciones:
      - Solo usuarios clientes ('user') pueden calificar.
      - Deben tener al menos un encargo finalizado ('completed') con el carpintero.
      - No pueden haber calificado previamente a este mismo profesional.
      - La puntuación debe estar estrictamente en el rango de 1 a 5.

    Al crearse la reseña, un signal en carpinteros/signals.py recalcula el
    rating_avg del carpintero en tiempo real.
    """
    if request.method == 'POST' and request.user.role == 'user':
        carpintero = get_object_or_404(Carpintero, pk=carpintero_id, approved=True)

        # Doble verificación de permisos en backend
        proyectos_completados = SolicitudProyecto.objects.filter(
            user=request.user,
            carpenter=carpintero,
            status='completed'
        ).exists()

        ya_califico = Review.objects.filter(
            user=request.user,
            carpenter=carpintero
        ).exists()

        if proyectos_completados and not ya_califico:
            try:
                rating = int(request.POST.get('rating', 0))
                comment = request.POST.get('comment', '').strip()

                if 1 <= rating <= 5:
                    Review.objects.create(
                        user=request.user,
                        carpenter=carpintero,
                        rating=rating,
                        comment=comment
                    )
                    messages.success(
                        request, '¡Gracias! Tu reseña ha sido guardada correctamente.')
                else:
                    messages.error(request, 'La calificación debe estar entre 1 y 5 estrellas.')
            except ValueError:
                messages.error(request, 'Datos inválidos en la calificación.')
        else:
            messages.error(
                request,
                'No tienes permisos para calificar a este carpintero o ya lo has hecho.')

    return redirect('usuarios:mis_solicitudes')


@login_required
def tracking_proyecto(request, solicitud_id):
    """
    Muestra la línea de tiempo interactiva de fabricación para un proyecto.

    Permite tanto al cliente dueño como al carpintero asignado visualizar las fases
    de evolución del mueble.

    Fases de fabricación contempladas en la barra de progreso:
      1. pending     - Nueva Solicitud
      2. budgeting   - Cotizando
      3. accepted    - Materiales / Inicio
      4. in_progress - En Taller
      5. finishing   - Acabados
      6. ready       - Listo p/ Entrega
      7. completed   - Entregado

    Template: templates/usuarios/tracking_proyecto.html
    """
    from django.db.models import Q
    solicitud = get_object_or_404(
        SolicitudProyecto,
        Q(pk=solicitud_id) & (Q(user=request.user) | Q(carpenter__user=request.user))
    )
    estados = solicitud.estados_fabricacion.order_by('created_at')

    # Mapeo de fases para la interfaz gráfica del cliente
    STATUS_STEPS = [
        ('pending', 'Nueva Solicitud', 'fa-inbox'),
        ('budgeting', 'Cotizando', 'fa-file-invoice-dollar'),
        ('accepted', 'Materiales / Inicio', 'fa-boxes'),
        ('in_progress', 'En Taller', 'fa-hammer'),
        ('finishing', 'Acabados', 'fa-paint-brush'),
        ('ready', 'Listo p/ Entrega', 'fa-box-open'),
        ('completed', 'Entregado', 'fa-check-circle'),
    ]

    # Buscar la fase activa para colorear la barra hasta ese punto
    current_index = next(
        (i for i, s in enumerate(STATUS_STEPS) if s[0] == solicitud.status), 0
    )

    context = {
        'solicitud': solicitud,
        'estados': estados,
        'status_steps': STATUS_STEPS,
        'current_index': current_index,
    }
    return render(request, 'usuarios/tracking_proyecto.html', context)
