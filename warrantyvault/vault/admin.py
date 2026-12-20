from django.contrib import admin

from .models import Item


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = ('name', 'owner', 'category', 'purchase_date', 'warranty_months', 'store')
    list_filter = ('category',)
    search_fields = ('name', 'brand', 'serial_number', 'owner__username')
