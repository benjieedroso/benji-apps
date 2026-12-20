from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class LandingPageTests(TestCase):
    def test_anonymous_home_shows_landing_page(self):
        resp = self.client.get(reverse('home'))
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, 'landing.html')
        self.assertContains(resp, 'Never lose a receipt or miss a warranty again.')
        self.assertContains(resp, 'Create free account')
        self.assertContains(resp, 'id="pricing"')

    def test_landing_links_to_the_other_apps(self):
        resp = self.client.get(reverse('home'))
        for name in ('OncoSync', 'RentProof', 'CareCircle', 'DuesDesk'):
            self.assertContains(resp, name)
        self.assertNotContains(resp, 'Open WarrantyVault')

    def test_signed_in_home_shows_dashboard_not_landing(self):
        user = get_user_model().objects.create_user('ana', 'ana@example.com', 'Str0ng-pass-2026')
        self.client.force_login(user)
        resp = self.client.get(reverse('home'))
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, 'vault/dashboard.html')
        self.assertNotContains(resp, 'How it works')
