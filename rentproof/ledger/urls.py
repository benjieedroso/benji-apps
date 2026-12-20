from django.urls import path

from . import views

urlpatterns = [
    path('', views.home, name='home'),

    path('leases/new/', views.lease_create, name='lease_create'),
    path('leases/<int:pk>/', views.lease_detail, name='lease_detail'),
    path('leases/<int:pk>/edit/', views.lease_edit, name='lease_edit'),
    path('leases/<int:pk>/delete/', views.lease_delete, name='lease_delete'),
    path('leases/<int:pk>/proof-pack/', views.proof_pack, name='proof_pack'),
    path('leases/<int:pk>/export.csv', views.export_csv, name='export_csv'),

    path('leases/<int:lease_pk>/payments/new/', views.payment_create, name='payment_create'),
    path('payments/<int:pk>/edit/', views.payment_edit, name='payment_edit'),
    path('payments/<int:pk>/delete/', views.payment_delete, name='payment_delete'),
    path('payments/<int:pk>/receipt/', views.receipt_print, name='receipt_print'),

    path('leases/<int:lease_pk>/evidence/new/', views.evidence_create, name='evidence_create'),
    path('evidence/<int:pk>/delete/', views.evidence_delete, name='evidence_delete'),

    path('leases/<int:lease_pk>/issues/new/', views.issue_create, name='issue_create'),
    path('issues/<int:pk>/status/', views.issue_cycle_status, name='issue_cycle_status'),
    path('issues/<int:pk>/delete/', views.issue_delete, name='issue_delete'),
]
