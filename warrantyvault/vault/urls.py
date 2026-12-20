from django.urls import path

from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('items/new/', views.item_create, name='item_create'),
    path('items/<int:pk>/', views.item_detail, name='item_detail'),
    path('items/<int:pk>/edit/', views.item_edit, name='item_edit'),
    path('items/<int:pk>/delete/', views.item_delete, name='item_delete'),
    path('export.csv', views.export_csv, name='export_csv'),
]
