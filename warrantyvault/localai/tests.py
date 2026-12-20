from datetime import date
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from billing.services import activate_demo
from vault.models import Item


def fake_stream(*args, **kwargs):
    yield 'The washing machine warranty ends first.'


@override_settings(AI_ENABLED=True, AI_BASE_URL='http://127.0.0.1:8080')
class VaultAITests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('ana', 'ana@example.com', 'Str0ng-pass-2026')
        self.client.force_login(self.user)
        Item.objects.create(owner=self.user, name='Washing Machine', purchase_date=date.today())

    def ask(self, text='Which warranty ends first?'):
        return self.client.post(reverse('ai_ask'), data={'input': text}, content_type='application/json')

    def test_free_user_is_blocked(self):
        resp = self.ask()
        self.assertEqual(resp.status_code, 403)
        self.assertIn('Pro', resp.json()['error'])

    def test_pro_user_gets_streamed_answer(self):
        activate_demo(self.user)
        with patch('localai.client.stream_chat', side_effect=fake_stream):
            resp = self.ask()
            body = b''.join(resp.streaming_content).decode()
        self.assertEqual(resp.status_code, 200)
        self.assertIn('washing machine', body.lower())

    def test_empty_question_is_rejected(self):
        activate_demo(self.user)
        resp = self.client.post(reverse('ai_ask'), data={}, content_type='application/json')
        self.assertEqual(resp.status_code, 400)

    def test_ai_disabled_returns_friendly_message(self):
        activate_demo(self.user)
        with override_settings(AI_ENABLED=False):
            resp = self.ask()
            body = b''.join(resp.streaming_content).decode()
        self.assertEqual(resp.status_code, 200)
        self.assertIn('not running', body.lower())

    def test_panel_is_rendered_on_dashboard(self):
        resp = self.client.get(reverse('home'))
        self.assertContains(resp, 'Ask your vault')
        self.assertContains(resp, 'Unlock with Pro')
