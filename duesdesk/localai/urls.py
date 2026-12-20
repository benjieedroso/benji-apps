from django.urls import path

from . import views

urlpatterns = [
    path('reminder/', views.reminder, name='ai_reminder'),
    path('summary/', views.summary, name='ai_summary'),
]
