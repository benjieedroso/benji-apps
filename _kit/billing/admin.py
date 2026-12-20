from django.contrib import admin

from .models import BillingProfile, WebhookEvent


@admin.register(BillingProfile)
class BillingProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'plan', 'status', 'polar_customer_id', 'polar_subscription_id', 'current_period_end', 'updated_at')
    list_filter = ('plan', 'status')
    search_fields = ('user__username', 'user__email', 'polar_customer_id', 'polar_subscription_id')
    readonly_fields = ('updated_at',)


@admin.register(WebhookEvent)
class WebhookEventAdmin(admin.ModelAdmin):
    list_display = ('event_id', 'event_type', 'received_at')
    search_fields = ('event_id', 'event_type')
    readonly_fields = ('event_id', 'event_type', 'received_at')
