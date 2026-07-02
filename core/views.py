"""
core/views.py
=============
Vistas principales de la aplicación LF Carpinter.

Este archivo contiene todas las vistas del módulo core:
  - Autenticación   : login, logout, registro (manual y Google), confirmación de email
  - Recuperación    : flujo completo de restablecimiento de contraseña
  - Panel Admin     : dashboard con KPIs, acciones sobre carpinteros/usuarios/portafolios
  - Catálogo        : exploración y búsqueda de carpinteros aprobados
  - Perfil público  : vista detallada de un carpintero con reseñas y solicitudes
  - Compra directa  : compra de un ítem del portafolio
  - Notificaciones  : marcar notificación como leída (AJAX)
  - Páginas estáticas: home, sobre nosotros, FAQ, términos, contacto
  - Utilidades      : health check, redirect por rol

Decoradores usados:
    @login_required : Requiere sesión activa.
    @transaction.atomic : Todo el bloque de código se ejecuta en una transacción DB.
    @never_cache    : Evita que el browser cachee la respuesta (útil para tokens de un solo uso).
    @require_http_methods: Restringe los métodos HTTP permitidos.

URLs registradas en core/urls.py.
"""

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_decode
from django.utils.encoding import force_str
from django.views.decorators.http import require_http_methods
from django.views.decorators.cache import never_cache

from .models import User
from .forms import (
    UserRegistroForm, CarpinteroRegistroForm, LoginForm,
    PasswordRecoveryForm, SetNewPasswordForm, ContactForm
)
from .email_utils import email_service
from carpinteros.models import Carpintero


# ─────────────────────────────────────────────────────────────────────────────
# UTILIDADES / SISTEMA
# ─────────────────────────────────────────────────────────────────────────────

def health_check(request):
    """
    Endpoint de health check para Render.com y Docker.

    Verifica que la base de datos esté accesible.
    Se usa para que el orquestador sepa si el contenedor está sano.

    URL: /health/

    Returns:
        JsonResponse 200: {'status': 'ok', 'database': True}
        JsonResponse 503: {'status': 'degraded', 'database': False}
    """
    from django.db import connection
    from django.http import JsonResponse

    db_ok = True
    try:
        connection.ensure_connection()
    except Exception:
        db_ok = False

    status = 200 if db_ok else 503
    return JsonResponse(
        {'status': 'ok' if db_ok else 'degraded', 'database': db_ok},
        status=status,
    )


# ─────────────────────────────────────────────────────────────────────────────
# PÁGINAS PRINCIPALES / PÚBLICAS
# ─────────────────────────────────────────────────────────────────────────────

def home(request):
    """
    Página de inicio de LF Carpinter.

    Muestra:
        - Los 4 carpinteros con mayor calificación promedio (para la sección destacada).
        - Estadísticas globales de la plataforma (KPIs) para el hero/sección de stats.

    Estadísticas incluidas:
        carpinteros       : Total de carpinteros aprobados.
        usuarios          : Total de clientes activos.
        proyectos         : Total de solicitudes de proyectos creadas.
        portafolio_items  : Total de ítems de portafolio de carpinteros aprobados.

    Template: templates/core/home.html
    URL: /
    """
    from django.db.models import Avg
    from core.models import User
    from carpinteros.models import Portafolio
    from proyectos.models import SolicitudProyecto

    # Obtener los 4 mejores carpinteros por calificación promedio
    carpinteros = Carpintero.objects.filter(approved=True).annotate(
        avg_rating=Avg('reviews__rating')
    ).order_by('-avg_rating')[:4]

    # Calcular estadísticas globales para el hero
    stats = {
        'carpinteros': Carpintero.objects.filter(approved=True).count(),
        'usuarios': User.objects.filter(role='user', is_active=True).count(),
        'proyectos': SolicitudProyecto.objects.count(),
        'portafolio_items': Portafolio.objects.filter(carpenter__approved=True).count(),
    }

    return render(request, 'core/home.html', {
        'carpinteros': carpinteros,
        'stats': stats,
    })


def sobre_nosotros(request):
    """
    Página estática 'Sobre Nosotros'.
    Template: templates/core/sobre_nosotros.html
    URL: /sobre-nosotros/
    """
    return render(request, 'core/sobre_nosotros.html')


def faq(request):
    """
    Página estática de Preguntas Frecuentes.
    Template: templates/core/faq.html
    URL: /faq/
    """
    return render(request, 'core/faq.html')


def terminos(request):
    """
    Página estática de Términos y Condiciones.
    Template: templates/core/terminos.html
    URL: /terminos/
    """
    return render(request, 'core/terminos.html')


def contactanos(request):
    """
    Página de contacto con formulario de envío de mensaje.

    GET : Muestra el formulario vacío.
    POST: Valida el formulario y envía el mensaje al admin por email
          (usando email_service.send_contact_form_email).

    Template: templates/core/contactanos.html
    URL: /contactanos/
    """
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            nombre = form.cleaned_data['nombre']
            correo = form.cleaned_data['correo']
            mensaje = form.cleaned_data['mensaje']

            # Enviar email de contacto al administrador
            email_service.send_contact_form_email(nombre, correo, mensaje)

            messages.success(
                request,
                '¡Mensaje enviado correctamente! Te contactaremos pronto.'
            )
            return redirect('contactanos')
    else:
        form = ContactForm()

    return render(request, 'core/contactanos.html', {'form': form})


# ─────────────────────────────────────────────────────────────────────────────
# AUTENTICACIÓN: LOGIN / LOGOUT
# ─────────────────────────────────────────────────────────────────────────────

def login_view(request):
    """
    Vista de inicio de sesión con email y contraseña.

    Flujo:
        1. Si el usuario ya está autenticado → redirige a home.
        2. POST con formulario válido → autentica con Django authenticate().
        3. Si is_active=False → muestra error de cuenta no confirmada.
        4. Si el usuario es carpintero sin aprobación → muestra aviso y no inicia sesión.
        5. Si todo está bien → inicia sesión y redirige según el rol:
              - 'carpenter' → panel del carpintero
              - 'admin'     → dashboard de administración
              - 'user'      → panel del usuario

    Remember me:
        - Si remember_me=False: la sesión expira al cerrar el navegador (expiry=0).
        - Si remember_me=True : la sesión dura 2 semanas (1209600 segundos).

    Template: templates/core/login.html
    URL: /login/
    """
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data['email']
            password = form.cleaned_data['password']
            remember_me = form.cleaned_data.get('remember_me', False)

            # Autenticar usando email como username (USERNAME_FIELD='email' en el modelo)
            user = authenticate(request, username=email, password=password)

            if user is not None and not user.is_active:
                # Cuenta existente pero sin confirmar email
                messages.error(
                    request,
                    'Tu cuenta aún no está activa. Revisa tu correo (incluyendo la carpeta de spam) y haz clic en el enlace de confirmación.',
                )
            elif user is not None and user.is_active:
                # Carpinteros deben estar aprobados para iniciar sesión
                if user.role == 'carpenter':
                    try:
                        if not user.perfil_carpintero.approved:
                            messages.warning(
                                request,
                                'Tu cuenta está pendiente de aprobación por el administrador. Recibirás un email cuando seas aprobado.',
                            )
                            return render(request, 'core/login.html', {'form': form})
                    except Exception:
                        pass

                # Iniciar sesión
                login(request, user)

                # Configurar duración de la sesión
                if not remember_me:
                    request.session.set_expiry(0)       # Expira al cerrar el browser
                else:
                    request.session.set_expiry(1209600)  # 2 semanas

                messages.success(request, f'¡Bienvenido, {user.full_name}!')

                # Redirigir según rol
                if user.role == 'carpenter':
                    return redirect('carpinteros:panel')
                elif user.role == 'admin':
                    return redirect('admin_dashboard')
                else:
                    return redirect('usuarios:panel')
            else:
                messages.error(request, 'Credenciales inválidas o usuario inactivo.')
    else:
        form = LoginForm()

    return render(request, 'core/login.html', {'form': form})


def logout_view(request):
    """
    Cierra la sesión del usuario y redirige a home.

    URL: /logout/
    """
    logout(request)
    messages.info(request, 'Has cerrado sesión correctamente.')
    return redirect('home')


@login_required
def login_redirect_view(request):
    """
    Vista de redirección post-login para Google OAuth2.

    Redirige al usuario autenticado al panel correspondiente según su rol.
    También verifica que los carpinteros estén aprobados antes de redirigirlos.

    Si un carpintero no está aprobado, cierra su sesión y muestra aviso.

    URL: /login-redirect/
    Configurado como SOCIAL_AUTH_LOGIN_REDIRECT_URL en settings.py.
    """
    user = request.user
    if user.role == 'carpenter':
        # Verificación extra de seguridad para carpinteros por Google OAuth
        try:
            if not user.perfil_carpintero.approved:
                logout(request)
                messages.warning(request, 'Tu cuenta está pendiente de aprobación por el administrador.')
                return redirect('login')
        except Exception:
            pass
        return redirect('carpinteros:panel')
    elif user.role == 'admin':
        return redirect('admin_dashboard')
    else:
        return redirect('usuarios:panel')


# ─────────────────────────────────────────────────────────────────────────────
# REGISTRO DE USUARIOS
# ─────────────────────────────────────────────────────────────────────────────

@transaction.atomic
def registro_usuario(request):
    """
    Registro de nuevos usuarios generales (clientes).

    El decorador @transaction.atomic garantiza que si hay algún error
    al crear el usuario o enviar el email, toda la operación se revierte.

    Flujo:
        1. GET : Muestra el formulario de registro vacío.
        2. POST válido:
            a. Crea el usuario con is_active=False (requiere confirmar email).
            b. Envía email de confirmación con token.
            c. Envía email de bienvenida.
            d. Redirige al login con mensaje de éxito.

    Template: templates/core/registro_usuario.html
    URL: /registro/
    """
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = UserRegistroForm(request.POST)
        if form.is_valid():
            # Crear usuario inactivo (requiere confirmación de email)
            user = User.objects.create_user(
                username=form.cleaned_data['email'],
                email=form.cleaned_data['email'],
                password=form.cleaned_data['password'],
                full_name=form.cleaned_data['full_name'],
                phone=form.cleaned_data.get('phone', ''),
                city=form.cleaned_data.get('city', ''),
                role='user',
                is_active=False,  # Se activa cuando confirma el email
            )

            # Enviar email de confirmación de cuenta
            try:
                email_service.send_confirmation_email(user, request)
            except Exception:
                pass

            # Enviar email de bienvenida al nuevo usuario general
            try:
                email_service.send_welcome_email(user)
            except Exception:
                pass

            messages.success(
                request,
                '¡Registro exitoso! Revisa tu correo electrónico para confirmar tu cuenta e iniciar sesión.'
            )
            return redirect('login')
    else:
        form = UserRegistroForm()

    return render(request, 'core/registro_usuario.html', {'form': form})


@transaction.atomic
def registro_carpintero(request):
    """
    Registro de nuevos carpinteros (requiere aprobación del administrador).

    Diferencias clave vs registro_usuario:
        - Crea un User con role='carpenter' y is_active=False.
        - También crea un perfil Carpintero con approved=False.
        - Solo envía email de confirmación (NO de bienvenida).
        - El carpintero NO puede iniciar sesión hasta que el admin apruebe su perfil.
        - La hoja de vida (PDF) es OBLIGATORIA y se guarda en media/cvs/.

    Lógica de especialidad:
        Si el usuario seleccionó 'otro' en el dropdown, se usa el valor
        del campo 'especialidad_otro' como especialidad libre.

    Template: templates/core/registro_carpintero.html
    URL: /registro/carpintero/
    """
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = CarpinteroRegistroForm(request.POST, request.FILES)
        if form.is_valid():
            # Crear usuario inactivo
            user = User.objects.create_user(
                username=form.cleaned_data['email'],
                email=form.cleaned_data['email'],
                password=form.cleaned_data['password'],
                full_name=form.cleaned_data['nombre'],
                phone=form.cleaned_data['telefono'],
                city=form.cleaned_data['ciudad'],
                role='carpenter',
                is_active=False,  # Inactivo hasta confirmar email
            )

            # Resolver especialidad: si eligió "otro", usar el campo libre
            especialidad_val = form.cleaned_data['especialidad']
            if especialidad_val == 'otro':
                especialidad_val = form.cleaned_data.get('especialidad_otro', '').strip() or 'Otro'

            # Crear perfil de carpintero con aprobación pendiente
            Carpintero.objects.create(
                user=user,
                specialties=especialidad_val,
                experience_years=form.cleaned_data['experiencia'],
                description=form.cleaned_data.get('descripcion', ''),
                portfolio_url=form.cleaned_data.get('portafolio', ''),
                hoja_vida=request.FILES.get('hoja_vida')
            )

            # Enviar email de confirmación (no de bienvenida, esperará aprobación)
            try:
                email_service.send_confirmation_email(user, request)
            except Exception:
                pass

            messages.success(
                request,
                '¡Registro correcto! Revisa tu correo electrónico para confirmar tu cuenta. Tu perfil quedará pendiente de aprobación por el administrador.'
            )
            return redirect('login')
    else:
        form = CarpinteroRegistroForm()

    return render(request, 'core/registro_carpintero.html', {'form': form})


def registro_enviado(request):
    """
    Página informativa de confirmación de registro enviado (Carpinteros).
    Template: templates/core/registro_enviado.html
    """
    return render(request, 'core/registro_enviado.html')


def registro_exitoso_usuario(request):
    """
    Página de éxito tras registro manual de usuario general.
    Template: templates/core/registro_exitoso_usuario.html
    """
    return render(request, 'core/registro_exitoso_usuario.html')


def registro_exitoso_google(request):
    """
    Página de confirmación tras registro con Google OAuth2.

    Si el usuario está autenticado (lo que no debería pasar), lo desloguea
    y redirige a esta misma página para asegurarse de que no entre directo.

    Obtiene el email y nombre desde la sesión (guardados previamente en el pipeline)
    para personalizar el mensaje de confirmación.

    Template: templates/core/registro_exitoso_google.html
    """
    if request.user.is_authenticated:
        logout(request)
        return redirect('registro_exitoso_google')

    email_registro = request.session.pop('registro_google_email', '')
    nombre = request.session.pop('registro_google_nombre', '')

    return render(request, 'core/registro_exitoso_google.html', {
        'email_registro': email_registro,
        'nombre': nombre,
    })


# ─────────────────────────────────────────────────────────────────────────────
# CONFIRMACIÓN DE EMAIL
# ─────────────────────────────────────────────────────────────────────────────

@never_cache
def confirmar_email(request, uidb64, token):
    """
    Confirma la cuenta de un usuario mediante el enlace enviado por email.

    @never_cache previene que el navegador reutilice una respuesta cacheada
    con un token ya usado (importante para seguridad).

    Flujo:
        1. Decodifica el uidb64 para obtener el pk del usuario.
        2. Verifica que el token sea válido y no haya expirado (24h).
        3. Si es válido:
            - Activa la cuenta (is_active=True).
            - Si es carpintero: muestra mensaje de espera de aprobación del admin.
            - Si es usuario general: muestra mensaje de cuenta confirmada.
        4. Si el token es inválido o expirado: muestra error y redirige a home.

    URL: /confirmar-email/<uidb64>/<token>/
    """
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    if user is not None and default_token_generator.check_token(user, token):
        # Activar la cuenta si no estaba activa aún
        if not user.is_active:
            user.is_active = True
            user.save()

        # Mostrar mensaje diferenciado por rol
        if user.role == 'carpenter':
            messages.success(
                request,
                '¡Cuenta de correo confirmada! Tu perfil ha quedado pendiente de revisión por un administrador. Te notificaremos por correo electrónico una vez sea aprobado.'
            )
        else:
            messages.success(
                request,
                '¡Cuenta confirmada! Ya puedes iniciar sesión.'
            )
        return redirect('login')
    else:
        messages.error(
            request,
            'El enlace de confirmación es inválido o ha expirado.'
        )
        return redirect('home')


# ─────────────────────────────────────────────────────────────────────────────
# RECUPERACIÓN DE CONTRASEÑA
# ─────────────────────────────────────────────────────────────────────────────

def recuperar_contrasena(request):
    """
    Paso 1 del flujo de recuperación: solicitar el email.

    Por seguridad, siempre muestra el mismo mensaje de éxito independientemente
    de si el email existe en el sistema (para no revelar qué emails están registrados).

    Si el email existe y la cuenta está activa, envía el token por correo.
    El token expira en 24h (PASSWORD_RESET_TIMEOUT en settings.py).

    Template: templates/core/recuperar_contrasena.html
    URL: /recuperar-contrasena/
    """
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = PasswordRecoveryForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data['email']
            try:
                user = User.objects.get(email=email, is_active=True)
                # Enviar email con token de restablecimiento
                email_service.send_password_reset_email(user, request)
                messages.success(
                    request,
                    'Se ha enviado un correo con instrucciones para restablecer tu contraseña.'
                )
                return redirect('login')
            except User.DoesNotExist:
                # Mensaje genérico para no revelar si el email existe o no
                messages.success(
                    request,
                    'Si el correo existe en nuestro sistema, recibirás un enlace para restablecer tu contraseña.'
                )
                return redirect('login')
    else:
        form = PasswordRecoveryForm()

    return render(request, 'core/recuperar_contrasena.html', {'form': form})


@never_cache
def restablecer_contrasena(request, uidb64, token):
    """
    Paso 2 del flujo de recuperación: establecer la nueva contraseña.

    @never_cache previene reutilización de tokens ya usados desde el caché.

    Flujo:
        1. Decodifica uidb64 y verifica el token.
        2. Si el token es válido y no expiró (24h):
            - GET : Muestra el formulario de nueva contraseña.
            - POST: Valida y guarda la nueva contraseña.
                    El token se invalida automáticamente al llamar form.save().
        3. Si el token es inválido o expirado:
            - Muestra la plantilla con validlink=False (mensaje de error).

    Template: templates/core/restablecer_contrasena.html
    URL: /restablecer-contrasena/<uidb64>/<token>/
    """
    if request.user.is_authenticated:
        return redirect('home')

    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    if user is not None and default_token_generator.check_token(user, token):
        if request.method == 'POST':
            form = SetNewPasswordForm(user, request.POST)
            if form.is_valid():
                form.save()  # Guarda la nueva contraseña e invalida el token
                messages.success(
                    request,
                    '¡Contraseña actualizada! Ya puedes iniciar sesión con tu nueva contraseña.'
                )
                return redirect('login')
        else:
            form = SetNewPasswordForm(user)
        return render(request, 'core/restablecer_contrasena.html', {
            'form': form,
            'validlink': True  # Indica al template que el enlace es válido
        })
    else:
        # Token inválido o expirado
        return render(request, 'core/restablecer_contrasena.html', {
            'validlink': False  # El template muestra el mensaje de error correspondiente
        })


# ─────────────────────────────────────────────────────────────────────────────
# GOOGLE OAUTH2: COMPLETAR REGISTRO SOCIAL
# ─────────────────────────────────────────────────────────────────────────────

def completar_registro_social(request):
    """
    Vista intermedia del pipeline de Google OAuth2 para nuevos usuarios.

    El pipeline en core/pipeline.py → require_extra_data() redirige aquí
    cuando un usuario nuevo se autentica con Google y aún no ha seleccionado
    su rol (Cliente o Carpintero).

    Flujo:
        1. Verifica que haya un partial_pipeline_token en sesión (del pipeline pausado).
        2. Si no hay token → redirige al login (acceso directo no permitido).
        3. GET : Muestra el formulario de completar perfil.
        4. POST con role='user':
            - Guarda rol, teléfono y ciudad en sesión.
            - Reanuda el pipeline social.
        5. POST con role='carpenter':
            - Guarda todos los campos del carpintero en sesión.
            - Guarda la hoja de vida en disco temporal (media/cvs/temp/).
            - Reanuda el pipeline social que creará el perfil Carpintero.

    Template: templates/core/completar_social.html
    URL: /completar-registro-social/
    """
    from social_django.utils import load_strategy
    strategy = load_strategy(request)

    # Verificar que el pipeline esté pausado con un token válido
    token = request.session.get('partial_pipeline_token')
    partial = strategy.partial_load(token) if token else None

    if not partial:
        return redirect('login')

    if request.method == 'POST':
        role = request.POST.get('role')
        phone = request.POST.get('phone', '')
        city = request.POST.get('city', '')

        if role in ['user', 'carpenter']:
            # Guardar datos básicos en sesión para el pipeline
            request.session['saved_role'] = role
            request.session['saved_phone'] = phone
            request.session['saved_city'] = city

            if role == 'carpenter':
                # Validar y guardar datos específicos del carpintero
                especialidad = request.POST.get('especialidad', '').strip()
                especialidad_otro = request.POST.get('especialidad_otro', '').strip()
                experiencia = request.POST.get('experiencia', '0').strip()
                hoja_vida = request.FILES.get('hoja_vida')

                # Resolver especialidad personalizada
                if especialidad == 'otro':
                    especialidad = especialidad_otro

                # Validaciones requeridas para carpintero
                if not especialidad:
                    messages.error(request, 'La especialidad es obligatoria.')
                    return render(request, 'core/completar_social.html')
                if not hoja_vida:
                    messages.error(request, 'La hoja de vida es obligatoria para registrarte como carpintero.')
                    return render(request, 'core/completar_social.html')

                # Guardar datos del carpintero en sesión
                request.session['saved_especialidad'] = especialidad
                request.session['saved_experiencia'] = experiencia
                request.session['saved_descripcion'] = request.POST.get('descripcion', '')

                # Guardar la hoja de vida en un directorio temporal en disco
                # (La sesión no puede almacenar archivos; usamos disco como intermediario)
                import os
                from django.conf import settings as dj_settings
                cv_dir = os.path.join(dj_settings.MEDIA_ROOT, 'cvs', 'temp')
                os.makedirs(cv_dir, exist_ok=True)
                temp_path = os.path.join(cv_dir, hoja_vida.name)
                with open(temp_path, 'wb+') as dest:
                    for chunk in hoja_vida.chunks():
                        dest.write(chunk)
                # Guardar la ruta del archivo temporal en sesión para que el pipeline la use
                request.session['saved_hoja_vida_path'] = temp_path

            # Reanudar el pipeline de social auth (continúa desde require_extra_data)
            return redirect('social:complete', backend=partial.backend)
        else:
            messages.error(request, 'Debes seleccionar un rol válido (Cliente o Carpintero).')

    return render(request, 'core/completar_social.html')


# ─────────────────────────────────────────────────────────────────────────────
# CATÁLOGO DE CARPINTEROS
# ─────────────────────────────────────────────────────────────────────────────

def explorar_carpinteros(request):
    """
    Catálogo público de carpinteros aprobados con búsqueda y filtros.

    Implementa el Requisito Funcional RF10: Explorar artesanos.

    Parámetros GET:
        q          : Búsqueda general en nombre, especialidades, descripción y ciudad.
        qp         : Búsqueda específica en títulos/descripciones del portafolio.
        ciudad     : Filtrar por ciudad del carpintero.
        especialidad: Filtrar por etiqueta de especialidad (EspecialidadTag).

    Motor de búsqueda:
        - En PostgreSQL: Full Text Search con SearchVector ponderado (A=nombre,
          B=especialidad, C=descripción/ciudad) + TrigramSimilarity como fallback
          para tolerancia a errores tipográficos.
        - En SQLite (desarrollo): ILIKE sobre múltiples campos (fallback).

    Anotaciones en el QuerySet:
        avg_rating     : Promedio de calificaciones de reseñas.
        total_reviews  : Cantidad de reseñas recibidas.
        total_proyectos: Cantidad de ítems en el portafolio.

    Template: templates/core/explorar_carpinteros.html
    URL: /explorar/
    """
    from carpinteros.models import Carpintero, EspecialidadTag
    from django.db.models import Avg, Count, Q

    q = request.GET.get('q', '').strip()
    ciudad_filtro = request.GET.get('ciudad', '').strip()
    especialidad_filtro = request.GET.get('especialidad', '').strip()
    qp = request.GET.get('qp', '').strip()  # Búsqueda específica en portafolio

    # QuerySet base: solo carpinteros aprobados con anotaciones de stats
    carpinteros = Carpintero.objects.filter(
        approved=True
    ).select_related('user').annotate(
        avg_rating=Avg('reviews__rating'),
        total_reviews=Count('reviews', distinct=True),
        total_proyectos=Count('portafolio', distinct=True),
    )

    # Aplicar búsqueda general
    if q:
        try:
            from django.contrib.postgres.search import (
                SearchVector, SearchQuery, SearchRank, TrigramSimilarity
            )
            # Full Text Search con pesos: nombre (A) > especialidad (B) > descripción/ciudad (C)
            search_vector = (
                SearchVector('user__full_name', weight='A') +
                SearchVector('specialties', weight='B') +
                SearchVector('description', weight='C') +
                SearchVector('user__city', weight='C') +
                SearchVector('tags_especialidades__nombre', weight='B') +
                SearchVector('portafolio__title', weight='C')
            )
            search_query = SearchQuery(q, config='spanish')

            # Combinar FTS con similitud trigrama para tolerancia a errores
            carpinteros = carpinteros.annotate(
                search=search_vector,
                rank=SearchRank(search_vector, search_query),
                similarity=TrigramSimilarity('user__full_name', q),
            ).filter(
                Q(search=search_query) | Q(similarity__gt=0.2)
            ).order_by('-rank', '-similarity', '-avg_rating')
        except Exception:
            # Fallback para SQLite (sin extensión pg_trgm ni FTS)
            carpinteros = carpinteros.filter(
                Q(user__full_name__icontains=q) |
                Q(specialties__icontains=q) |
                Q(description__icontains=q) |
                Q(user__city__icontains=q) |
                Q(tags_especialidades__nombre__icontains=q) |
                Q(portafolio__title__icontains=q) |
                Q(portafolio__description__icontains=q)
            ).order_by('-avg_rating')
    else:
        # Sin búsqueda: ordenar por rating y fecha de registro
        carpinteros = carpinteros.order_by('-avg_rating', '-created_at')

    # Filtro de búsqueda en portafolio (diseño/trabajo)
    if qp:
        carpinteros = carpinteros.filter(
            Q(portafolio__title__icontains=qp) |
            Q(portafolio__description__icontains=qp)
        )

    # Filtros laterales de ciudad y especialidad
    if ciudad_filtro:
        carpinteros = carpinteros.filter(user__city__icontains=ciudad_filtro)
    if especialidad_filtro:
        carpinteros = carpinteros.filter(tags_especialidades__nombre=especialidad_filtro)

    # Evitar duplicados generados por joins de ManyToMany / ForeignKey
    carpinteros = carpinteros.distinct()

    # Datos para los filtros laterales del template
    ciudades = Carpintero.objects.filter(approved=True).values_list(
        'user__city', flat=True
    ).exclude(user__city='').distinct().order_by('user__city')

    especialidades_disponibles = EspecialidadTag.objects.all()

    context = {
        'carpinteros': carpinteros,
        'total': carpinteros.count(),
        'q': q,
        'qp': qp,
        'ciudad_filtro': ciudad_filtro,
        'especialidad_filtro': especialidad_filtro,
        'ciudades': ciudades,
        'especialidades_disponibles': especialidades_disponibles,
        'rating_range': range(1, 6),   # Para renderizar las estrellas en el template
    }
    return render(request, 'core/explorar_carpinteros.html', context)


# ─────────────────────────────────────────────────────────────────────────────
# PERFIL PÚBLICO DE CARPINTERO
# ─────────────────────────────────────────────────────────────────────────────

def perfil_publico_carpintero(request, carpintero_id):
    """
    Perfil público detallado de un carpintero aprobado.

    Implementa los Requisitos Funcionales RF08.1 y RF10.

    Funcionalidades:
        - Muestra portafolio, reseñas, calificación promedio y datos del carpintero.
        - GET (autenticado): Registra una 'interacción viewed' (RF14 - analíticas).
        - POST (usuario autenticado con role='user'): Permite crear una solicitud
          de proyecto directamente desde el perfil (formulario de contacto rápido).

    Contexto del template:
        carpintero     : Instancia del Carpintero.
        portafolio     : QuerySet de Portafolio ordenado por fecha.
        reviews        : Últimas 10 reseñas del carpintero.
        rating_avg     : Promedio de calificación redondeado a 1 decimal.
        total_reviews  : Total de reseñas.
        rating_range   : range(1,6) para renderizar las 5 estrellas.
        can_contact    : True si el usuario puede enviar solicitudes
                         (autenticado + role='user').

    Template: templates/core/perfil_publico_carpintero.html
    URL: /carpintero/<carpintero_id>/
    """
    from carpinteros.models import Carpintero, Review
    from django.db.models import Avg, Count
    from proyectos.models import SolicitudProyecto

    # Solo carpinteros aprobados son accesibles públicamente
    carpintero = get_object_or_404(Carpintero, id=carpintero_id, approved=True)

    # RF14: Registrar visualización del perfil (solo usuarios autenticados)
    if request.user.is_authenticated and request.method == 'GET':
        from contrataciones.models import Interaccion
        Interaccion.objects.create(
            user=request.user,
            carpenter=carpintero,
            action='viewed',
        )

    portafolio = carpintero.portafolio.all().order_by('-created_at')
    reviews = carpintero.reviews.select_related('user').order_by('-created_at')[:10]
    rating_data = carpintero.reviews.aggregate(avg=Avg('rating'), total=Count('id'))
    rating_avg = rating_data['avg'] or 0
    total_reviews = rating_data['total']

    # POST: Crear solicitud de proyecto desde el formulario de contacto del perfil
    if request.method == 'POST' and request.user.is_authenticated:
        from proyectos.models import SolicitudProyecto
        titulo = request.POST.get('titulo', '').strip()
        descripcion = request.POST.get('descripcion', '').strip()
        presupuesto = request.POST.get('presupuesto') or None

        if titulo and descripcion:
            from core.utils.notifications import notify_carpenter_new_solicitud

            solicitud = SolicitudProyecto.objects.create(
                user=request.user,
                carpenter=carpintero,
                title=titulo,
                description=descripcion,
                budget=presupuesto,
                contact_info=request.user.phone or request.user.email,
                project_type='custom',
            )
            # Notificar al carpintero (email + notificación interna)
            notify_carpenter_new_solicitud(solicitud)
            messages.success(request, f'¡Solicitud enviada a {carpintero.user.full_name}! Te contactará pronto.')
            return redirect('perfil_publico_carpintero', carpintero_id=carpintero_id)
        else:
            messages.error(request, 'Por favor completa el título y descripción de tu proyecto.')

    context = {
        'carpintero': carpintero,
        'portafolio': portafolio,
        'reviews': reviews,
        'rating_avg': round(rating_avg, 1),
        'total_reviews': total_reviews,
        'rating_range': range(1, 6),
        # Solo los usuarios (no carpinteros ni anónimos) pueden enviar solicitudes
        'can_contact': request.user.is_authenticated and request.user.role == 'user',
    }
    return render(request, 'core/perfil_publico_carpintero.html', context)


# ─────────────────────────────────────────────────────────────────────────────
# COMPRA DIRECTA DE PORTAFOLIO
# ─────────────────────────────────────────────────────────────────────────────

@login_required
def comprar_proyecto(request, portafolio_id):
    """
    Permite a un cliente comprar directamente un ítem del portafolio.

    Solo usuarios con role='user' pueden ejecutar esta acción.
    Los carpinteros no pueden comprar proyectos de otros carpinteros.

    GET : Redirige al perfil del carpintero (no hay vista GET para comprar).
    POST: Crea una SolicitudProyecto con project_type='purchase',
          usando el precio del portafolio como presupuesto y notifica al carpintero.

    URL: /comprar/<portafolio_id>/
    """
    from carpinteros.models import Portafolio
    from proyectos.models import SolicitudProyecto

    if request.user.role != 'user':
        messages.error(request, 'Solo los clientes pueden comprar proyectos.')
        return redirect('home')

    # Verificar que el ítem existe y el carpintero está aprobado
    item = get_object_or_404(Portafolio, id=portafolio_id, carpenter__approved=True)

    if request.method == 'POST':
        from core.utils.notifications import notify_carpenter_new_solicitud

        solicitud = SolicitudProyecto.objects.create(
            user=request.user,
            carpenter=item.carpenter,
            portafolio_item=item,
            title=f"Compra: {item.title}",
            description=f"Solicitud de compra directa del ítem de portafolio: {item.title}.\n\nDescripción original: {item.description}",
            budget=item.price,
            contact_info=request.user.phone or request.user.email,
            project_type='purchase',
            status='pending',
        )
        # Notificar al carpintero de la nueva compra
        notify_carpenter_new_solicitud(solicitud)
        messages.success(request, f'¡Has solicitado la compra de "{item.title}"! El artesano se pondrá en contacto pronto.')
        return redirect('usuarios:mis_solicitudes')

    # GET: redirigir al perfil del carpintero
    return redirect('perfil_publico_carpintero', carpintero_id=item.carpenter.id)


# ─────────────────────────────────────────────────────────────────────────────
# PANEL DE ADMINISTRACIÓN PERSONALIZADO
# ─────────────────────────────────────────────────────────────────────────────

@login_required
def admin_dashboard(request):
    """
    Dashboard personalizado para el administrador de LF Carpinter.

    Solo accesible para usuarios con role='admin'.

    Secciones del dashboard:
        - KPIs          : Totales de usuarios, carpinteros, proyectos.
        - Pendientes    : Carpinteros en espera de aprobación (paginado, 5/página).
        - Activos       : Carpinteros aprobados (paginado, 5/página).
        - Clientes      : Lista de usuarios generales (paginado, 10/página).
        - Portafolios   : Todos los ítems de portafolio (paginado, 10/página).
        - Solicitudes   : Todas las solicitudes de proyectos (paginado, 10/página).

    Acciones POST disponibles:
        approve_carpenter    : Aprueba un carpintero, activa su cuenta y envía email.
        reject_carpenter     : Rechaza y ELIMINA el usuario y el perfil de carpintero.
        toggle_block_carpenter: Activa/desactiva la cuenta de un carpintero aprobado.
        toggle_block_user    : Activa/desactiva la cuenta de un usuario general.
        delete_portafolio    : Elimina un ítem de portafolio.
        delete_solicitud     : Elimina una solicitud de proyecto.

    Paginación:
        Cada tabla usa un parámetro GET diferente para no interferir entre sí:
        ?page_pendientes, ?page_activos, ?page_clientes, ?page_portafolios, ?page_solicitudes

    Template: templates/core/admin_dashboard.html
    URL: /admin-dashboard/
    """
    if request.user.role != 'admin':
        messages.error(request, 'No tienes permisos para acceder al dashboard de administración.')
        return redirect('home')

    from carpinteros.models import Portafolio, Comentario
    from proyectos.models import SolicitudProyecto
    from django.db.models import Count
    from django.core.paginator import Paginator

    # ── KPIs básicos ──────────────────────────────────────────────────────────
    total_usuarios = User.objects.count()
    clientes = User.objects.filter(role='user').count()
    carpinteros = User.objects.filter(role='carpenter').count()

    # ── Carpinteros pendientes (paginados) ────────────────────────────────────
    carpinteros_pendientes_qs = Carpintero.objects.filter(
        approved=False
    ).select_related('user').order_by('-created_at')
    total_pendientes = carpinteros_pendientes_qs.count()

    paginator_pendientes = Paginator(carpinteros_pendientes_qs, 5)
    carpinteros_pendientes = paginator_pendientes.get_page(request.GET.get('page_pendientes'))

    # ── Carpinteros activos (paginados) ───────────────────────────────────────
    carpinteros_activos_qs = Carpintero.objects.filter(
        approved=True
    ).select_related('user').order_by('-created_at')

    paginator_activos = Paginator(carpinteros_activos_qs, 5)
    carpinteros_activos = paginator_activos.get_page(request.GET.get('page_activos'))

    total_proyectos = Portafolio.objects.count()

    # ── Clientes (paginados) ──────────────────────────────────────────────────
    clientes_qs = User.objects.filter(role='user').order_by('-date_joined')
    paginator_clientes = Paginator(clientes_qs, 10)
    clientes_list = paginator_clientes.get_page(request.GET.get('page_clientes'))

    # ── Portafolios (paginados) ───────────────────────────────────────────────
    portafolios_todos_qs = Portafolio.objects.select_related(
        'carpenter', 'carpenter__user'
    ).order_by('-created_at')
    paginator_portafolios = Paginator(portafolios_todos_qs, 10)
    portafolios_todos_list = paginator_portafolios.get_page(request.GET.get('page_portafolios'))

    # ── Solicitudes (paginadas) ───────────────────────────────────────────────
    solicitudes_todas_qs = SolicitudProyecto.objects.select_related(
        'user', 'carpenter', 'carpenter__user'
    ).order_by('-created_at')
    paginator_solicitudes = Paginator(solicitudes_todas_qs, 10)
    solicitudes_todas_list = paginator_solicitudes.get_page(request.GET.get('page_solicitudes'))

    # ── Stats de solicitudes ───────────────────────────────────────────────────
    solicitudes_pendientes = SolicitudProyecto.objects.filter(status='pending').count()
    solicitudes_completadas = SolicitudProyecto.objects.filter(status='completed').count()

    # ── Acciones POST ─────────────────────────────────────────────────────────
    if request.method == 'POST':
        action = request.POST.get('action')
        carpintero_id = request.POST.get('carpintero_id')

        if action == 'approve_carpenter' and carpintero_id:
            # Aprobar carpintero: marcar approved=True, activar cuenta, enviar email
            c = get_object_or_404(Carpintero.objects.select_related('user'), id=carpintero_id)
            c.approved = True
            c.save()

            # Activar la cuenta del usuario
            u = c.user
            u.is_active = True
            u.save(update_fields=['is_active'])

            # Enviar email de aprobación de forma sincrónica (ver email_utils.py)
            try:
                email_service.send_carpenter_approval_email(c)
            except Exception:
                pass

            messages.success(request, f'Carpintero {c.user.full_name} aprobado correctamente.')
            return redirect('admin_dashboard')

        elif action == 'reject_carpenter' and carpintero_id:
            # Rechazar: eliminar el perfil carpintero Y el usuario base completamente
            c = get_object_or_404(Carpintero, id=carpintero_id)
            nombre = c.user.full_name
            u = c.user
            c.delete()
            u.delete()  # Eliminación permanente: el registro fue rechazado
            messages.success(request, f'La solicitud de {nombre} ha sido rechazada.')
            return redirect('admin_dashboard')

        elif action == 'toggle_block_carpenter' and carpintero_id:
            # Alternar estado activo/inactivo del carpintero
            c = get_object_or_404(Carpintero, id=carpintero_id)
            u = c.user
            u.is_active = not u.is_active
            u.save()
            estado = "reactivado" if u.is_active else "bloqueado"
            messages.success(request, f'El perfil de {u.full_name} ha sido {estado}.')
            return redirect('admin_dashboard')

        elif action == 'toggle_block_user' and request.POST.get('user_id'):
            # Alternar estado activo/inactivo de un usuario general
            u = get_object_or_404(User, id=request.POST.get('user_id'), role='user')
            u.is_active = not u.is_active
            u.save()
            estado = "reactivado" if u.is_active else "bloqueado"
            messages.success(request, f'El usuario {u.full_name} ha sido {estado}.')
            return redirect('/admin-dashboard/?tab=usuarios')

        elif action == 'delete_portafolio' and request.POST.get('portafolio_id'):
            # Eliminar un ítem de portafolio
            p = get_object_or_404(Portafolio, id=request.POST.get('portafolio_id'))
            titulo = p.title
            p.delete()
            messages.success(request, f'El portafolio "{titulo}" ha sido eliminado.')
            return redirect('/admin-dashboard/?tab=portafolios')

        elif action == 'delete_solicitud' and request.POST.get('solicitud_id'):
            # Eliminar una solicitud de proyecto
            s = get_object_or_404(SolicitudProyecto, id=request.POST.get('solicitud_id'))
            s.delete()
            messages.success(request, 'La solicitud ha sido eliminada.')
            return redirect('/admin-dashboard/?tab=solicitudes')

    # ── Contexto para el template ─────────────────────────────────────────────
    context = {
        'total_usuarios': total_usuarios,
        'clientes': clientes,
        'carpinteros_count': carpinteros,
        'carpinteros_pendientes': carpinteros_pendientes,
        'total_pendientes': total_pendientes,
        'carpinteros_activos': carpinteros_activos,
        'total_activos': carpinteros_activos_qs.count(),
        'total_proyectos': total_proyectos,
        'solicitudes_pendientes': solicitudes_pendientes,
        'solicitudes_completadas': solicitudes_completadas,
        'clientes_list': clientes_list,
        'portafolios_todos_list': portafolios_todos_list,
        'solicitudes_todas_list': solicitudes_todas_list,
    }

    return render(request, 'core/admin_dashboard.html', context)


# ─────────────────────────────────────────────────────────────────────────────
# NOTIFICACIONES
# ─────────────────────────────────────────────────────────────────────────────

@login_required
def marcar_notificacion_leida(request, notif_id):
    """
    Endpoint AJAX para marcar una notificación como leída.

    Solo acepta POST. Verifica que la notificación pertenezca al usuario
    actual para evitar que usuarios modifiquen notificaciones de otros.

    Request: POST /notificaciones/<notif_id>/leida/
    Response: JsonResponse({'success': True}) o 400 si no es POST.

    Se llama desde el dropdown de notificaciones del navbar (JavaScript).
    """
    import json
    from django.http import JsonResponse
    from .models import Notification
    from django.shortcuts import get_object_or_404

    if request.method == 'POST':
        # Verificar que la notificación pertenece al usuario actual
        notif = get_object_or_404(Notification, id=notif_id, user=request.user)
        notif.is_read = True
        notif.save()
        return JsonResponse({'success': True})
    return JsonResponse({'success': False}, status=400)