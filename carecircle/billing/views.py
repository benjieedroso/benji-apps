import json
import logging

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .models import BillingProfile, WebhookEvent
from .polar import (
    PolarError,
    create_checkout,
    create_customer_session,
    verify_webhook,
)
from .services import (
    activate_demo,
    apply_polar_event,
    demo_mode,
    get_profile,
    plan_config,
    polar_configured,
)

logger = logging.getLogger(__name__)


def _base_url(request):
    configured = getattr(settings, 'APP_BASE_URL', '').rstrip('/')
    if configured:
        return configured
    return request.build_absolute_uri('/').rstrip('/')


@login_required
def upgrade(request):
    profile = get_profile(request.user)
    return render(request, 'billing/upgrade.html', {
        'profile': profile,
        'plan': plan_config(),
    })


@login_required
@require_POST
def checkout(request):
    profile = get_profile(request.user)
    if demo_mode():
        activate_demo(request.user)
        messages.success(request, 'Demo upgrade complete - Pro features are unlocked on this account.')
        return redirect(reverse('billing:success') + '?demo=1')

    if profile.is_pro and profile.status == 'active':
        messages.info(request, 'You are already on the Pro plan.')
        return redirect('billing:upgrade')

    base = _base_url(request)
    try:
        data = create_checkout(
            product_id=settings.POLAR_PRODUCT_ID,
            customer_email=request.user.email or '',
            success_url=f'{base}{reverse("billing:success")}?checkout_id={{CHECKOUT_ID}}',
            return_url=f'{base}{reverse("billing:upgrade")}',
            metadata={'user_id': str(request.user.pk)},
            external_customer_id=f'user_{request.user.pk}',
        )
    except PolarError as exc:
        logger.warning('Polar checkout failed for user %s: %s', request.user.pk, exc)
        messages.error(request, f'We could not start checkout right now. Please try again. ({exc})')
        return redirect('billing:upgrade')
    return redirect(data['url'])


@login_required
def success(request):
    profile = get_profile(request.user)
    return render(request, 'billing/success.html', {'profile': profile})


@login_required
@require_POST
def portal(request):
    profile = get_profile(request.user)
    if not profile.polar_customer_id:
        messages.info(request, 'No billing record exists yet. Choose a plan first.')
        return redirect('billing:upgrade')
    try:
        url = create_customer_session(
            customer_id=profile.polar_customer_id,
            return_url=f'{_base_url(request)}{reverse("billing:upgrade")}',
        )
    except PolarError as exc:
        logger.warning('Polar portal failed for user %s: %s', request.user.pk, exc)
        messages.error(request, 'We could not open the billing portal. Please try again.')
        return redirect('billing:upgrade')
    return redirect(url)


@login_required
@require_POST
def demo_reset(request):
    """Demo mode only: let a tester drop back to the Free plan."""
    if not demo_mode():
        return redirect('billing:upgrade')
    profile = get_profile(request.user)
    if profile.is_demo:
        profile.plan = BillingProfile.PLAN_FREE
        profile.status = 'none'
        profile.save()
        messages.info(request, 'You are back on the Free plan (demo).')
    return redirect('billing:upgrade')


@csrf_exempt
@require_POST
def webhook(request):
    """Polar webhook endpoint. Configure as https://<app>/billing/webhook/."""
    secret = getattr(settings, 'POLAR_WEBHOOK_SECRET', '')
    body = request.body
    if not verify_webhook(secret, request.headers, body):
        return HttpResponse(status=403)
    try:
        event = json.loads(body.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        return HttpResponse(status=400)

    event_id = request.headers.get('webhook-id', '')[:128]
    event_type = str(event.get('type', ''))[:64]
    try:
        _, created = WebhookEvent.objects.get_or_create(
            event_id=event_id, defaults={'event_type': event_type},
        )
    except IntegrityError:
        created = False
    if created:
        try:
            apply_polar_event(event_type, event.get('data') or {})
        except Exception:  # noqa: BLE001 - let Polar retry
            WebhookEvent.objects.filter(event_id=event_id).delete()
            logger.exception('Failed to process Polar webhook %s', event_type)
            return HttpResponse(status=500)
    return HttpResponse(status=200)
