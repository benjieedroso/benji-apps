from django.conf import settings


def local_ai(request):
    return {'ai_enabled': bool(getattr(settings, 'AI_ENABLED', False))}
