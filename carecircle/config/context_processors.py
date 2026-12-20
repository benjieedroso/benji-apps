import os

from django.conf import settings


def app_info(request):
    return {
        'APP_NAME': getattr(settings, 'APP_NAME', 'App'),
        'APP_TAGLINE': getattr(settings, 'APP_TAGLINE', ''),
    }


SUITE = [
    ('oncosync', 'OncoSync', 'Clinical case records & tumour markers', 'URL_ONCOSYNC', 'https://oncosync.onrender.com', 'http://127.0.0.1:8000'),
    ('warrantyvault', 'WarrantyVault', 'Receipts, warranties & return windows', 'URL_WARRANTYVAULT', 'https://warrantyvault.onrender.com', 'http://127.0.0.1:8001'),
    ('rentproof', 'RentProof', 'Rent payments, repairs & deposit proof', 'URL_RENTPROOF', 'https://rentproof.onrender.com', 'http://127.0.0.1:8002'),
    ('carecircle', 'CareCircle', 'Family caregiving, meds & appointments', 'URL_CARECIRCLE', 'https://carecircle.onrender.com', 'http://127.0.0.1:8003'),
    ('duesdesk', 'DuesDesk', 'Club dues, attendance & statements', 'URL_DUESDESK', 'https://duesdesk.onrender.com', 'http://127.0.0.1:8004'),
]


def suite(request):
    """Links to the other apps in the suite. Local ports in dev, onrender.com in production."""
    on_render = bool(os.environ.get('RENDER'))
    current = getattr(settings, 'SUITE_KEY', '')
    apps = []
    for key, name, tagline, env, prod, dev in SUITE:
        url = (os.environ.get(env) or (prod if on_render else dev)).rstrip('/')
        apps.append({'key': key, 'name': name, 'tagline': tagline, 'url': url, 'current': key == current})
    return {'suite_apps': apps}
