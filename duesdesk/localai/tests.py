from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from billing.services import activate_demo
from dues.models import Group, Member


def fake_stream(*args, **kwargs):
    yield 'Hi Ana, friendly reminder that your December dues are still open.'


@override_settings(AI_ENABLED=True, AI_BASE_URL='http://127.0.0.1:8080')
class DuesDeskAITests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('ana', 'ana@example.com', 'Str0ng-pass-2026')
        self.client.force_login(self.user)
        self.group = Group.objects.create(owner=self.user, name='Badminton Club', dues_amount=Decimal('200.00'))
        self.member = Member.objects.create(group=self.group, name='Ana Cruz')

    def post(self, name, **payload):
        return self.client.post(reverse(name), data=payload, content_type='application/json')

    def test_free_user_is_blocked_from_reminder(self):
        resp = self.post('ai_reminder', object_id=self.member.pk)
        self.assertEqual(resp.status_code, 403)

    def test_free_user_is_blocked_from_summary(self):
        resp = self.post('ai_summary', object_id=self.group.pk)
        self.assertEqual(resp.status_code, 403)

    def test_pro_user_gets_streamed_reminder(self):
        activate_demo(self.user)
        with patch('localai.client.stream_chat', side_effect=fake_stream):
            resp = self.post('ai_reminder', object_id=self.member.pk, period='December 2026')
            body = b''.join(resp.streaming_content).decode()
        self.assertEqual(resp.status_code, 200)
        self.assertIn('reminder', body.lower())

    def test_pro_user_gets_streamed_summary(self):
        activate_demo(self.user)
        with patch('localai.client.stream_chat', side_effect=fake_stream):
            resp = self.post('ai_summary', object_id=self.group.pk, period='December 2026')
            body = b''.join(resp.streaming_content).decode()
        self.assertEqual(resp.status_code, 200)
        self.assertIn('dues', body.lower())

    def test_other_users_group_is_not_found(self):
        other = get_user_model().objects.create_user('ben', 'ben@example.com', 'Str0ng-pass-2026')
        activate_demo(other)
        self.client.force_login(other)
        self.assertEqual(self.post('ai_summary', object_id=self.group.pk).status_code, 404)

    def test_panels_are_rendered(self):
        resp = self.client.get(reverse('group_detail', kwargs={'pk': self.group.pk}))
        self.assertContains(resp, 'AI treasurer update')
        activate_demo(self.user)
        statement = self.client.get(reverse('member_statement', kwargs={'pk': self.member.pk}))
        self.assertContains(statement, 'Draft a payment reminder')
