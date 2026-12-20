from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class AccountsFlowTests(TestCase):
    def test_signup_creates_user_and_logs_in(self):
        r = self.client.post(reverse('signup'), {
            'username': 'newuser', 'email': 'new@example.com',
            'password1': 'Str0ng-pass-2026', 'password2': 'Str0ng-pass-2026',
        })
        self.assertEqual(r.status_code, 302)
        user = get_user_model().objects.get(username='newuser')
        self.assertEqual(user.email, 'new@example.com')
        self.assertEqual(self.client.session.get('_auth_user_id'), str(user.pk))

    def test_signup_rejects_duplicate_email(self):
        get_user_model().objects.create_user('first', 'dup@example.com', 'Str0ng-pass-2026')
        r = self.client.post(reverse('signup'), {
            'username': 'second', 'email': 'dup@example.com',
            'password1': 'Str0ng-pass-2026', 'password2': 'Str0ng-pass-2026',
        })
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'already exists')

    def test_login_and_logout(self):
        get_user_model().objects.create_user('carl', 'carl@example.com', 'Str0ng-pass-2026')
        r = self.client.post(reverse('login'), {'username': 'carl', 'password': 'Str0ng-pass-2026'})
        self.assertEqual(r.status_code, 302)
        r = self.client.post(reverse('logout'))
        self.assertEqual(r.status_code, 302)
        self.assertNotIn('_auth_user_id', self.client.session)
