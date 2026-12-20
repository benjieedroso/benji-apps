from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from billing.services import activate_demo
from care.models import Recipient


def fake_stream(*args, **kwargs):
    yield '- Take the morning medication.\n- Cardiology visit on Friday.'


@override_settings(AI_ENABLED=True, AI_BASE_URL='http://127.0.0.1:8080')
class CareCircleAITests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('ana', 'ana@example.com', 'Str0ng-pass-2026')
        self.client.force_login(self.user)
        self.recipient = Recipient.objects.create(owner=self.user, name='Lola Maria')

    def brief(self, **payload):
        data = {'object_id': self.recipient.pk}
        data.update(payload)
        return self.client.post(reverse('ai_brief'), data=data, content_type='application/json')

    def test_free_user_is_blocked(self):
        resp = self.brief()
        self.assertEqual(resp.status_code, 403)
        self.assertIn('Family Pro', resp.json()['error'])

    def test_pro_user_gets_streamed_briefing(self):
        activate_demo(self.user)
        with patch('localai.client.stream_chat', side_effect=fake_stream):
            resp = self.brief()
            body = b''.join(resp.streaming_content).decode()
        self.assertEqual(resp.status_code, 200)
        self.assertIn('medication', body.lower())

    def test_non_member_cannot_generate_briefing(self):
        other = get_user_model().objects.create_user('ben', 'ben@example.com', 'Str0ng-pass-2026')
        activate_demo(other)
        self.client.force_login(other)
        self.assertEqual(self.brief().status_code, 404)

    def test_bad_object_id_is_rejected(self):
        activate_demo(self.user)
        self.assertEqual(self.brief(object_id='').status_code, 400)

    def test_panel_is_rendered_on_recipient_page(self):
        resp = self.client.get(reverse('recipient_detail', kwargs={'pk': self.recipient.pk}))
        self.assertContains(resp, 'care briefing')
        self.assertContains(resp, 'Unlock with Pro')
