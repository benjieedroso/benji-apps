from django.conf import settings


def app_info(request):
    return {
        'APP_NAME': getattr(settings, 'APP_NAME', 'App'),
        'APP_TAGLINE': getattr(settings, 'APP_TAGLINE', ''),
    }
