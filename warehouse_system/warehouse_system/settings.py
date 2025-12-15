"""
Django settings for warehouse_system project.
"""
import os
import json
from pathlib import Path
from dotenv import load_dotenv

# loading local develop enviroment variables
load_dotenv('.env.local')

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY")
DEBUG = (os.environ.get('DEBUG') == "True")
ALLOWED_HOSTS = os.getenv("DJANGO_ALLOWED_HOSTS","127.0.0.1").split(",")
CSRF_TRUSTED_ORIGINS = os.getenv("DJANGO_CSRF_TRUSTED_ORIGINS","https://127.0.0.1").split(",")

# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'users',
    'orders',
    'packages',
    'bin',
    'graph_mapper'
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'warehouse_system.middleware.auto_logout.AutoLogoutMiddleware',
]

ROOT_URLCONF = 'warehouse_system.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': ['templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'users.context_processors.idle_timeout',
            ],
        },
    },
]

WSGI_APPLICATION = 'warehouse_system.wsgi.application'

DATABASES = {
    'default': {
        'ENGINE': os.getenv('DATABASE_ENGINE', 'django.db.backends.postgresql'),
        'NAME': os.getenv('DATABASE_NAME', 'warehouse_db'),
        'USER': os.getenv('DATABASE_USERNAME', 'postgres'),
        'PASSWORD': os.getenv('DATABASE_PASSWORD', 'secret'),
        'HOST': os.getenv('DATABASE_HOST', '127.0.0.1'),
        'PORT': os.getenv('DATABASE_PORT', 5432),
    },
}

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

LANGUAGE_CODE = 'en-us'
TIME_ZONE = "Europe/Warsaw"
USE_I18N = True
USE_TZ = True


# Static files (CSS, JavaScript, Images)
STATIC_URL = 'static/'
STATICFILES_DIRS = [os.path.join(BASE_DIR, 'static')]

MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

INTERNAL_IPS = [
    "127.0.0.1",
]

LOGIN_URL = '/users/login/'

# Automatically logging out user after some idle time
# provided values are in minutes
LOGOUT_DELAY = 5
LOGOUT_WARNING = 1

### WAREHOUSE SETTINGS
# Set path for config file, globally used
CONFIG_PATH = os.path.join(BASE_DIR, "warehouse_utils", "warehouse_graph_config.json")

# Set path for mapping file
MAPPING_PATH = os.path.join(BASE_DIR, "warehouse_utils", "warehouse_mapping.json")

# Set default values for pallets
PALLET_DIMS = [1.2, 0.8, 1.23]
PALLET_MAX_WEIGHT = 1200.0
VOXELS_SIZE = 0.05
BEAM_WIDTH = 12

# Set default values for pallete packing
PALLET_OPTIMAL_FILL = 0.85
WEIGHT_TOLERANCE_RATIO = 2.0
MAX_POS_PER_ORIENT = 20
MIN_SUPPORT = 1.0
MIN_BASE_RATIO = 0.5
MIN_STACK_WEIGHT = 10
BALANCE_TOLERANCE = 0.10
PERFORMANCE_TRACKING = True

# Set default weight/volume/distance scoring values 
# CAN BE CHANGED ONLY BY SYSTEM ADMIN
WEIGHT_FACTOR = 0.6
VOLUME_FACTOR = 0.9
DISTANCE_FACTOR = 0.6

# Parameter to decide when system switches from the exact TSP path search to greedy heuristics
HEURISTIC_CUTOFF = 9

# dimensions used to scale, convert the coords from warehouse graph schema to real-world distances (values in meters)
WAREHOUSE_PLAN_WIDTH_M  = 112.0
WAREHOUSE_PLAN_HEIGHT_M = 100.0