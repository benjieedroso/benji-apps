from django.urls import path

from . import views

urlpatterns = [
    path('brief/', views.brief, name='ai_brief'),
]
