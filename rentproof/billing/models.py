from django.conf import settings
from django.db import models


class BillingProfile(models.Model):
    PLAN_FREE = 'free'
    PLAN_PRO = 'pro'
    PLAN_CHOICES = [
        (PLAN_FREE, 'Free'),
        (PLAN_PRO, 'Pro'),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='billing',
    )
    plan = models.CharField(max_length=10, choices=PLAN_CHOICES, default=PLAN_FREE)
    # none | demo | active | past_due | canceled | revoked | paused | refunded
    status = models.CharField(max_length=20, default='none')
    polar_customer_id = models.CharField(max_length=64, blank=True)
    polar_subscription_id = models.CharField(max_length=64, blank=True)
    current_period_end = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']

    def __str__(self):
        return f'{self.user} - {self.plan} ({self.status})'

    @property
    def is_pro(self):
        return self.plan == self.PLAN_PRO

    @property
    def is_demo(self):
        return self.status == 'demo'


class WebhookEvent(models.Model):
    """Idempotency ledger for webhook deliveries (Polar reuses webhook-id on retries)."""

    event_id = models.CharField(max_length=128, unique=True)
    event_type = models.CharField(max_length=64, blank=True)
    received_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.event_type} [{self.event_id}]'
