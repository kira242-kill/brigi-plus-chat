from pathlib import Path
import os

from dotenv import load_dotenv
from django.core.exceptions import ImproperlyConfigured


# ==========================================================
# CHEMINS DU PROJET ET VARIABLES D'ENVIRONNEMENT
# ==========================================================

BASE_DIR = Path(__file__).resolve().parent.parent

# Charge les variables du fichier .env situé à côté de manage.py.
load_dotenv(BASE_DIR / '.env')


# ==========================================================
# CONFIGURATION DE SÉCURITÉ
# ==========================================================

SECRET_KEY = os.getenv('SECRET_KEY')

if not SECRET_KEY:
    raise ImproperlyConfigured(
        "La variable SECRET_KEY est absente du fichier .env."
    )

DEBUG = os.getenv('DEBUG', 'True').strip().lower() in (
    'true', '1', 'yes', 'on'
)

ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv(
        'ALLOWED_HOSTS',
        '127.0.0.1,localhost'
    ).split(',')
    if host.strip()
]

# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/6.1/howto/deployment/checklist/


# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'accounts.apps.AccountsConfig',
]

MIDDLEWARE = [

    # Protection générale des communications HTTP.
    'django.middleware.security.SecurityMiddleware',

    # Gestion personnalisée des erreurs 403 et 405.
    'accounts.middleware.CustomHTTPErrorMiddleware',

    # Gestion des sessions utilisateurs.
    'django.contrib.sessions.middleware.SessionMiddleware',

    # Gestion des URL et des requêtes HTTP.
    'django.middleware.common.CommonMiddleware',

    # Protection contre les attaques CSRF.
    'django.middleware.csrf.CsrfViewMiddleware',

    # Identification des utilisateurs connectés.
    'django.contrib.auth.middleware.AuthenticationMiddleware',

    # Gestion des messages et notifications temporaires.
    'django.contrib.messages.middleware.MessageMiddleware',

    # Protection contre le détournement de pages par iframe.
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'article_community.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': ['templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'accounts.context_processors.notifications_badge',
            ],
        },
    },
]

WSGI_APPLICATION = 'article_community.wsgi.application'


# Database
# https://docs.djangoproject.com/en/6.1/ref/settings/#databases

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}


# Password validation
# https://docs.djangoproject.com/en/6.1/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization
# https://docs.djangoproject.com/en/6.1/topics/i18n/

LANGUAGE_CODE = 'fr-fr'

TIME_ZONE = 'Africa/Brazzaville'

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/6.1/howto/static-files/

STATIC_URL = '/static/'

STATICFILES_DIRS = [
    BASE_DIR / 'static',
]

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# Email
# https://docs.djangoproject.com/en/6.1/topics/email/#topic-email-configuration

MAILERS = {
    'default': {
        'BACKEND': 'django.core.mail.backends.console.EmailBackend',
    },
}


LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'accueil'
LOGOUT_REDIRECT_URL = 'login'

# ==========================================================
# GESTION PERSONNALISÉE DES ERREURS CSRF
# ==========================================================

# Affiche notre page 403 lorsqu'une requête échoue
# à la vérification de sécurité CSRF.
CSRF_FAILURE_VIEW = 'accounts.error_views.csrf_failure'

# ==========================================================
# CONFIGURATION DES JOURNAUX DU PROJET
# ==========================================================

LOGGING = {

    # Version du système de journalisation Python.
    'version': 1,

    # Conserve les autres journaux déjà actifs.
    'disable_existing_loggers': False,

    # Format des messages enregistrés.
    'formatters': {
        'standard': {
            'format': '{levelname} {asctime} {name} : {message}',
            'style': '{',
        },
    },

    # Destinations des journaux.
    'handlers': {

        # Enregistrement des erreurs dans un fichier.
        'file': {
            'level': 'WARNING',
            'class': 'logging.FileHandler',
            'filename': BASE_DIR / 'logs' / 'django.log',
            'encoding': 'utf-8',
            'formatter': 'standard',
        },

        # Affichage des erreurs dans le terminal CMD.
        'console': {
            'level': 'WARNING',
            'class': 'logging.StreamHandler',
            'formatter': 'standard',
        },
    },

    # Modules dont nous voulons enregistrer les erreurs.
    'loggers': {

        # Erreurs liées aux requêtes HTTP.
        'django.request': {
            'handlers': ['file', 'console'],
            'level': 'WARNING',
            'propagate': False,
        },

        # Événements liés à la sécurité Django.
        'django.security': {
            'handlers': ['file', 'console'],
            'level': 'WARNING',
            'propagate': False,
        },

        # Erreurs provenant de notre application.
        'accounts': {
            'handlers': ['file', 'console'],
            'level': 'WARNING',
            'propagate': False,
        },
    },
}