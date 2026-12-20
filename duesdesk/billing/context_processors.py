from .models import BillingProfile
from .services import demo_mode, plan_config, polar_configured


def billing(request):
    user = getattr(request, 'user', None)
    is_pro = False
    status = ''
    if user is not None and user.is_authenticated:
        profile = BillingProfile.objects.filter(user=user).only('plan', 'status').first()
        if profile is not None:
            is_pro = profile.plan == BillingProfile.PLAN_PRO
            status = profile.status
    plan = plan_config()
    return {
        'billing': {
            'is_pro': is_pro,
            'status': status,
            'demo_mode': demo_mode(),
            'configured': polar_configured(),
            'price_label': plan['price'],
            'plan_name': plan['name'],
        }
    }
