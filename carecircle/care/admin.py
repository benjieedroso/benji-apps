from django.contrib import admin

from .models import Appointment, CareNote, DoseLog, Medication, Membership, Recipient


class MembershipInline(admin.TabularInline):
    model = Membership
    extra = 0


@admin.register(Recipient)
class RecipientAdmin(admin.ModelAdmin):
    list_display = ('name', 'owner', 'relationship', 'invite_code', 'created_at')
    search_fields = ('name', 'owner__username', 'invite_code')
    inlines = [MembershipInline]


@admin.register(Medication)
class MedicationAdmin(admin.ModelAdmin):
    list_display = ('name', 'recipient', 'dose', 'frequency', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('name', 'recipient__name')


@admin.register(DoseLog)
class DoseLogAdmin(admin.ModelAdmin):
    list_display = ('medication', 'date', 'given', 'recorded_by')
    list_filter = ('given', 'date')


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ('title', 'recipient', 'starts_at', 'completed')
    list_filter = ('completed',)


@admin.register(CareNote)
class CareNoteAdmin(admin.ModelAdmin):
    list_display = ('recipient', 'category', 'author', 'created_at')
    list_filter = ('category',)
