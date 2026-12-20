from datetime import date
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.urls import reverse


class Group(models.Model):
    CYCLE_CHOICES = [
        ('monthly', 'Monthly'),
        ('quarterly', 'Quarterly'),
        ('annual', 'Annual'),
        ('one_time', 'One-time'),
    ]

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='dues_groups')
    name = models.CharField(max_length=160)
    description = models.TextField(blank=True, help_text='What is this group for? e.g. Homeowners association, youth ministry, badminton club')
    currency = models.CharField(max_length=8, default='PHP', help_text='Currency code or symbol shown next to amounts, e.g. PHP, USD, ₱')
    dues_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'), help_text='Regular dues each member pays per period')
    cycle = models.CharField(max_length=12, choices=CYCLE_CHOICES, default='monthly')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name', 'id']

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('group_detail', kwargs={'pk': self.pk})


class Member(models.Model):
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='members')
    name = models.CharField(max_length=160)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=60, blank=True)
    joined_on = models.DateField(null=True, blank=True, default=date.today)
    is_active = models.BooleanField(default=True, help_text='Uncheck when a member leaves or becomes inactive. Their payment history is kept.')
    notes = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-is_active', 'name', 'id']

    def __str__(self):
        return self.name


class DuesPayment(models.Model):
    METHOD_CHOICES = [
        ('cash', 'Cash'),
        ('gcash', 'GCash / e-wallet'),
        ('bank', 'Bank transfer'),
        ('check', 'Check'),
        ('other', 'Other'),
    ]

    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name='payments')
    period = models.CharField(max_length=40, help_text='Which dues period this payment covers, e.g. "December 2026"')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    paid_on = models.DateField(default=date.today)
    method = models.CharField(max_length=12, choices=METHOD_CHOICES, default='cash')
    reference = models.CharField(max_length=120, blank=True, help_text='GCash / bank reference no., check no. or receipt no.')
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    notes = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-paid_on', '-id']

    def __str__(self):
        return f'{self.member.name} - {self.period} - {self.amount}'

    @property
    def receipt_no(self):
        return f'DD-{self.pk:05d}' if self.pk else 'DD-DRAFT'


class Meeting(models.Model):
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='meetings')
    title = models.CharField(max_length=160)
    date = models.DateField(default=date.today)
    notes = models.TextField(blank=True, help_text='Agenda, location, minutes...')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', '-id']

    def __str__(self):
        return f'{self.title} ({self.date:%b %d, %Y})'


class Attendance(models.Model):
    STATUS_CHOICES = [
        ('present', 'Present'),
        ('absent', 'Absent'),
        ('excused', 'Excused'),
    ]

    meeting = models.ForeignKey(Meeting, on_delete=models.CASCADE, related_name='attendances')
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name='attendances')
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='present')
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('meeting', 'member')
        ordering = ['member__name']

    def __str__(self):
        return f'{self.meeting.title}: {self.member.name} - {self.get_status_display()}'

    @property
    def badge_class(self):
        return {'present': 'badge-green', 'absent': 'badge-red', 'excused': 'badge-amber'}[self.status]
