from django.contrib import admin

from .models import Evidence, Issue, Lease, Payment


class PaymentInline(admin.TabularInline):
    model = Payment
    extra = 0


@admin.register(Lease)
class LeaseAdmin(admin.ModelAdmin):
    list_display = ('label', 'owner', 'monthly_rent', 'move_in_date', 'move_out_date')
    search_fields = ('label', 'address', 'owner__username')
    inlines = [PaymentInline]


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('lease', 'period', 'paid_on', 'amount', 'method', 'reference')
    list_filter = ('method',)
    search_fields = ('lease__label', 'period', 'reference')


@admin.register(Evidence)
class EvidenceAdmin(admin.ModelAdmin):
    list_display = ('title', 'lease', 'kind', 'taken_on')
    list_filter = ('kind',)


@admin.register(Issue)
class IssueAdmin(admin.ModelAdmin):
    list_display = ('title', 'lease', 'status', 'reported_on', 'resolved_on')
    list_filter = ('status',)
