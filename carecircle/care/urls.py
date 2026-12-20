from django.urls import path

from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('invite/join/', views.invite_join, name='invite_join'),

    path('recipients/new/', views.recipient_create, name='recipient_create'),
    path('recipients/<int:pk>/', views.recipient_detail, name='recipient_detail'),
    path('recipients/<int:pk>/edit/', views.recipient_edit, name='recipient_edit'),
    path('recipients/<int:pk>/delete/', views.recipient_delete, name='recipient_delete'),
    path('recipients/<int:pk>/regenerate-code/', views.regenerate_code, name='regenerate_code'),
    path('recipients/<int:pk>/summary/', views.summary_print, name='summary_print'),
    path('memberships/<int:pk>/remove/', views.member_remove, name='member_remove'),

    path('recipients/<int:recipient_pk>/medications/new/', views.med_create, name='med_create'),
    path('medications/<int:med_pk>/edit/', views.med_edit, name='med_edit'),
    path('medications/<int:med_pk>/delete/', views.med_delete, name='med_delete'),
    path('medications/<int:med_pk>/dose/', views.dose_mark, name='dose_mark'),

    path('recipients/<int:recipient_pk>/appointments/new/', views.appointment_create, name='appointment_create'),
    path('appointments/<int:appt_pk>/edit/', views.appointment_edit, name='appointment_edit'),
    path('appointments/<int:appt_pk>/delete/', views.appointment_delete, name='appointment_delete'),

    path('recipients/<int:recipient_pk>/notes/new/', views.note_create, name='note_create'),
    path('notes/<int:pk>/delete/', views.note_delete, name='note_delete'),
]
