from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.urls import include, path, re_path
from django.views.static import serve as serve_media


@login_required
def protected_media(request, path):
    """Serve uploaded evidence photos only to signed-in users (also works when DEBUG=0)."""
    return serve_media(request, path, document_root=settings.MEDIA_ROOT)


def healthz(request):
    return JsonResponse({'ok': True})


urlpatterns = [
    path('admin/', admin.site.urls),
    path('healthz/', healthz, name='healthz'),
    path('accounts/', include('accounts.urls')),
    path('billing/', include('billing.urls')),
    re_path(r'^media/(?P<path>.*)$', protected_media, name='protected_media'),
    path('ai/', include('localai.urls')),
    path('', include('ledger.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
