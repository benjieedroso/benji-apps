"""Django settings for CareCircle (carecircle).

Local: SQLite, DEBUG on, billing in demo mode (no keys needed).
Production (Render): DATABASE_URL -> Postgres, DJANGO_DEBUG=0, Polar keys from env.
"""
from pathlib import Path
import os
from urllib.parse import unquote, urlparse

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(path):
    """Load KEY=VALUE lines from a local .env file without overriding real env vars."""
    if not Path(path).is_file():
        return
    for raw in Path(path).read_text(encoding='utf-8').splitlines():
        line = raw.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, _, value = line.partition('=')
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


_load_dotenv(BASE_DIR / '.env')


def env_bool(name, default='0'):
    return os.environ.get(name, default).strip().lower() in ('1', 'true', 'yes', 'on')


SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', 'django-insecure-dev-only-carecircle-change-me')
DEBUG = env_bool('DJANGO_DEBUG', '1')
RENDER_EXTERNAL_HOSTNAME = os.environ.get('RENDER_EXTERNAL_HOSTNAME', '').strip()

ALLOWED_HOSTS = [
    h.strip()
    for h in os.environ.get('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1,testserver,.onrender.com').split(',')
    if h.strip()
]
if RENDER_EXTERNAL_HOSTNAME and RENDER_EXTERNAL_HOSTNAME not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(RENDER_EXTERNAL_HOSTNAME)

APP_BASE_URL = os.environ.get('APP_BASE_URL', '').strip().rstrip('/')

CSRF_TRUSTED_ORIGINS = [
    o.strip() for o in os.environ.get('DJANGO_CSRF_TRUSTED_ORIGINS', '').split(',') if o.strip()
]
for _host in ALLOWED_HOSTS:
    if _host.startswith('.'):
        CSRF_TRUSTED_ORIGINS.append(f'https://*{_host}')
if APP_BASE_URL:
    CSRF_TRUSTED_ORIGINS.append(APP_BASE_URL)
if RENDER_EXTERNAL_HOSTNAME:
    CSRF_TRUSTED_ORIGINS.append(f'https://{RENDER_EXTERNAL_HOSTNAME}')
CSRF_TRUSTED_ORIGINS = list(dict.fromkeys(CSRF_TRUSTED_ORIGINS))

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SESSION_COOKIE_SECURE = env_bool('DJANGO_SECURE_COOKIES', '1')
    CSRF_COOKIE_SECURE = env_bool('DJANGO_SECURE_COOKIES', '1')

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'accounts',
    'billing',
    'localai',
    'care',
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
]

ROOT_URLCONF = 'config.urls'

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
                'config.context_processors.app_info',
                'billing.context_processors.billing',
                'config.context_processors.suite',
                'localai.context_processors.local_ai',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'

# --- Database: DATABASE_URL (Render Postgres) wins; otherwise local SQLite. ---
DATABASE_URL = os.environ.get('DATABASE_URL', '').strip()
if DATABASE_URL.startswith(('postgres://', 'postgresql://')):
    _u = urlparse(DATABASE_URL)
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': unquote(_u.path.lstrip('/')),
            'USER': unquote(_u.username or ''),
            'PASSWORD': unquote(_u.password or ''),
            'HOST': _u.hostname or '',
            'PORT': str(_u.port or 5432),
            'CONN_MAX_AGE': 600,
            'CONN_HEALTH_CHECKS': True,
            'OPTIONS': {'sslmode': os.environ.get('DB_SSLMODE', 'prefer')},
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Manila'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage'},
}

MEDIA_URL = '/media/'
MEDIA_ROOT = Path(os.environ.get('MEDIA_ROOT', str(BASE_DIR / 'media')))

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'home'
LOGOUT_REDIRECT_URL = 'login'

APP_NAME = 'CareCircle'
APP_TAGLINE = 'One shared place for the whole family to coordinate medications, appointments and care notes.'

# --- Billing: Polar.sh (merchant of record; handles sales tax/VAT globally) ---
# Leave the token / product id empty to run in demo mode (simulated upgrades).
POLAR_ACCESS_TOKEN = os.environ.get('POLAR_ACCESS_TOKEN', '').strip()
POLAR_PRODUCT_ID = os.environ.get('POLAR_PRODUCT_ID', '').strip()
POLAR_WEBHOOK_SECRET = os.environ.get('POLAR_WEBHOOK_SECRET', '').strip()
POLAR_SERVER = os.environ.get('POLAR_SERVER', 'production').strip().lower()  # or 'sandbox'
POLAR_WEBHOOK_TOLERANCE = int(os.environ.get('POLAR_WEBHOOK_TOLERANCE', '300'))

FREE_RECIPIENT_LIMIT = int(os.environ.get('FREE_RECIPIENT_LIMIT', '1'))
FREE_MED_LIMIT = int(os.environ.get('FREE_MED_LIMIT', '3'))

BILLING_PLAN = {'name': 'Family Pro', 'free_name': 'Free', 'price': '$8.99/mo', 'tagline': 'Coordinate care across the whole family with confidence.', 'free_features': ['1 care recipient', 'Up to 3 active medications', 'Daily dose checklist & appointment calendar', 'Care notes log'], 'pro_features': ['Unlimited care recipients & medications', 'Invite family members to your circle', 'Printable doctor-visit summary', 'Full history of given and skipped doses']}
SUITE_KEY = 'carecircle'


# --- Local AI (offline; talks to a llama.cpp OpenAI-compatible server) ---
# Runs on the user's own machine. Disabled automatically on Render; start it locally
# with ai/start-ai.bat (Windows) or ai/start-ai.sh (Linux/macOS).
AI_ENABLED = env_bool('AI_ENABLED', '0' if os.environ.get('RENDER') else '1')
AI_BASE_URL = os.environ.get('AI_BASE_URL', 'http://127.0.0.1:8080').strip().rstrip('/')
AI_MODEL_NAME = os.environ.get('AI_MODEL_NAME', 'qwen2.5-1.5b-instruct')
AI_MAX_TOKENS = int(os.environ.get('AI_MAX_TOKENS', '220'))
AI_TIMEOUT = int(os.environ.get('AI_TIMEOUT', '90'))
