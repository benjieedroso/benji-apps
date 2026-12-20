from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Sum
from django.urls import reverse


class Lease(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='leases')
    label = models.CharField(max_length=120, help_text='A short name, e.g. "Studio near university"')
    address = models.TextField(blank=True)
    landlord_name = models.CharField(max_length=160, blank=True)
    landlord_contact = models.CharField(max_length=200, blank=True, help_text='Phone, email or Messenger')
    monthly_rent = models.DecimalField(max_digits=10, decimal_places=2)
    deposit_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    move_in_date = models.DateField()
    move_out_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True, help_text='Lease terms, notice period, pet rules, etc.')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-move_in_date', '-id']

    def __str__(self):
        return self.label

    def get_absolute_url(self):
        return reverse('lease_detail', kwargs={'pk': self.pk})

    @property
    def is_active(self):
        return self.move_out_date is None

    @property
    def paid_total(self):
        return sum((p.amount for p in self.payments.all()), Decimal('0.00'))

    @property
    def payment_count(self):
        return len(self.payments.all())

    @property
    def open_issue_count(self):
        return sum(1 for issue in self.issues.all() if issue.status != 'resolved')


class Payment(models.Model):
    METHOD_CHOICES = [
        ('cash', 'Cash'),
        ('bank', 'Bank transfer'),
        ('gcash', 'GCash / e-wallet'),
        ('card', 'Card'),
        ('check', 'Check'),
        ('other', 'Other'),
    ]

    lease = models.ForeignKey(Lease, on_delete=models.CASCADE, related_name='payments')
    period = models.CharField(max_length=40, help_text='Which month or billing period this payment covers')
    due_date = models.DateField(null=True, blank=True)
    paid_on = models.DateField()
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    method = models.CharField(max_length=20, choices=METHOD_CHOICES, default='cash')
    reference = models.CharField(max_length=120, blank=True, help_text='GCash / bank reference no., check no. or OR no.')
    notes = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['paid_on', 'id']

    def __str__(self):
        return f'{self.period} - {self.amount}'

    @property
    def receipt_no(self):
        return f'RP-{self.lease_id:04d}-{self.pk:05d}' if self.pk else 'RP-DRAFT'


class Evidence(models.Model):
    KIND_CHOICES = [
        ('move_in', 'Move-in condition'),
        ('move_out', 'Move-out condition'),
        ('repair', 'Repair / defect'),
        ('receipt', 'Receipt / proof'),
        ('message', 'Chat / message'),
        ('other', 'Other'),
    ]

    lease = models.ForeignKey(Lease, on_delete=models.CASCADE, related_name='evidence')
    kind = models.CharField(max_length=20, choices=KIND_CHOICES, default='other')
    title = models.CharField(max_length=160)
    taken_on = models.DateField()
    notes = models.TextField(blank=True)
    photo = models.ImageField(upload_to='evidence/%Y/%m/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-taken_on', '-id']
        verbose_name_plural = 'evidence'

    def __str__(self):
        return self.title


class Issue(models.Model):
    STATUS_CHOICES = [
        ('open', 'Open'),
        ('waiting', 'Waiting on landlord'),
        ('resolved', 'Resolved'),
    ]

    lease = models.ForeignKey(Lease, on_delete=models.CASCADE, related_name='issues')
    title = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    reported_on = models.DateField()
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default='open')
    resolved_on = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-reported_on', '-id']

    def __str__(self):
        return self.title

    @property
    def badge_class(self):
        return {'open': 'badge-red', 'waiting': 'badge-amber', 'resolved': 'badge-green'}[self.status]

    @property
    def next_status(self):
        return {'open': 'waiting', 'waiting': 'resolved', 'resolved': 'open'}[self.status]

    @property
    def action_label(self):
        return {
            'open': 'Mark waiting on landlord',
            'waiting': 'Mark resolved',
            'resolved': 'Reopen',
        }[self.status]
