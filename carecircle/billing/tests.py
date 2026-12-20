import base64
import hashlib
import hmac
import json
import time

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import BillingProfile, WebhookEvent

SECRET = 'whsec_' + base64.b64encode(b'super-secret-webhook-key-000001').decode()


def sign(secret, msg_id, body, ts=None, legacy=False):
    ts = str(int(ts if ts is not None else time.time()))
    signed = f'{msg_id}.{ts}.{body}'.encode('utf-8')
    if legacy:
        key = secret.encode('utf-8')
    else:
        raw = secret.split('_', 1)[1]
        key = base64.b64decode(raw + '=' * (-len(raw) % 4))
    sig = base64.b64encode(hmac.new(key, signed, hashlib.sha256).digest()).decode('ascii')
    return {
        'HTTP_WEBHOOK_ID': msg_id,
        'HTTP_WEBHOOK_TIMESTAMP': ts,
        'HTTP_WEBHOOK_SIGNATURE': 'v1,' + sig,
    }


@override_settings(
    POLAR_ACCESS_TOKEN='polar_oat_test',
    POLAR_PRODUCT_ID='prod-123',
    POLAR_WEBHOOK_SECRET=SECRET,
    POLAR_SERVER='sandbox',
)
class WebhookTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('ana', 'ana@example.com', 'pw-for-tests-123')
        self.profile = BillingProfile.objects.create(user=self.user)

    def post_event(self, event_type, data, event_id='msg_1', secret=SECRET, legacy=False, ts=None):
        body = json.dumps({'type': event_type, 'data': data})
        headers = sign(secret, event_id, body, ts=ts, legacy=legacy)
        return self.client.post(
            reverse('billing:webhook'), data=body, content_type='application/json', **headers,
        )

    def test_subscription_lifecycle(self):
        sub = {
            'id': 'sub_1', 'status': 'active', 'customer_id': 'cus_1',
            'product_id': 'prod-123', 'current_period_end': '2027-01-20T00:00:00Z',
            'metadata': {'user_id': str(self.user.pk)},
        }
        r = self.post_event('subscription.active', sub, event_id='msg_a')
        self.assertEqual(r.status_code, 200)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.plan, 'pro')
        self.assertEqual(self.profile.status, 'active')
        self.assertEqual(self.profile.polar_customer_id, 'cus_1')
        self.assertEqual(self.profile.polar_subscription_id, 'sub_1')

        # Cancelled at period end: access is kept until revoked.
        r = self.post_event('subscription.canceled', sub, event_id='msg_b')
        self.assertEqual(r.status_code, 200)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.plan, 'pro')
        self.assertEqual(self.profile.status, 'canceled')

        r = self.post_event('subscription.revoked', {**sub, 'status': 'canceled'}, event_id='msg_c')
        self.assertEqual(r.status_code, 200)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.plan, 'free')
        self.assertEqual(self.profile.status, 'revoked')

    def test_duplicate_delivery_is_idempotent(self):
        sub = {'id': 'sub_1', 'status': 'active', 'customer_id': 'cus_1',
               'metadata': {'user_id': str(self.user.pk)}}
        r1 = self.post_event('subscription.active', sub, event_id='msg_dup')
        self.profile.refresh_from_db()
        self.profile.plan = 'free'
        self.profile.save()
        r2 = self.post_event('subscription.active', sub, event_id='msg_dup')
        self.assertEqual((r1.status_code, r2.status_code), (200, 200))
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.plan, 'free')  # duplicate was ignored
        self.assertEqual(WebhookEvent.objects.filter(event_id='msg_dup').count(), 1)

    def test_order_paid_unlocks_and_ignores_other_products(self):
        r = self.post_event('order.paid', {'id': 'ord_1', 'customer_id': 'cus_9', 'product_id': 'prod-other',
                                           'metadata': {'user_id': str(self.user.pk)}}, event_id='msg_x')
        self.assertEqual(r.status_code, 200)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.plan, 'free')
        self.post_event('order.paid', {'id': 'ord_2', 'customer_id': 'cus_9', 'product_id': 'prod-123',
                                       'metadata': {'user_id': str(self.user.pk)}}, event_id='msg_y')
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.plan, 'pro')
        self.assertEqual(self.profile.polar_customer_id, 'cus_9')

    def test_bad_signature_rejected(self):
        r = self.post_event('subscription.active', {'metadata': {'user_id': str(self.user.pk)}},
                            event_id='msg_bad', secret='whsec_' + base64.b64encode(b'wrong-key-00000000000000000000000').decode())
        self.assertEqual(r.status_code, 403)

    def test_stale_timestamp_rejected(self):
        r = self.post_event('subscription.active', {'metadata': {'user_id': str(self.user.pk)}},
                            event_id='msg_old', ts=time.time() - 3600)
        self.assertEqual(r.status_code, 403)

    def test_legacy_secret_scheme_accepted(self):
        r = self.post_event('subscription.active', {'id': 'sub_l', 'customer_id': 'cus_l',
                                                    'metadata': {'user_id': str(self.user.pk)}},
                            event_id='msg_legacy', legacy=True)
        self.assertEqual(r.status_code, 200)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.plan, 'pro')

    def test_customer_lookup_without_metadata(self):
        self.profile.polar_customer_id = 'cus_known'
        self.profile.save()
        self.post_event('subscription.revoked', {'id': 'sub_k', 'customer_id': 'cus_known', 'status': 'canceled'},
                        event_id='msg_cust')
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.plan, 'free')


@override_settings(POLAR_ACCESS_TOKEN='', POLAR_PRODUCT_ID='', POLAR_WEBHOOK_SECRET='')
class DemoCheckoutTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('ben', 'ben@example.com', 'pw-for-tests-123')
        self.client.force_login(self.user)

    def test_upgrade_page_renders(self):
        r = self.client.get(reverse('billing:upgrade'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'demo mode')

    def test_demo_upgrade_activates_pro_and_can_reset(self):
        r = self.client.post(reverse('billing:checkout'))
        self.assertEqual(r.status_code, 302)
        profile = BillingProfile.objects.get(user=self.user)
        self.assertEqual((profile.plan, profile.status), ('pro', 'demo'))
        r = self.client.post(reverse('billing:demo_reset'))
        self.assertEqual(r.status_code, 302)
        profile.refresh_from_db()
        self.assertEqual(profile.plan, 'free')

    def test_portal_without_customer_redirects(self):
        r = self.client.post(reverse('billing:portal'))
        self.assertEqual(r.status_code, 302)
