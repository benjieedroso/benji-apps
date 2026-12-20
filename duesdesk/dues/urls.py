from django.urls import path

from . import views

urlpatterns = [
    path('', views.home, name='home'),

    path('groups/new/', views.group_create, name='group_create'),
    path('groups/<int:pk>/', views.group_detail, name='group_detail'),
    path('groups/<int:pk>/edit/', views.group_edit, name='group_edit'),
    path('groups/<int:pk>/delete/', views.group_delete, name='group_delete'),
    path('groups/<int:pk>/report/', views.group_report, name='group_report'),
    path('groups/<int:pk>/export.csv', views.export_csv, name='export_csv'),

    path('groups/<int:group_pk>/members/new/', views.member_create, name='member_create'),
    path('members/<int:pk>/edit/', views.member_edit, name='member_edit'),
    path('members/<int:pk>/delete/', views.member_delete, name='member_delete'),
    path('members/<int:pk>/statement/', views.member_statement, name='member_statement'),

    path('groups/<int:group_pk>/payments/new/', views.payment_create, name='payment_create'),
    path('groups/<int:group_pk>/members/<int:member_pk>/payments/new/', views.payment_create, name='member_payment_create'),
    path('payments/<int:pk>/delete/', views.payment_delete, name='payment_delete'),

    path('groups/<int:group_pk>/meetings/new/', views.meeting_create, name='meeting_create'),
    path('meetings/<int:pk>/delete/', views.meeting_delete, name='meeting_delete'),
    path('meetings/<int:pk>/checkin/', views.meeting_checkin, name='meeting_checkin'),
]
