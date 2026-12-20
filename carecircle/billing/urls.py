from django.urls import path

from . import views

app_name = 'billing'

urlpatterns = [
    path('', views.upgrade, name='upgrade'),
    path('checkout/', views.checkout, name='checkout'),
    path('success/', views.success, name='success'),
    path('portal/', views.portal, name='portal'),
    path('demo-reset/', views.demo_reset, name='demo_reset'),
    path('webhook/', views.webhook, name='webhook'),
]
