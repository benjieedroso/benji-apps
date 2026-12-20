from django.conf import settings
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from .models import BillingProfile


def plan_config():
    plan = dict(getattr(settings, 'BILLING_PLAN', {}) or {})
    plan.setdefault('name', 'Pro')
    plan.setdefault('price', '$9/mo')
    plan.setdefault('tagline', '')
    plan.setdefault('free_name', 'Free')
    plan.setdefault('free_features', [])
    plan.setdefault('pro_features', [])
    return plan


def polar_configured():
    return bool(
        getattr(settings, 'POLAR_ACCESS_TOKEN', '')
        and getattr(settings, 'POLAR_PRODUCT_ID', '')
    )


def demo_mode():
    """No Polar credentials on this deployment -> simulated upgrades, no real charges."""
    return not polar_configured()


def get_profile(user):
    profile, _ = BillingProfile.objects.get_or_create(user=user)
    return profile


def is_pro_user(user):
    if not getattr(user, 'is_authenticated', False):
        return False
    return BillingProfile.objects.filter(user=user, plan=BillingProfile.PLAN_PRO).exists()


def activate_demo(user):
    profile = get_profile(user)
    profile.plan = BillingProfile.PLAN_PRO
    profile.status = 'demo'
    profile.current_period_end = None
    profile.save()
    return profile


def _parse_dt(value):
    if not value:
        return None
    dt = parse_datetime(str(value))
    if dt is not None and timezone.is_naive(dt):
        dt = timezone.make_aware(dt, timezone.utc)
    return dt


def _profile_for(data, user_id, customer_id, sub_id):
    profile = None
    if user_id:
        profile = BillingProfile.objects.filter(user_id=user_id).first()
        if profile is None:
            user = get_user_model().objects.filter(pk=user_id).first()
            if user is not None:
                profile, _ = BillingProfile.objects.get_or_create(user=user)
    if profile is None and sub_id:
        profile = BillingProfile.objects.filter(polar_subscription_id=sub_id).first()
    if profile is None and customer_id:
        profile = BillingProfile.objects.filter(polar_customer_id=customer_id).first()
    return profile


def apply_polar_event(event_type, data):
    """Apply a verified Polar webhook event to the local billing profile.

    Access is granted on subscription.active / order.paid and revoked on
    subscription.revoked (cancelled subscriptions keep access until revoked).
    Returns the updated profile, or None when the event is not relevant.
    """
    data = data or {}
    metadata = data.get('metadata') or {}
    user_id = metadata.get('user_id')
    customer_id = data.get('customer_id') or ''
    sub_id = data.get('id') if str(event_type).startswith('subscription.') else ''

    profile = _profile_for(data, user_id, customer_id, sub_id)
    if profile is None:
        return None
    if customer_id:
        profile.polar_customer_id = customer_id
    period_end = _parse_dt(data.get('current_period_end'))
    now = timezone.now()

    if event_type in ('subscription.active', 'subscription.uncanceled', 'subscription.cycled'):
        profile.plan = BillingProfile.PLAN_PRO
        profile.status = 'active'
        if sub_id:
            profile.polar_subscription_id = sub_id
        if period_end:
            profile.current_period_end = period_end
    elif event_type == 'subscription.updated':
        status = data.get('status') or 'active'
        if sub_id:
            profile.polar_subscription_id = sub_id
        if period_end:
            profile.current_period_end = period_end
        if status in ('active', 'trialing'):
            profile.plan = BillingProfile.PLAN_PRO
            profile.status = 'active'
        elif status == 'past_due':
            # Grace period while Polar retries the payment.
            profile.plan = BillingProfile.PLAN_PRO
            profile.status = 'past_due'
        elif status == 'canceled':
            profile.status = 'canceled'
            if profile.current_period_end and profile.current_period_end <= now:
                profile.plan = BillingProfile.PLAN_FREE
        elif status in ('revoked', 'unpaid', 'paused', 'incomplete', 'incomplete_expired'):
            profile.plan = BillingProfile.PLAN_FREE
            profile.status = status
    elif event_type == 'subscription.canceled':
        # Cancelled at period end: keep Pro access until Polar sends subscription.revoked.
        profile.status = 'canceled'
        if period_end:
            profile.current_period_end = period_end
        if profile.current_period_end and profile.current_period_end <= now:
            profile.plan = BillingProfile.PLAN_FREE
    elif event_type in ('subscription.revoked', 'subscription.paused'):
        profile.plan = BillingProfile.PLAN_FREE
        profile.status = event_type.split('.', 1)[1]
    elif event_type == 'order.paid':
        expected = getattr(settings, 'POLAR_PRODUCT_ID', '')
        product_id = data.get('product_id') or ''
        if expected and product_id and product_id != expected:
            return profile
        profile.plan = BillingProfile.PLAN_PRO
        if not profile.status or profile.status in ('none', 'revoked', 'refunded'):
            profile.status = 'active'
    else:
        return profile

    profile.save()
    return profile
