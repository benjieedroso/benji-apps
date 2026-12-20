from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from billing.services import activate_demo
from ledger.models import Lease


def fake_stream(*args, **kwargs):
    yield 'Dear landlord, please fix the aircon.'


@override_settings(AI_ENABLED=True, AI_BASE_URL='http://127.0.0.1:8080')
class RentProofAITests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('ana', 'ana@example.com', 'Str0ng-pass-2026')
        self.client.force_login(self.user)
        self.lease = Lease.objects.create(
            owner=self.user, label='Studio near university', monthly_rent=Decimal('15000.00'),
            move_in_date=date.today(),
        )

    def draft(self, **payload):
        data = {'object_id': self.lease.pk}
        data.update(payload)
        return self.client.post(reverse('ai_draft'), data=data, content_type='application/json')

    def test_free_user_is_blocked(self):
        resp = self.draft()
        self.assertEqual(resp.status_code, 403)
        self.assertIn('Pro', resp.json()['error'])

    def test_pro_user_gets_streamed_message(self):
        activate_demo(self.user)
        with patch('localai.client.stream_chat', side_effect=fake_stream):
            resp = self.draft(input='Ask about the broken aircon')
            body = b''.join(resp.streaming_content).decode()
        self.assertEqual(resp.status_code, 200)
        self.assertIn('aircon', body.lower())

    def test_other_users_lease_is_not_found(self):
        other = get_user_model().objects.create_user('ben', 'ben@example.com', 'Str0ng-pass-2026')
        activate_demo(other)
        self.client.force_login(other)
        self.assertEqual(self.draft().status_code, 404)

    def test_bad_object_id_is_rejected(self):
        activate_demo(self.user)
        self.assertEqual(self.draft(object_id='abc').status_code, 400)

    def test_panel_is_rendered_on_lease_page(self):
        resp = self.client.get(self.lease.get_absolute_url())
        self.assertContains(resp, 'Draft a message to your landlord')
        self.assertContains(resp, 'Unlock with Pro')
