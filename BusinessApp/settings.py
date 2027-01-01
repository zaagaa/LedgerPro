import json
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# SECRET_KEY = 'django-insecure-qgnphi+(igh$np*hrdlsy9eb59_4b^i^y7&116dp^70w@*6up^'


SECRET_KEY_FILE = BASE_DIR / "secret.key"

if SECRET_KEY_FILE.exists():
    SECRET_KEY = SECRET_KEY_FILE.read_text().strip()
else:
    from django.core.management.utils import get_random_secret_key

    SECRET_KEY = get_random_secret_key()
    SECRET_KEY_FILE.write_text(SECRET_KEY)


ACTIVATION_URL = "https://activation.ledger.in.net"

load_dotenv()

# For the online server, set there as environment variables:
#   DJANGO_DEBUG=0                         errors no longer show code and settings
#   DJANGO_ALLOWED_HOSTS=shop.example.com  only these addresses, separated by commas
DEBUG = os.getenv('DJANGO_DEBUG', '1') != '0'
ALLOWED_HOSTS = [host.strip() for host in os.getenv('DJANGO_ALLOWED_HOSTS', '*').split(',') if host.strip()]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Kolkata'  # Display everything in IST
USE_I18N = True
USE_L10N = True
USE_TZ = True  #  Store everything in UTC

# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.humanize',
    # Project apps
    'invoice.apps.InvoiceConfig',
    'BusinessApp',
    'frontend',
    'authentication',
    'inventory',
    'company',
    'dashboard',
    'attribute',
    'purchase',
    'supplier',
    'setting',
    'pos',
    'tax_code',
    'customer',
    'expenses',
    'bank',
    'sync',
    'todo',
    'staff',
    'qr_code',
    'statement',
    'scheduler',
    'automation',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'BusinessApp.middleware.RedirectOnErrorMiddleware',  # ✅ move here
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'BusinessApp.middleware.SimpleMiddleware',
    'BusinessApp.middleware.ElectronOnlyMiddleware',
    'BusinessApp.middleware.AutoLockMiddleware',
    'BusinessApp.middleware.PageLoadTimeMiddleware',
    'setting.middleware.SettingMiddleware',
    'middleware.readonly_protect.ReadOnlyProtectMiddleware',
    'BusinessApp.middleware.SubscriptionCheckMiddleware',
    'BusinessApp.permissions.PermissionMiddleware',
]


# MIDDLEWARE = [
#     'django.middleware.security.SecurityMiddleware',
# 'whitenoise.middleware.WhiteNoiseMiddleware',
#     'django.contrib.sessions.middleware.SessionMiddleware',
#     'django.middleware.common.CommonMiddleware',
#     'django.middleware.csrf.CsrfViewMiddleware',
#     'django.contrib.auth.middleware.AuthenticationMiddleware',
#     'django.contrib.messages.middleware.MessageMiddleware',
#     'django.middleware.clickjacking.XFrameOptionsMiddleware',
#     'BusinessApp.middleware.SimpleMiddleware',
# 'BusinessApp.middleware.ElectronOnlyMiddleware',
#     # 'BusinessApp.middleware.UserActivityMiddleware',
# 'BusinessApp.middleware.RedirectOnErrorMiddleware',
#     'BusinessApp.middleware.AutoLockMiddleware',
# 'BusinessApp.middleware.PageLoadTimeMiddleware',
# 'setting.middleware.SettingMiddleware',
# 'middleware.readonly_protect.ReadOnlyProtectMiddleware',
# 'BusinessApp.middleware.SubscriptionCheckMiddleware',
#
#
# ]

ROOT_URLCONF = 'BusinessApp.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],  # Add template dirs if needed
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'BusinessApp.context_processors.context_processor',
                'authentication.context_processors.impersonation_flag',
                'BusinessApp.context_processors.version_context',
                'BusinessApp.context_processors.url_name_to_title',
            ],
        },
    },
]

WSGI_APPLICATION = 'BusinessApp.wsgi.application'

import dj_database_url

# === Base dir setup ===
BASE_DIR = Path(__file__).resolve().parent.parent
DB_CONFIG_PATH = os.path.join(BASE_DIR, 'db_config.json')


# === Detect online/offline ===
if os.getenv('DATABASE_URL'):
    INSTANCE_TYPE = "online"
    DATABASES = {'default': dj_database_url.config(conn_max_age=600, ssl_require=True)}
else:
    INSTANCE_TYPE = "offline"

    # === Default offline DB config template ===
    DEFAULT_DB_CONFIG = {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": "",
        "USER": "",
        "PASSWORD": "",
        "HOST": "",
        "PORT": "",
        "REMOTE_DATABASE_URL": "",
    }

    # === Create db_config.json if not exists ===
    if not os.path.exists(DB_CONFIG_PATH):
        with open(DB_CONFIG_PATH, "w") as f:
            json.dump(DEFAULT_DB_CONFIG, f, indent=4)

    with open(DB_CONFIG_PATH) as f:
        DATABASES = {'default': json.load(f)}
# elif os.path.exists(DB_CONFIG_PATH):
#     INSTANCE_TYPE = "offline"
#     with open(DB_CONFIG_PATH) as f:
#         DATABASES = {
#             'default': json.load(f)
#         }
# else:
#     INSTANCE_TYPE = "offline"
#     DATABASES = {
#         'default': {
#             'ENGINE': 'django.db.backends.sqlite3',
#             'NAME': str(BASE_DIR / 'db.sqlite3'),
#         }
#     }

# DB_CONFIG_PATH = os.path.join(BASE_DIR, 'db_config.json')
#
# if os.path.exists(DB_CONFIG_PATH):
#     with open(DB_CONFIG_PATH) as f:
#         DATABASES = {
#             'default': json.load(f)
#         }
# else:
#     DATABASES = {
#         'default': {
#             'ENGINE': 'django.db.backends.sqlite3',
#             'NAME': str(BASE_DIR / 'db.sqlite3'),
#         }
#     }


# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# # Timezone and language
# LANGUAGE_CODE = 'en-us'
# TIME_ZONE = 'Asia/Kolkata'
# USE_I18N = True
# USE_L10N = True
# USE_TZ = True


# Static files
STATIC_URL = '/static/'
STATICFILES_DIRS = [os.path.join(BASE_DIR, 'static')]
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')

# Media files
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# Custom user model
AUTH_USER_MODEL = 'authentication.User'

# Sessions
SESSION_ENGINE = 'django.contrib.sessions.backends.db'

# Custom constants
API_URL = "https://zaagaa.pythonanywhere.com"

# Default primary key field
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


with open(os.path.join(BASE_DIR, 'version.txt')) as f:
    VERSION = f.read().strip()
    # print(VERSION,"VERSION")

STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage'},
}

CSRF_TRUSTED_ORIGINS = [
    "https://businessapp-production.up.railway.app",
]
# Every online copy has its own address. Railway tells it in RAILWAY_PUBLIC_DOMAIN; others, separated by commas,
# can be given in DJANGO_CSRF_TRUSTED_ORIGINS (with https://)
if os.getenv('RAILWAY_PUBLIC_DOMAIN'):
    CSRF_TRUSTED_ORIGINS.append(f"https://{os.environ['RAILWAY_PUBLIC_DOMAIN']}")
CSRF_TRUSTED_ORIGINS += [o.strip() for o in os.getenv('DJANGO_CSRF_TRUSTED_ORIGINS', '').split(',') if o.strip()]


DATABASE_ROUTERS = ['middleware.db_router.ReadOnlyRouter']

import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
logger.info("Django settings loaded.")
