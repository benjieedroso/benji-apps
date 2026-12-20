"""Scaffold the four new Django apps from the shared kit.

Usage:  python scaffold.py            # generates every app folder
        python scaffold.py vault      # only the app whose app-label matches

Generates: manage.py, config/*, base.html, requirements, build.sh, .env.example,
.gitignore, .python-version, render.yaml (monorepo) and copies accounts/ + billing/.
App-specific code (models, views, forms, templates, tests) is written by hand.
"""
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PY = '.python-version'


def palette(hexes):
    keys = ['50', '100', '200', '300', '400', '500', '600', '700', '800', '900', '950']
    return dict(zip(keys, hexes))


APPS = [
    {
        'dir': 'warrantyvault',
        'app': 'vault',
        'name': 'WarrantyVault',
        'letter': 'W',
        'tagline': 'Track receipts, returns and warranty expiry dates so you never lose money on a valid claim.',
        'palette': palette(['#eef2ff', '#e0e7ff', '#c7d2fe', '#a5b4fc', '#818cf8', '#6366f1', '#4f46e5', '#4338ca', '#3730a3', '#312e81', '#1e1b4b']),
        'nav': [('Dashboard', 'home', "{% url 'home' %}"), ('Add item', 'item_create', "{% url 'item_create' %}")],
        'extra_requirements': ['pillow==13.0.0'],
        'extra_settings': "FREE_ITEM_LIMIT = int(os.environ.get('FREE_ITEM_LIMIT', '8'))\n",
        'extra_env': 'FREE_ITEM_LIMIT=8',
        'plan': {
            'name': 'Pro', 'free_name': 'Free', 'price': '$4.99/mo',
            'tagline': 'Never lose money on a warranty or return window again.',
            'free_features': [
                'Track up to 8 items',
                'Warranty & return-window countdowns',
                'Claim details (store, serial number, receipt reference)',
                'Expiring-soon dashboard',
            ],
            'pro_features': [
                'Unlimited items',
                'Receipt photo uploads stored with each item',
                'CSV export of your whole vault',
                'Priority email support',
            ],
        },
    },
    {
        'dir': 'rentproof',
        'app': 'ledger',
        'name': 'RentProof',
        'letter': 'R',
        'tagline': 'A complete, printable paper trail for every rent payment, repair and move-in condition.',
        'palette': palette(['#ecfdf5', '#d1fae5', '#a7f3d0', '#6ee7b7', '#34d399', '#10b981', '#059669', '#047857', '#065f46', '#064e3b', '#022c22']),
        'nav': [('My leases', 'home', "{% url 'home' %}"), ('New lease', 'lease_create', "{% url 'lease_create' %}")],
        'extra_requirements': ['pillow==13.0.0'],
        'extra_settings': (
            "FREE_LEASE_LIMIT = int(os.environ.get('FREE_LEASE_LIMIT', '1'))\n"
            "FREE_PAYMENT_LIMIT = int(os.environ.get('FREE_PAYMENT_LIMIT', '6'))\n"
        ),
        'extra_env': 'FREE_LEASE_LIMIT=1\nFREE_PAYMENT_LIMIT=6',
        'plan': {
            'name': 'Pro', 'free_name': 'Free', 'price': '$4.99/mo',
            'tagline': 'Protect your deposit and prove every payment.',
            'free_features': [
                '1 lease',
                'Up to 6 rent payments logged',
                'Maintenance & issue log',
                'Printable payment receipts',
            ],
            'pro_features': [
                'Unlimited leases & payments',
                'Photo evidence for move-in / move-out condition',
                'Printable Proof Pack (full tenancy record)',
                'CSV export of your ledger',
            ],
        },
    },
    {
        'dir': 'carecircle',
        'app': 'care',
        'name': 'CareCircle',
        'letter': 'C',
        'tagline': 'One shared place for the whole family to coordinate medications, appointments and care notes.',
        'palette': palette(['#fff1f2', '#ffe4e6', '#fecdd3', '#fda4af', '#fb7185', '#f43f5e', '#e11d48', '#be123c', '#9f1239', '#881337', '#4c0519']),
        'nav': [('Care circles', 'home', "{% url 'home' %}"), ('New recipient', 'recipient_create', "{% url 'recipient_create' %}")],
        'extra_requirements': [],
        'extra_settings': (
            "FREE_RECIPIENT_LIMIT = int(os.environ.get('FREE_RECIPIENT_LIMIT', '1'))\n"
            "FREE_MED_LIMIT = int(os.environ.get('FREE_MED_LIMIT', '3'))\n"
        ),
        'extra_env': 'FREE_RECIPIENT_LIMIT=1\nFREE_MED_LIMIT=3',
        'plan': {
            'name': 'Family Pro', 'free_name': 'Free', 'price': '$8.99/mo',
            'tagline': 'Coordinate care across the whole family with confidence.',
            'free_features': [
                '1 care recipient',
                'Up to 3 active medications',
                'Daily dose checklist & appointment calendar',
                'Care notes log',
            ],
            'pro_features': [
                'Unlimited care recipients & medications',
                'Invite family members to your circle',
                'Printable doctor-visit summary',
                'Full history of given and skipped doses',
            ],
        },
    },
    {
        'dir': 'duesdesk',
        'app': 'dues',
        'name': 'DuesDesk',
        'letter': 'D',
        'tagline': 'Dues, members and attendance for clubs, churches and teams - without the spreadsheet chaos.',
        'palette': palette(['#fffbeb', '#fef3c7', '#fde68a', '#fcd34d', '#fbbf24', '#f59e0b', '#d97706', '#b45309', '#92400e', '#78350f', '#451a03']),
        'nav': [('Groups', 'home', "{% url 'home' %}"), ('New group', 'group_create', "{% url 'group_create' %}")],
        'extra_requirements': [],
        'extra_settings': (
            "FREE_GROUP_LIMIT = int(os.environ.get('FREE_GROUP_LIMIT', '1'))\n"
            "FREE_MEMBER_LIMIT = int(os.environ.get('FREE_MEMBER_LIMIT', '15'))\n"
        ),
        'extra_env': 'FREE_GROUP_LIMIT=1\nFREE_MEMBER_LIMIT=15',
        'plan': {
            'name': 'Pro', 'free_name': 'Free', 'price': '$12/mo',
            'tagline': 'Run dues and attendance like a well-organised treasurer.',
            'free_features': [
                '1 group',
                'Up to 15 members',
                'Dues collection tracking per period',
                'Outstanding balance list',
            ],
            'pro_features': [
                'Unlimited groups & members',
                'Meeting attendance check-in',
                'Printable member statements & group reports',
                'CSV export of payments',
            ],
        },
    },
]

MANAGE_PY = '''#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import sys


def main():
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and available on your PYTHONPATH?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
'''

WSGI_PY = '''import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
application = get_wsgi_application()
'''

ASGI_PY = '''import os

from django.core.asgi import get_asgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
application = get_asgi_application()
'''

CONTEXT_PROCESSORS_PY = '''from django.conf import settings


def app_info(request):
    return {
        'APP_NAME': getattr(settings, 'APP_NAME', 'App'),
        'APP_TAGLINE': getattr(settings, 'APP_TAGLINE', ''),
    }
'''

SETTINGS_TMPL = '''"""Django settings for @@NAME@@ (@@DIR@@).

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


SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', 'django-insecure-dev-only-@@DIR@@-change-me')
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
    '@@APP@@',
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

STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage'},
}

MEDIA_URL = 'media/'
MEDIA_ROOT = Path(os.environ.get('MEDIA_ROOT', str(BASE_DIR / 'media')))

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'home'
LOGOUT_REDIRECT_URL = 'login'

APP_NAME = '@@NAME@@'
APP_TAGLINE = '@@TAGLINE@@'

# --- Billing: Polar.sh (merchant of record; handles sales tax/VAT globally) ---
# Leave the token / product id empty to run in demo mode (simulated upgrades).
POLAR_ACCESS_TOKEN = os.environ.get('POLAR_ACCESS_TOKEN', '').strip()
POLAR_PRODUCT_ID = os.environ.get('POLAR_PRODUCT_ID', '').strip()
POLAR_WEBHOOK_SECRET = os.environ.get('POLAR_WEBHOOK_SECRET', '').strip()
POLAR_SERVER = os.environ.get('POLAR_SERVER', 'production').strip().lower()  # or 'sandbox'
POLAR_WEBHOOK_TOLERANCE = int(os.environ.get('POLAR_WEBHOOK_TOLERANCE', '300'))

@@EXTRA_SETTINGS@@
BILLING_PLAN = @@PLAN@@
'''

URLS_PY = '''from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path


def healthz(request):
    return JsonResponse({'ok': True})


urlpatterns = [
    path('admin/', admin.site.urls),
    path('healthz/', healthz, name='healthz'),
    path('accounts/', include('accounts.urls')),
    path('billing/', include('billing.urls')),
    path('', include('@@APP@@.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
'''

BASE_TMPL = '''<!DOCTYPE html>
<html lang="en" class="h-full">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="@@C900@@">
  <meta name="description" content="@@TAGLINE@@">
  <title>{% block title %}@@NAME@@ - @@SHORTTAG@@{% endblock %}</title>
  <link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'%3E%3Crect width='100' height='100' rx='24' fill='%23@@C600HEX@@'/%3E%3Ctext x='50' y='71' font-size='60' text-anchor='middle' fill='white' font-family='Arial' font-weight='bold'%3E@@LETTER@@%3C/text%3E%3C/svg%3E">
  <script src="https://cdn.tailwindcss.com"></script>
  <script>
    tailwind.config = {
      theme: {
        extend: {
          colors: {
            brand: {
              50: '@@C50@@', 100: '@@C100@@', 200: '@@C200@@', 300: '@@C300@@', 400: '@@C400@@',
              500: '@@C500@@', 600: '@@C600@@', 700: '@@C700@@', 800: '@@C800@@', 900: '@@C900@@', 950: '@@C950@@'
            }
          },
          fontFamily: {
            sans: ['Inter', 'ui-sans-serif', 'system-ui', 'sans-serif'],
            display: ['"DM Sans"', 'ui-sans-serif', 'system-ui', 'sans-serif'],
          }
        }
      }
    }
  </script>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@500;600;700;800&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
  <style>
@@ROOTVARS@@
    *, *::before, *::after { box-sizing: border-box; }
    html { -webkit-text-size-adjust: 100%; }
    body { margin: 0; font-family: 'Inter', ui-sans-serif, system-ui, -apple-system, 'Segoe UI', sans-serif; background: #f8fafc; color: #0f172a; -webkit-font-smoothing: antialiased; }
    h1, h2, h3, h4, .font-display { font-family: 'DM Sans', ui-sans-serif, system-ui, sans-serif; letter-spacing: -0.01em; }
    .card { background: #fff; border: 1px solid #e2e8f0; border-radius: 16px; box-shadow: 0 1px 2px rgba(15,23,42,.04), 0 10px 30px -22px rgba(15,23,42,.30); }
    .btn { display: inline-flex; align-items: center; justify-content: center; gap: .45rem; font-weight: 600; font-size: .9rem; line-height: 1.1; padding: .68rem 1.05rem; border-radius: 10px; border: 1px solid transparent; cursor: pointer; text-decoration: none; transition: background-color .15s, border-color .15s, color .15s, box-shadow .15s; white-space: nowrap; font-family: inherit; }
    .btn:focus-visible { outline: none; box-shadow: 0 0 0 3px var(--brand-ring); }
    .btn-primary { background: var(--brand-600); color: #fff; box-shadow: 0 1px 2px rgba(15,23,42,.12); }
    .btn-primary:hover { background: var(--brand-700); color: #fff; }
    .btn-secondary { background: #fff; border-color: #cbd5e1; color: #0f172a; }
    .btn-secondary:hover { background: #f8fafc; border-color: #94a3b8; }
    .btn-danger { background: #fff; border-color: #fecaca; color: #b91c1c; }
    .btn-danger:hover { background: #fef2f2; }
    .btn-sm { padding: .42rem .7rem; font-size: .8rem; border-radius: 8px; }
    .btn-lg { padding: .85rem 1.35rem; font-size: 1rem; }
    .btn-block { width: 100%; }
    .form-input { display: block; width: 100%; border-radius: 10px; border: 1px solid #cbd5e1; padding: .62rem .8rem; font-size: .93rem; line-height: 1.45; color: #0f172a; background: #fff; font-family: inherit; }
    .form-input:focus { outline: none; border-color: var(--brand-500); box-shadow: 0 0 0 3px var(--brand-ring); }
    .form-input::placeholder { color: #94a3b8; }
    textarea.form-input { min-height: 88px; resize: vertical; }
    input[type=checkbox].form-check { width: 1.05rem; height: 1.05rem; accent-color: var(--brand-600); vertical-align: middle; }
    .label { display: block; font-size: .8rem; font-weight: 600; color: #334155; margin-bottom: .3rem; }
    .help { font-size: .76rem; color: #64748b; margin-top: .3rem; }
    .errorlist { list-style: none; margin: .3rem 0 0; padding: 0; color: #b91c1c; font-size: .78rem; }
    .badge { display: inline-flex; align-items: center; gap: .25rem; font-size: .72rem; font-weight: 600; line-height: 1; padding: .3rem .55rem; border-radius: 999px; white-space: nowrap; }
    .badge-green { background: #dcfce7; color: #166534; } .badge-amber { background: #fef3c7; color: #92400e; }
    .badge-red { background: #fee2e2; color: #991b1b; } .badge-slate { background: #e2e8f0; color: #334155; }
    .badge-blue { background: #dbeafe; color: #1e40af; } .badge-brand { background: var(--brand-100); color: var(--brand-800); }
    .nav-link { display: inline-flex; align-items: center; border-radius: 8px; padding: .45rem .7rem; font-size: .86rem; font-weight: 500; color: var(--brand-100); text-decoration: none; white-space: nowrap; }
    .nav-link:hover { background: rgba(255,255,255,.10); color: #fff; }
    .nav-link.active { background: var(--brand-800); color: #fff; }
    .link { color: var(--brand-700); font-weight: 600; text-decoration: none; }
    .link:hover { text-decoration: underline; }
    table.tbl { width: 100%; border-collapse: collapse; font-size: .9rem; }
    table.tbl th { text-align: left; font-size: .72rem; text-transform: uppercase; letter-spacing: .04em; color: #64748b; font-weight: 600; padding: .6rem .75rem; border-bottom: 1px solid #e2e8f0; white-space: nowrap; }
    table.tbl td { padding: .7rem .75rem; border-bottom: 1px solid #f1f5f9; vertical-align: top; }
    table.tbl tr:last-child td { border-bottom: 0; }
    .stat-value { font-family: 'DM Sans', ui-sans-serif, system-ui, sans-serif; font-weight: 800; font-size: 1.65rem; line-height: 1.1; letter-spacing: -0.02em; }
    @media print {
      .no-print { display: none !important; }
      body { background: #fff !important; }
      main { max-width: none !important; padding: 0 !important; }
      .card { box-shadow: none !important; }
    }
  </style>
  {% block head %}{% endblock %}
</head>
<body class="flex min-h-full flex-col">
  <header class="no-print sticky top-0 z-30 bg-brand-900 text-white shadow-md">
    <div class="mx-auto flex h-14 max-w-6xl items-center justify-between gap-3 px-4 sm:px-6">
      <div class="flex min-w-0 items-center gap-5">
        <a href="{% url 'home' %}" class="flex items-center gap-2 font-display text-lg font-extrabold tracking-tight text-white no-underline">
          <span class="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-white/15 text-sm">@@LETTER@@</span>
          <span class="truncate">@@NAME@@</span>
        </a>
        {% if user.is_authenticated %}
          <nav class="hidden items-center gap-1 md:flex">@@NAV_DESKTOP@@</nav>
        {% endif %}
      </div>
      <div class="flex shrink-0 items-center gap-2 text-sm">
        {% if user.is_authenticated %}
          {% if billing.is_pro %}
            <a href="{% url 'billing:upgrade' %}" class="badge bg-amber-400/25 text-amber-100 hover:bg-amber-400/40" title="{{ billing.plan_name }} plan active">&#9733; {{ billing.plan_name }}</a>
          {% else %}
            <a href="{% url 'billing:upgrade' %}" class="btn btn-sm bg-white text-brand-900 hover:bg-brand-50">Upgrade</a>
          {% endif %}
          <span class="hidden text-xs text-brand-100/80 sm:inline">{{ user.username }}</span>
          <form method="post" action="{% url 'logout' %}" class="m-0">{% csrf_token %}<button type="submit" class="cursor-pointer rounded-md border-0 bg-transparent px-2 py-1.5 text-xs font-medium text-brand-100 hover:bg-white/10 hover:text-white">Sign out</button></form>
        {% else %}
          <a href="{% url 'login' %}" class="rounded-md px-2.5 py-1.5 text-sm font-medium text-brand-100 no-underline hover:bg-white/10 hover:text-white">Sign in</a>
          <a href="{% url 'signup' %}" class="btn btn-sm bg-white text-brand-900 hover:bg-brand-50">Create account</a>
        {% endif %}
      </div>
    </div>
    {% if user.is_authenticated %}
      <nav class="flex items-center gap-1 overflow-x-auto px-4 pb-2 md:hidden">@@NAV_MOBILE@@</nav>
    {% endif %}
  </header>

  <main class="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-6 sm:py-8">
    {% if messages %}
      <div class="no-print mb-5 space-y-2">
        {% for message in messages %}
          <div class="rounded-xl border px-4 py-3 text-sm {% if message.tags == 'success' %}border-emerald-200 bg-emerald-50 text-emerald-900{% elif message.tags == 'error' %}border-red-200 bg-red-50 text-red-900{% elif message.tags == 'warning' %}border-amber-200 bg-amber-50 text-amber-900{% else %}border-sky-200 bg-sky-50 text-sky-900{% endif %}">{{ message }}</div>
        {% endfor %}
      </div>
    {% endif %}
    {% block content %}{% endblock %}
  </main>

  <footer class="no-print py-6 text-center text-xs text-slate-400">
    @@NAME@@ &middot; <a href="{% url 'billing:upgrade' %}" class="text-slate-400 hover:text-slate-600">Pricing</a>
  </footer>
  {% block scripts %}{% endblock %}
</body>
</html>
'''

BUILD_SH = '''#!/usr/bin/env bash
# Render build script. Runs inside the app's rootDir.
set -o errexit

pip install --upgrade pip
pip install -r requirements.txt

python manage.py collectstatic --noinput
python manage.py migrate --noinput
'''

GITIGNORE = '''# Python
__pycache__/
*.py[cod]
*.sqlite3
*.db
db.sqlite3

# Django
/media/
/staticfiles/
*.log
.env

# Env / editors
.venv/
venv/
.DS_Store
Thumbs.db
.idea/
.vscode/
'''


def q(s):
    return s.replace("'", "\\'")


def render_yaml(apps):
    lines = [
        '# yaml-language-server: $schema=https://render.com/schema/render.yaml',
        '# Render Blueprint for the four SaaS apps (one web service + one Postgres each).',
        '# Deploy: push this repo to GitHub, then Render Dashboard -> New -> Blueprint -> pick the repo.',
        '# After the first deploy, add the Polar env vars per service (see DEPLOY.md).',
        '',
        'databases:',
    ]
    for a in apps:
        d = a['dir']
        lines += [
            f'  - name: {d}-db',
            f'    databaseName: {d}',
            f'    user: {d}',
            '    plan: free  # free Postgres expires 30 days after creation - upgrade to a paid plan for production',
        ]
    lines += ['', 'services:']
    for a in apps:
        d = a['dir']
        lines += [
            f'  - type: web',
            f'    name: {d}',
            f'    runtime: python',
            f'    plan: free  # free instances sleep after 15 min idle; switch to starter for always-on',
            f'    rootDir: {d}',
            f'    buildCommand: bash ./build.sh',
            f'    startCommand: gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 60',
            f'    healthCheckPath: /healthz/',
            f'    envVars:',
            f'      - key: DATABASE_URL',
            f'        fromDatabase:',
            f'          name: {d}-db',
            f'          property: connectionString',
            f'      - key: DJANGO_SECRET_KEY',
            f'        generateValue: true',
            f'      - key: DJANGO_DEBUG',
            f'        value: "0"',
            f'      - key: PYTHON_VERSION',
            f'        value: "3.13.5"',
        ]
    return '\n'.join(lines) + '\n'


def build_app(a):
    out = ROOT / a['dir']
    (out / 'config').mkdir(parents=True, exist_ok=True)
    (out / 'templates').mkdir(parents=True, exist_ok=True)

    plan = repr(a['plan'])
    settings = (SETTINGS_TMPL
                .replace('@@NAME@@', a['name'])
                .replace('@@DIR@@', a['dir'])
                .replace('@@APP@@', a['app'])
                .replace('@@TAGLINE@@', q(a['tagline']))
                .replace('@@EXTRA_SETTINGS@@', a['extra_settings'])
                .replace('@@PLAN@@', plan))
    (out / 'config' / 'settings.py').write_text(settings, encoding='utf-8')
    (out / 'config' / '__init__.py').write_text('', encoding='utf-8')
    (out / 'config' / 'urls.py').write_text(URLS_PY.replace('@@APP@@', a['app']), encoding='utf-8')
    (out / 'config' / 'wsgi.py').write_text(WSGI_PY, encoding='utf-8')
    (out / 'config' / 'asgi.py').write_text(ASGI_PY, encoding='utf-8')
    (out / 'config' / 'context_processors.py').write_text(CONTEXT_PROCESSORS_PY, encoding='utf-8')
    (out / 'manage.py').write_text(MANAGE_PY, encoding='utf-8')

    c = a['palette']
    rootvars = '    :root { ' + ' '.join(f'--brand-{k}: {v};' for k, v in c.items()) + ' --brand-ring: ' + c['200'] + '; }'
    nav_desktop = ''.join(
        '<a href="' + url + '" class="nav-link' + ('{% if request.resolver_match.url_name == \'' + name + '\' %} active{% endif %}' if name else '') + '">' + label + '</a>'
        for label, name, url in a['nav']
    )
    nav_mobile = ''.join(
        '<a href="' + url + '" class="inline-flex shrink-0 items-center rounded-md px-2.5 py-1.5 text-xs font-medium text-brand-100 no-underline hover:bg-white/10 hover:text-white' + ('{% if request.resolver_match.url_name == \'' + name + '\' %} bg-white/15 text-white{% endif %}' if name else '') + '">' + label + '</a>'
        for label, name, url in a['nav']
    )
    shorttag = a['tagline'].split('.')[0][:48]
    base = (BASE_TMPL
            .replace('@@ROOTVARS@@', rootvars)
            .replace('@@NAV_DESKTOP@@', nav_desktop)
            .replace('@@NAV_MOBILE@@', nav_mobile)
            .replace('@@NAME@@', a['name'])
            .replace('@@LETTER@@', a['letter'])
            .replace('@@TAGLINE@@', a['tagline'].replace('"', '&quot;'))
            .replace('@@SHORTTAG@@', shorttag)
            .replace('@@C900@@', c['900'])
            .replace('@@C600HEX@@', c['600'].lstrip('#'))
            .replace('@@C950@@', c['950']).replace('@@C900@@', c['900']).replace('@@C800@@', c['800'])
            .replace('@@C700@@', c['700']).replace('@@C600@@', c['600']).replace('@@C500@@', c['500'])
            .replace('@@C400@@', c['400']).replace('@@C300@@', c['300']).replace('@@C200@@', c['200'])
            .replace('@@C100@@', c['100']).replace('@@C50@@', c['50']))
    (out / 'templates' / 'base.html').write_text(base, encoding='utf-8')

    reqs = ['Django==6.1.4', 'gunicorn==23.0.0', 'whitenoise==6.11.0', 'psycopg[binary]==3.3.10', 'requests==2.34.2'] + a['extra_requirements']
    (out / 'requirements.txt').write_text('\n'.join(reqs) + '\n', encoding='utf-8')
    (out / '.python-version').write_text('3.13\n', encoding='utf-8')
    (out / 'build.sh').write_text(BUILD_SH, encoding='utf-8', newline='\n')
    (out / '.gitignore').write_text(GITIGNORE, encoding='utf-8')
    env_example = (
        '# Copy this file to .env and fill in the values. Real environment variables win over .env.\n'
        '# With no POLAR_* values the app runs in demo billing mode (upgrades are simulated, no charges).\n'
        'DJANGO_SECRET_KEY=change-me-to-a-long-random-string\n'
        'DJANGO_DEBUG=1\n'
        '# DATABASE_URL=postgresql://user:password@host:5432/dbname   # unset -> local SQLite\n'
        '# APP_BASE_URL=https://your-service.onrender.com\n'
        '# POLAR_ACCESS_TOKEN=polar_oat_...\n'
        '# POLAR_PRODUCT_ID=00000000-0000-0000-0000-000000000000\n'
        '# POLAR_WEBHOOK_SECRET=whsec_...\n'
        '# POLAR_SERVER=production\n'
        + a['extra_env'] + '\n'
    )
    (out / '.env.example').write_text(env_example, encoding='utf-8')

    # Copy the shared kit apps into the project so each app folder is self-contained.
    for kit in ('billing', 'accounts'):
        dest = out / kit
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(HERE / kit, dest, ignore=shutil.ignore_patterns('__pycache__', '*.pyc', 'migrations'))
    (out / a['app']).mkdir(exist_ok=True)
    print(f'scaffolded {a["dir"]}')


def main():
    wanted = set(sys.argv[1:])
    apps = [a for a in APPS if not wanted or a['app'] in wanted or a['dir'] in wanted]
    for a in apps:
        build_app(a)
    if not wanted:
        (ROOT / 'render.yaml').write_text(render_yaml(APPS), encoding='utf-8')
        print('wrote render.yaml')


if __name__ == '__main__':
    main()
