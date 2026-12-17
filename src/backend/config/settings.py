import os
import sys
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')


def env_list(name, default=''):
    return [v.strip() for v in os.getenv(name, default).split(',') if v.strip()]


DEBUG = os.getenv('DEBUG', 'False').lower() == 'true'

SECRET_KEY = os.getenv('SECRET_KEY') or ('dev-only-insecure-key' if DEBUG else None)
if not SECRET_KEY:
    raise ImproperlyConfigured('SECRET_KEY is required when DEBUG is off.')

ALLOWED_HOSTS = env_list('ALLOWED_HOSTS', 'localhost,127.0.0.1')
if os.getenv('RENDER_EXTERNAL_HOSTNAME'):
    ALLOWED_HOSTS.append(os.environ['RENDER_EXTERNAL_HOSTNAME'])

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'rest_framework.authtoken',
    'corsheaders',
    'apps.common',
    'apps.accounts.apps.AccountsConfig',
    'apps.catalog.apps.CatalogConfig',
    'apps.files.apps.FilesConfig',
    'apps.reports.apps.ReportsConfig',
    'apps.workorders.apps.WorkOrdersConfig',
    'apps.notifications.apps.NotificationsConfig',
    'apps.chat.apps.ChatConfig',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'apps.common.middleware.RequestSizeLimitMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'
WSGI_APPLICATION = 'config.wsgi.application'

TEMPLATES = [{
    'BACKEND': 'django.template.backends.django.DjangoTemplates',
    'DIRS': [],
    'APP_DIRS': True,
    'OPTIONS': {'context_processors': [
        'django.template.context_processors.request',
        'django.contrib.auth.context_processors.auth',
        'django.contrib.messages.context_processors.messages',
    ]},
}]

TESTING = sys.argv[1:2] == ['test']
DATABASE_URL = os.getenv('TEST_DATABASE_URL' if TESTING else 'DATABASE_URL')
if DATABASE_URL:
    DATABASES = {'default': dj_database_url.parse(
        DATABASE_URL, conn_max_age=60, conn_health_checks=True)}
elif DEBUG:
    DATABASES = {'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }}
else:
    raise ImproperlyConfigured('DATABASE_URL is required when DEBUG is off.')

AUTH_USER_MODEL = 'accounts.User'

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': f'django.contrib.auth.password_validation.{name}'}
    for name in (
        'UserAttributeSimilarityValidator',
        'MinimumLengthValidator',
        'CommonPasswordValidator',
        'NumericPasswordValidator',
    )
]

AUTH_PASSWORD_VALIDATORS.append(
    {'NAME': 'apps.accounts.validators.ComplexityValidator'})

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.TokenAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': ['rest_framework.permissions.IsAuthenticated'],
    'DEFAULT_RENDERER_CLASSES': ['rest_framework.renderers.JSONRenderer'],
    'DEFAULT_PAGINATION_CLASS': 'apps.common.pagination.PagePagination',
    'EXCEPTION_HANDLER': 'apps.common.exceptions.exception_handler',
    'NON_FIELD_ERRORS_KEY': 'nonFieldErrors',  # e.g. a wrong password
    'NUM_PROXIES': int(os.getenv('NUM_PROXIES', '1')),  # proxies in front of Django (Render)
}

CORS_ALLOWED_ORIGINS = env_list(
    'CORS_ALLOWED_ORIGINS', 'http://localhost:5173,http://127.0.0.1:5173')

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Ho_Chi_Minh'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage'},
}

# File storage (Phase 2). Private Supabase bucket; the service-role key must stay
# on the server and never reach the frontend.
SUPABASE_URL = os.getenv('SUPABASE_URL', '')
SUPABASE_SERVICE_ROLE_KEY = os.getenv('SUPABASE_SERVICE_ROLE_KEY', '')
SUPABASE_BUCKET = os.getenv('SUPABASE_BUCKET', 'infraline-attachments')
FILE_STORAGE_BACKEND = os.getenv(
    'FILE_STORAGE_BACKEND', 'apps.files.storage.SupabaseStorage')
MAX_UPLOAD_BYTES = 10 * 1024 * 1024               # NFR-07: 10 MB per file
TOTAL_STORAGE_QUOTA_BYTES = 800 * 1024 * 1024     # NFR-07: 800 MB in total
MAX_FILES_PER_REPORT = 10                         # Phase 3 limit, not from the PA docs
SIGNED_URL_TTL_SECONDS = int(os.getenv('SIGNED_URL_TTL_SECONDS', '600'))

# Closure email (Phase 7). Tests always use the in-memory client.
EMAIL_CLIENT = (
    'apps.notifications.email_client.InMemoryEmailClient' if TESTING
    else 'apps.notifications.email_client.MailjetClient')
MAILJET_API_KEY = os.getenv('MAILJET_API_KEY', '')
MAILJET_SECRET_KEY = os.getenv('MAILJET_SECRET_KEY', '')
MAILJET_SENDER_EMAIL = os.getenv('MAILJET_SENDER_EMAIL', '')
MAILJET_SENDER_NAME = os.getenv('MAILJET_SENDER_NAME', 'InfraLine')

# ---------------------------------------------------------------- Phase 9: hardening
ADMIN_URL = os.getenv('ADMIN_URL', 'admin').strip('/') + '/'

# Login throttle counters live in the cache. The in-memory cache is per Gunicorn worker,
# so production uses a database table (run `python manage.py createcachetable` once).
if TESTING or DEBUG:
    CACHES = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}
else:
    CACHES = {'default': {
        'BACKEND': 'django.core.cache.backends.db.DatabaseCache',
        'LOCATION': 'infraline_cache'}}

LOGIN_THROTTLE_RATES = {  # relaxed under `manage.py test`; the throttle tests override them
    'login_ip': '100000/min' if TESTING else os.getenv('LOGIN_RATE_PER_IP', '30/min'),
    'login_identifier': (
        '100000/min' if TESTING else os.getenv('LOGIN_RATE_PER_IDENTIFIER', '10/min')),
}

MAX_JSON_REQUEST_BYTES = 1 * 1024 * 1024
MAX_UPLOAD_REQUEST_BYTES = MAX_FILES_PER_REPORT * MAX_UPLOAD_BYTES + 1024 * 1024

SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
SECURE_REFERRER_POLICY = 'same-origin'

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(os.getenv('SECURE_HSTS_SECONDS', '31536000'))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    if not TESTING:  # the test client speaks plain http
        SECURE_SSL_REDIRECT = True
        SECURE_REDIRECT_EXEMPT = [r'^api/health$']  # Render's health check is plain http