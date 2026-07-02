"""
lf_carpinter/settings.py
========================
Configuración central de Django para el proyecto LF Carpinter.

Este archivo carga la configuración desde variables de entorno definidas en el
archivo .env (usando python-dotenv). Esto permite que la misma base de código
funcione en desarrollo (SQLite, DEBUG=True) y producción (PostgreSQL, DEBUG=False).

Secciones principales:
    - Seguridad        : SECRET_KEY, DEBUG, ALLOWED_HOSTS
    - Apps instaladas  : core, carpinteros, proyectos, contrataciones, chat, etc.
    - Base de datos    : SQLite (local) o PostgreSQL via DATABASE_URL (producción)
    - WebSocket/ASGI   : Daphne + Django Channels con InMemoryChannelLayer (dev) o Redis (prod)
    - Archivos estáticos: WhiteNoise para servir CSS/JS sin nginx en producción
    - Email SMTP       : Gmail con contraseña de aplicación (ver .env)
    - Auth social      : Google OAuth2 con social-django
    - Pipeline Social  : Pasos personalizados en core/pipeline.py
    - Logging          : Consola (INFO) + archivo logs/django.log (ERROR)
    - Seguridad HTTPS  : Headers de seguridad activados solo en producción (DEBUG=False)

Variables de entorno requeridas (.env):
    SECRET_KEY                   : Clave secreta de Django
    DEBUG                        : 'True' en desarrollo, 'False' en producción
    ALLOWED_HOSTS                : Hosts permitidos separados por coma
    DATABASE_URL                 : URL de conexión a PostgreSQL (opcional en desarrollo)
    REDIS_URL                    : URL de Redis para WebSockets (opcional en desarrollo)
    EMAIL_HOST_USER              : Email del remitente SMTP
    EMAIL_HOST_PASSWORD          : Contraseña de aplicación de Gmail
    DEFAULT_FROM_EMAIL           : Nombre y email del remitente (Ej: 'LF Carpinter <correo@gmail.com>')
    SOCIAL_AUTH_GOOGLE_OAUTH2_KEY: Client ID de Google OAuth2
    SOCIAL_AUTH_GOOGLE_OAUTH2_SECRET: Client Secret de Google OAuth2
    SUPERUSER_EMAIL              : Email del superusuario admin (para skip de confirmación)
    SITE_URL                     : URL base del sitio (Ej: https://lfcarpinter.onrender.com)
    RENDER_EXTERNAL_HOSTNAME     : Hostname de Render.com (se agrega automáticamente a ALLOWED_HOSTS)

Generado inicialmente por 'django-admin startproject' usando Django 6.0.3.
Para más información: https://docs.djangoproject.com/en/6.0/topics/settings/
"""


from pathlib import Path
import os
import sys
from datetime import timedelta
import dj_database_url

# Load environment variables
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent


# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/6.0/howto/deployment/checklist/

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.environ.get('SECRET_KEY', 'django-insecure-xd)g&23l!89v09k+f(q+mtk_c^()b^@f!0**$s)umq49^ik5o_')

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = os.environ.get('DEBUG', 'True').lower() in ('true', '1', 'yes')

_allowed_hosts = os.environ.get('ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',')
_render_host = os.environ.get('RENDER_EXTERNAL_HOSTNAME', '').strip()
if _render_host and _render_host not in _allowed_hosts:
    _allowed_hosts.append(_render_host)
ALLOWED_HOSTS = [h.strip() for h in _allowed_hosts if h.strip()]


# Application definition

INSTALLED_APPS = [
    'daphne',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.sitemaps',
    # Third party apps
    'crispy_forms',
    'crispy_tailwind',
    'social_django',
    # Apps locales
    'core',
    'usuarios',
    'carpinteros',
    'proyectos',
    'contrataciones',
    'chat',
    'channels',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'social_django.middleware.SocialAuthExceptionMiddleware',
]

ROOT_URLCONF = 'lf_carpinter.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'social_django.context_processors.backends',
                'social_django.context_processors.login_redirect',
                'core.context_processors.notificaciones_globales',
            ],
        },
    },
]

WSGI_APPLICATION = 'lf_carpinter.wsgi.application'
ASGI_APPLICATION = 'lf_carpinter.asgi.application'

_redis_url = os.environ.get('REDIS_URL', '')
if _redis_url:
    CHANNEL_LAYERS = {
        'default': {
            'BACKEND': 'channels_redis.core.RedisChannelLayer',
            'CONFIG': {
                'hosts': [_redis_url],
            },
        },
    }
else:
    CHANNEL_LAYERS = {
        'default': {
            'BACKEND': 'channels.layers.InMemoryChannelLayer',
        },
    }

# Servir media en producción (PaaS de un solo nodo); usar S3 en despliegues escalados
SERVE_MEDIA = os.environ.get('SERVE_MEDIA', 'False').lower() in ('true', '1', 'yes')


# Database
# https://docs.djangoproject.com/en/6.0/ref/settings/#databases

_database_url = os.environ.get('DATABASE_URL', '')
if _database_url:
    DATABASES = {
        'default': dj_database_url.config(
            default=_database_url,
            conn_max_age=600
        )
    }
else:
    # Fallback a SQLite para desarrollo local sin PostgreSQL
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }

# Tests sin permisos de CREATE DATABASE en PostgreSQL
if 'test' in sys.argv:
    DATABASES['default'] = {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'test_db.sqlite3',
    }


# Password validation
# https://docs.djangoproject.com/en/6.0/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {
            'min_length': 8,
        }
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization
# https://docs.djangoproject.com/en/6.0/topics/i18n/

LANGUAGE_CODE = 'es-co'

TIME_ZONE = 'America/Bogota'

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/6.0/howto/static-files/

STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'

# Media files (uploads)
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# Custom user model
AUTH_USER_MODEL = 'core.User'

# Login URLs
LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'home'
LOGOUT_REDIRECT_URL = 'home'


# Email Configuration
# https://docs.djangoproject.com/en/6.0/topics/email/

EMAIL_BACKEND = os.environ.get(
    'EMAIL_BACKEND',
    'django.core.mail.backends.smtp.EmailBackend'
)
EMAIL_HOST = os.environ.get('EMAIL_HOST', 'smtp.gmail.com')
EMAIL_PORT = int(os.environ.get('EMAIL_PORT', 587))
EMAIL_USE_TLS = os.environ.get('EMAIL_USE_TLS', 'True').lower() in ('true', '1', 'yes')
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '')
DEFAULT_FROM_EMAIL = os.environ.get('DEFAULT_FROM_EMAIL', 'LF Carpinter <noreply@lfcarpinter.com>')
EMAIL_SUBJECT_PREFIX = '[LF Carpinter] '


# Security settings for production
if not DEBUG:
    SECURE_BROWSER_XSS_FILTER = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = True
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True


# CSRF Trusted Origins
CSRF_TRUSTED_ORIGINS = [
    'http://localhost:8000',
    'http://127.0.0.1:8000',
    'https://lfcarpinter.onrender.com',
]
if os.environ.get('RENDER_EXTERNAL_HOSTNAME'):
    CSRF_TRUSTED_ORIGINS.append(f"https://{os.environ.get('RENDER_EXTERNAL_HOSTNAME')}")


# Crispy Forms
CRISPY_ALLOWED_TEMPLATE_PACKS = 'tailwind'
CRISPY_TEMPLATE_PACK = 'tailwind'


# Password Reset Token Expiration
PASSWORD_RESET_TIMEOUT = 86400  # 24 hours


# Session Settings
SESSION_COOKIE_AGE = 1209600  # 2 weeks
SESSION_EXPIRE_AT_BROWSER_CLOSE = False


# Logging Configuration
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {process:d} {thread:d} {message}',
            'style': '{',
        },
        'simple': {
            'format': '{levelname} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'simple',
        },
        'file': {
            'level': 'ERROR',
            'class': 'logging.FileHandler',
            'filename': BASE_DIR / 'logs' / 'django.log',
            'formatter': 'verbose',
        },
    },
    'loggers': {
        'django': {
            'handlers': ['console'],
            'level': os.environ.get('DJANGO_LOG_LEVEL', 'INFO'),
            'propagate': True,
        },
        'django.request': {
            'handlers': ['console', 'file'],
            'level': 'ERROR',
            'propagate': False,
        },
    },
}

# Create logs directory if it doesn't exist
logs_dir = BASE_DIR / 'logs'
logs_dir.mkdir(exist_ok=True)

# Site information
SITE_NAME = 'LF Carpinter'
if os.environ.get('SITE_URL'):
    SITE_URL = os.environ.get('SITE_URL')
elif _render_host:
    SITE_URL = f'https://{_render_host}'
else:
    SITE_URL = 'http://localhost:8000'

# Authentication Backends
AUTHENTICATION_BACKENDS = (
    'social_core.backends.google.GoogleOAuth2',
    'django.contrib.auth.backends.ModelBackend',
)

# Social Auth
SOCIAL_AUTH_GOOGLE_OAUTH2_KEY = os.environ.get('SOCIAL_AUTH_GOOGLE_OAUTH2_KEY', '')
SOCIAL_AUTH_GOOGLE_OAUTH2_SECRET = os.environ.get('SOCIAL_AUTH_GOOGLE_OAUTH2_SECRET', '')
SOCIAL_AUTH_URL_NAMESPACE = 'social'
SOCIAL_AUTH_LOGIN_REDIRECT_URL = '/login-redirect/'
SOCIAL_AUTH_NEW_USER_REDIRECT_URL = '/login-redirect/'
SOCIAL_AUTH_RAISE_EXCEPTIONS = True
SOCIAL_AUTH_REDIRECT_IS_HTTPS = not DEBUG
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SOCIAL_AUTH_INACTIVE_USER_LOGIN = False

SOCIAL_AUTH_PIPELINE = (
    'social_core.pipeline.social_auth.social_details',
    'social_core.pipeline.social_auth.social_uid',
    'social_core.pipeline.social_auth.auth_allowed',
    'social_core.pipeline.social_auth.social_user',
    'social_core.pipeline.user.get_username',
    'social_core.pipeline.social_auth.associate_by_email',
    'social_core.pipeline.user.create_user',
    'core.pipeline.require_extra_data',
    'core.pipeline.block_inactive_returning_user',
    'core.pipeline.block_unapproved_carpenter',
    'social_core.pipeline.social_auth.associate_user',
    'social_core.pipeline.social_auth.load_extra_data',
    'social_core.pipeline.user.user_details',
    'core.pipeline.notify_successful_registration',
    'core.pipeline.save_avatar_from_google',
)