from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / '.env')

# Em produção tudo vem das variáveis de ambiente da Vercel; no computador, do .env.
DEBUG = env.bool('DEBUG', default=False)

SECRET_KEY = env('SECRET_KEY', default='django-insecure-so-para-desenvolvimento' if DEBUG else environ.Env.NOTSET)

# Domínio próprio, se houver, entra por ALLOWED_HOSTS / CSRF_TRUSTED_ORIGINS no painel.
ALLOWED_HOSTS = env.list('ALLOWED_HOSTS', default=['127.0.0.1', 'localhost'])
CSRF_TRUSTED_ORIGINS = env.list('CSRF_TRUSTED_ORIGINS', default=[])

# A Vercel define VERCEL=1 nos deploys; os endereços dela terminam em .vercel.app.
# CSRF não precisa de entrada para eles: o Django já aceita POST vindo do próprio endereço, e um
# curinga '*.vercel.app' confiaria em qualquer site publicado por outra pessoa.
NA_VERCEL = env.bool('VERCEL', default=False)
if NA_VERCEL:
    ALLOWED_HOSTS.append('.vercel.app')

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'core',
    'acesso',
    'cadastros',
    'cronograma',
    'presenca',
    'relatorios',
    'responsabilidades',
]

AUTH_USER_MODEL = 'acesso.Usuario'

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.auth.middleware.LoginRequiredMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'core.menu.menu',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

# Produção: DATABASE_URL (a string de conexão do Neon). Local: as variáveis DB_* do .env.
if env('DATABASE_URL', default=''):
    DATABASES = {'default': env.db('DATABASE_URL')}
    # Conexão "pooled" do Neon (PgBouncer em modo transação): cursores no servidor não funcionam.
    DATABASES['default']['DISABLE_SERVER_SIDE_CURSORS'] = True
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': env('DB_NAME'),
            'USER': env('DB_USER'),
            'PASSWORD': env('DB_PASSWORD'),
            'HOST': env('DB_HOST'),
            'PORT': env('DB_PORT'),
        }
    }
# Em serverless cada instância pode congelar a qualquer momento: não segurar conexão aberta.
DATABASES['default']['CONN_MAX_AGE'] = 0 if NA_VERCEL else 60
DATABASES['default']['CONN_HEALTH_CHECKS'] = True
# Sessões de trabalho em paralelo (uma worktree cada) usam o mesmo Postgres: cada uma dá
# um nome próprio ao banco de teste, senão um `manage.py test` apaga o banco do outro.
if env('DB_TEST_NAME', default=''):
    DATABASES['default']['TEST'] = {'NAME': env('DB_TEST_NAME')}

# O app fica na internet: senha curta ou comum cai em poucas tentativas.
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 8}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# O limite de tentativas de login (acesso/backends.py) vale para a tela do app e para o /admin/.
AUTHENTICATION_BACKENDS = ['acesso.backends.BackendComLimite']

LANGUAGE_CODE = 'pt-br'

TIME_ZONE = 'America/Sao_Paulo'

USE_I18N = True

USE_TZ = True

STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    # Nome com hash e compressão só em produção, onde o collectstatic roda a cada deploy.
    # No computador (DEBUG=True, inclusive nos testes), o manifesto procuraria em staticfiles/
    # todo arquivo novo e derrubaria a página até alguém rodar o collectstatic de novo.
    'staticfiles': {
        'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage' if DEBUG
        else 'whitenoise.storage.CompressedManifestStaticFilesStorage',
    },
}
# Arquivo que ainda não passou pelo collectstatic (testes, desenvolvimento) é servido pelo nome
# normal, em vez de derrubar a página com "Missing staticfiles manifest entry".
WHITENOISE_MANIFEST_STRICT = False

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    # HSTS: o navegador passa a usar só HTTPS neste endereço durante o prazo (30 dias). Sem
    # includeSubDomains e sem preload, que afetariam o resto de um domínio próprio e custam a desfazer.
    SECURE_HSTS_SECONDS = env.int('SECURE_HSTS_SECONDS', default=60 * 60 * 24 * 30)

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

LOGIN_URL = "acesso:login"
LOGIN_REDIRECT_URL = "acesso:home"
LOGOUT_REDIRECT_URL = "acesso:login"
