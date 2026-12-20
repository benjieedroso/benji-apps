from django.contrib import admin

from .models import Attendance, DuesPayment, Group, Meeting, Member


class MemberInline(admin.TabularInline):
    model = Member
    extra = 0


@admin.register(Group)
class GroupAdmin(admin.ModelAdmin):
    list_display = ('name', 'owner', 'dues_amount', 'currency', 'cycle')
    search_fields = ('name', 'owner__username')
    inlines = [MemberInline]


@admin.register(Member)
class MemberAdmin(admin.ModelAdmin):
    list_display = ('name', 'group', 'email', 'is_active', 'joined_on')
    list_filter = ('is_active', 'group')
    search_fields = ('name', 'email', 'group__name')


@admin.register(DuesPayment)
class DuesPaymentAdmin(admin.ModelAdmin):
    list_display = ('member', 'period', 'amount', 'paid_on', 'method', 'recorded_by')
    list_filter = ('method', 'period')
    search_fields = ('member__name', 'reference', 'period')


class AttendanceInline(admin.TabularInline):
    model = Attendance
    extra = 0


@admin.register(Meeting)
class MeetingAdmin(admin.ModelAdmin):
    list_display = ('title', 'group', 'date')
    search_fields = ('title', 'group__name')
    inlines = [AttendanceInline]


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ('meeting', 'member', 'status')
    list_filter = ('status',)
