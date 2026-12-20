from django.urls import path

from . import views

urlpatterns = [
    path('draft/', views.draft, name='ai_draft'),
]
