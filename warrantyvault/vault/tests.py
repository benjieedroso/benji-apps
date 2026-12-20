from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from billing.models import BillingProfile

from .models import Item, add_months


def make_image(name='receipt.png'):
    buf = BytesIO()
    Image.new('RGB', (20, 20), 'white').save(buf, format='PNG')
    return SimpleUploadedFile(name, buf.getvalue(), content_type='image/png')


class WarrantyVaultTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('rhea', 'rhea@example.com', 'Str0ng-pass-2026')
        self.client.force_login(self.user)

    def payload(self, **overrides):
        data = {
            'name': 'Washing Machine', 'category': 'appliance', 'brand': 'LG',
            'model_number': 'FHM1207', 'serial_number': 'SN-001', 'store': 'SM Appliance',
            'price': '24999.00', 'purchase_date': date.today().isoformat(),
            'warranty_months': '24', 'return_window_days': '7',
            'receipt_note': 'Email receipt', 'claim_contact': 'LG hotline', 'notes': 'Motor covered',
        }
        data.update(overrides)
        return data

    def make_item(self, name='TV', **overrides):
        data = {
            'owner': self.user, 'name': name, 'category': 'electronics',
            'purchase_date': date.today(), 'warranty_months': 12, 'return_window_days': 0,
        }
        data.update(overrides)
        return Item.objects.create(**data)

    def test_anonymous_home_shows_landing_and_private_pages_require_login(self):
        self.client.logout()
        r = self.client.get(reverse('home'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Create free account')
        private = self.client.get(reverse('billing:upgrade'))
        self.assertEqual(private.status_code, 302)
        self.assertIn('/accounts/login/', private['Location'])

    def test_dashboard_and_create_item(self):
        r = self.client.get(reverse('home'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Your vault is empty')

        r = self.client.post(reverse('item_create'), self.payload())
        self.assertEqual(r.status_code, 302)
        item = Item.objects.get(owner=self.user)
        self.assertEqual(item.name, 'Washing Machine')
        self.assertEqual(item.warranty_end, add_months(date.today(), 24))
        self.assertEqual(item.return_by, date.today() + timedelta(days=7))

        r = self.client.get(reverse('item_detail', args=[item.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Claim sheet')
        self.assertContains(r, 'LG hotline')
        # another user cannot see it
        other = get_user_model().objects.create_user('other', 'o@example.com', 'Str0ng-pass-2026')
        self.client.force_login(other)
        self.assertEqual(self.client.get(reverse('item_detail', args=[item.pk])).status_code, 404)

    def test_status_helpers_and_month_clamping(self):
        self.assertEqual(add_months(date(2025, 1, 31), 1), date(2025, 2, 28))
        self.assertEqual(add_months(date(2024, 2, 29), 12), date(2025, 2, 28))
        expired = self.make_item('Old', purchase_date=date.today() - timedelta(days=400), warranty_months=12)
        self.assertEqual(expired.warranty_status, 'expired')
        soon = self.make_item('Soon', warranty_months=1)
        self.assertEqual(soon.warranty_status, 'expiring')
        far = self.make_item('Far', warranty_months=36)
        self.assertEqual(far.warranty_status, 'active')
        none = self.make_item('None', warranty_months=0)
        self.assertEqual(none.warranty_status, 'none')

    @override_settings(FREE_ITEM_LIMIT=2)
    def test_free_limit_blocks_then_demo_upgrade_unlocks(self):
        self.make_item('One')
        self.make_item('Two', purchase_date=date.today() - timedelta(days=40))
        r = self.client.get(reverse('item_create'))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r['Location'], reverse('billing:upgrade'))
        r = self.client.post(reverse('item_create'), self.payload())
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Item.objects.filter(owner=self.user).count(), 2)

        # Demo upgrade through the real checkout view unlocks unlimited items.
        r = self.client.post(reverse('billing:checkout'))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(BillingProfile.objects.get(user=self.user).plan, 'pro')
        r = self.client.post(reverse('item_create'), self.payload(name='Third item'))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Item.objects.filter(owner=self.user).count(), 3)
        r = self.client.get(reverse('home'))
        self.assertContains(r, 'Export CSV')

    def test_receipt_upload_is_pro_only(self):
        r = self.client.post(reverse('item_create'), self.payload(receipt=make_image()))
        item = Item.objects.get(owner=self.user)
        self.assertFalse(item.receipt)

        BillingProfile.objects.create(user=self.user, plan='pro', status='demo')
        r = self.client.post(reverse('item_create'), self.payload(name='Camera', receipt=make_image()))
        self.assertEqual(r.status_code, 302)
        item = Item.objects.get(owner=self.user, name='Camera')
        self.assertTrue(item.receipt)
        self.assertTrue(item.has_receipt_file)
        # Uploaded receipts use an absolute /media/ URL, are served when DEBUG=0,
        # and require a signed-in user.
        self.assertTrue(item.receipt.url.startswith('/media/receipts/'))
        r = self.client.get(item.receipt.url)
        self.assertEqual(r.status_code, 200)
        r.close()
        self.client.logout()
        r = self.client.get(item.receipt.url)
        self.assertEqual(r.status_code, 302)
        self.assertIn('/accounts/login/', r['Location'])

    def test_csv_export_is_pro_only(self):
        self.make_item('Fridge', price=Decimal('19999.00'))
        r = self.client.get(reverse('export_csv'))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r['Location'], reverse('billing:upgrade'))
        BillingProfile.objects.create(user=self.user, plan='pro', status='demo')
        r = self.client.get(reverse('export_csv'))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r['Content-Type'], 'text/csv')
        self.assertIn('Fridge', r.content.decode())

    def test_filters_and_delete(self):
        self.make_item('Expired item', purchase_date=date.today() - timedelta(days=500), warranty_months=6)
        self.make_item('Active item', warranty_months=36)
        r = self.client.get(reverse('home'), {'filter': 'expired'})
        html = r.content.decode()
        self.assertContains(r, 'Expired item')
        self.assertEqual(html.count('Open claim sheet'), 1)  # only the expired-card list entry
        r = self.client.get(reverse('home'), {'filter': 'active'})
        self.assertContains(r, 'Active item')
        r = self.client.get(reverse('home'), {'q': 'active'})
        self.assertContains(r, 'Active item')
        item = Item.objects.get(name='Active item')
        r = self.client.post(reverse('item_delete', args=[item.pk]))
        self.assertEqual(r.status_code, 302)
        self.assertFalse(Item.objects.filter(pk=item.pk).exists())

    def test_healthz(self):
        self.assertEqual(self.client.get('/healthz/').json(), {'ok': True})
