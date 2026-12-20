import calendar
from datetime import date, timedelta

from django.conf import settings
from django.db import models
from django.urls import reverse


def add_months(start, months):
    """Add calendar months to a date, clamping the day to the month's length."""
    if not months:
        return start
    total = start.month - 1 + int(months)
    year = start.year + total // 12
    month = total % 12 + 1
    day = min(start.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


class Item(models.Model):
    CATEGORY_CHOICES = [
        ('appliance', 'Appliance'),
        ('electronics', 'Electronics'),
        ('phone', 'Phone / Tablet'),
        ('computer', 'Computer'),
        ('furniture', 'Furniture'),
        ('vehicle', 'Vehicle / Parts'),
        ('tool', 'Tool / Equipment'),
        ('other', 'Other'),
    ]

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='items')
    name = models.CharField(max_length=200)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='other')
    brand = models.CharField(max_length=120, blank=True)
    model_number = models.CharField('model / SKU', max_length=120, blank=True)
    serial_number = models.CharField('serial number', max_length=120, blank=True)
    store = models.CharField(max_length=160, blank=True, help_text='Where you bought it')
    price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    purchase_date = models.DateField(default=date.today)
    warranty_months = models.PositiveIntegerField(
        default=12, help_text='Length of the warranty in months. Use 0 if there is none.',
    )
    return_window_days = models.PositiveIntegerField(
        default=0, help_text='Days you can return it. Use 0 if there is no return window.',
    )
    receipt = models.ImageField(upload_to='receipts/%Y/%m/', blank=True, null=True)
    receipt_note = models.CharField(
        'receipt reference', max_length=255, blank=True,
        help_text='Where the receipt lives: email subject, drawer, link, etc.',
    )
    claim_contact = models.CharField(
        'claim contact', max_length=200, blank=True,
        help_text='Store hotline, service center email, or warranty website.',
    )
    notes = models.TextField(blank=True, help_text='Terms, coverage details, exclusions...')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-purchase_date', '-id']

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('item_detail', kwargs={'pk': self.pk})

    @property
    def warranty_end(self):
        return add_months(self.purchase_date, self.warranty_months) if self.warranty_months else None

    @property
    def return_by(self):
        if not self.return_window_days:
            return None
        return self.purchase_date + timedelta(days=self.return_window_days)

    @property
    def days_left(self):
        return (self.warranty_end - date.today()).days if self.warranty_end else None

    @property
    def return_days_left(self):
        return (self.return_by - date.today()).days if self.return_by else None

    @property
    def warranty_status(self):
        if not self.warranty_end:
            return 'none'
        days = self.days_left
        if days < 0:
            return 'expired'
        if days <= 60:
            return 'expiring'
        return 'active'

    @property
    def warranty_status_label(self):
        return {
            'none': 'No warranty tracked',
            'expired': 'Warranty expired',
            'expiring': 'Expiring soon',
            'active': 'Under warranty',
        }[self.warranty_status]

    @property
    def warranty_badge_class(self):
        return {
            'none': 'badge-slate',
            'expired': 'badge-red',
            'expiring': 'badge-amber',
            'active': 'badge-green',
        }[self.warranty_status]

    @property
    def return_status(self):
        if not self.return_by:
            return 'none'
        days = self.return_days_left
        if days < 0:
            return 'closed'
        if days <= 14:
            return 'closing'
        return 'open'

    @property
    def has_receipt_file(self):
        return bool(self.receipt)
