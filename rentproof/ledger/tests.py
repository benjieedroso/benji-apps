from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from billing.models import BillingProfile

from .models import Evidence, Issue, Lease, Payment


def make_image(name='room.png'):
    buf = BytesIO()
    Image.new('RGB', (20, 20), 'gray').save(buf, format='PNG')
    return SimpleUploadedFile(name, buf.getvalue(), content_type='image/png')


class RentProofTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('mia', 'mia@example.com', 'Str0ng-pass-2026')
        self.client.force_login(self.user)

    def make_lease(self, label='Studio A', **kw):
        data = {
            'owner': self.user, 'label': label, 'address': '12 Mabini St',
            'landlord_name': 'Mr. Santos', 'landlord_contact': '0917 000 0000',
            'monthly_rent': Decimal('8000.00'), 'deposit_amount': Decimal('16000.00'),
            'move_in_date': date.today() - timedelta(days=60),
        }
        data.update(kw)
        return Lease.objects.create(**data)

    def go_pro(self):
        BillingProfile.objects.update_or_create(user=self.user, defaults={'plan': 'pro', 'status': 'demo'})

    def payment_payload(self, **kw):
        data = {
            'period': 'December 2026', 'paid_on': date.today().isoformat(), 'amount': '8000.00',
            'method': 'gcash', 'reference': 'GC-123456', 'notes': 'December rent',
        }
        data.update(kw)
        return data

    def test_home_and_lease_creation(self):
        self.client.logout()
        anon = self.client.get(reverse('home'))
        self.assertEqual(anon.status_code, 200)
        self.assertContains(anon, 'Create free account')
        self.client.force_login(self.user)
        r = self.client.get(reverse('home'))
        self.assertContains(r, 'Start your tenancy paper trail')

        payload = {
            'label': 'Studio near university', 'address': '12 Mabini St', 'landlord_name': 'Mr. Santos',
            'landlord_contact': '0917 000 0000', 'monthly_rent': '8000', 'deposit_amount': '16000',
            'move_in_date': (date.today() - timedelta(days=30)).isoformat(), 'move_out_date': '', 'notes': '1 year lease',
        }
        r = self.client.post(reverse('lease_create'), payload)
        self.assertEqual(r.status_code, 302)
        lease = Lease.objects.get(owner=self.user)
        self.assertEqual(lease.label, 'Studio near university')
        r = self.client.get(reverse('lease_detail', args=[lease.pk]))
        self.assertContains(r, 'Payment ledger')
        self.assertContains(r, 'Maintenance &amp; issue log')

    def test_move_out_before_move_in_is_rejected(self):
        today = date.today()
        payload = {
            'label': 'Bad dates', 'monthly_rent': '5000', 'deposit_amount': '0',
            'move_in_date': today.isoformat(), 'move_out_date': (today - timedelta(days=1)).isoformat(),
        }
        r = self.client.post(reverse('lease_create'), payload)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'cannot be before')
        self.assertEqual(Lease.objects.count(), 0)

    def test_payment_ledger_running_total_receipt_and_ownership(self):
        lease = self.make_lease()
        r = self.client.post(reverse('payment_create', args=[lease.pk]), self.payment_payload(amount='8000'))
        self.assertEqual(r.status_code, 302)
        r = self.client.post(reverse('payment_create', args=[lease.pk]), self.payment_payload(amount='4500', period='January 2027'))
        self.assertEqual(r.status_code, 302)
        payments = list(lease.payments.all())
        self.assertEqual(len(payments), 2)
        self.assertEqual(payments[1].receipt_no, f'RP-{lease.pk:04d}-{payments[1].pk:05d}')

        r = self.client.get(reverse('lease_detail', args=[lease.pk]))
        html = r.content.decode()
        self.assertIn('12500.00', html)  # paid total
        self.assertIn('4500.00', html)   # running total of second payment
        self.assertEqual(html.count('Running total'), 2)  # header + card

        r = self.client.get(reverse('receipt_print', args=[payments[0].pk]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Proof of payment')
        self.assertContains(r, payments[0].receipt_no)
        self.assertContains(r, 'GC-123456')

        other = get_user_model().objects.create_user('intruder', 'x@example.com', 'Str0ng-pass-2026')
        self.client.force_login(other)
        self.assertEqual(self.client.get(reverse('receipt_print', args=[payments[0].pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('lease_detail', args=[lease.pk])).status_code, 404)

    @override_settings(FREE_LEASE_LIMIT=1, FREE_PAYMENT_LIMIT=2)
    def test_free_limits_then_pro_unlocks(self):
        lease = self.make_lease()
        # second lease blocked
        r = self.client.get(reverse('lease_create'))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r['Location'], reverse('billing:upgrade'))
        # payments: two allowed, third blocked
        for _ in range(2):
            r = self.client.post(reverse('payment_create', args=[lease.pk]), self.payment_payload())
            self.assertEqual(r.status_code, 302)
        self.assertEqual(lease.payments.count(), 2)
        r = self.client.post(reverse('payment_create', args=[lease.pk]), self.payment_payload())
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r['Location'], reverse('billing:upgrade'))
        self.assertEqual(lease.payments.count(), 2)

        self.client.post(reverse('billing:checkout'))  # demo upgrade
        self.assertEqual(self.client.post(reverse('payment_create', args=[lease.pk]), self.payment_payload()).status_code, 302)
        self.assertEqual(self.client.post(reverse('lease_create'), {
            'label': 'Second place', 'monthly_rent': '5000', 'deposit_amount': '0',
            'move_in_date': date.today().isoformat(), 'move_out_date': '',
        }).status_code, 302)
        self.assertEqual(Lease.objects.filter(owner=self.user).count(), 2)

    def test_proof_pack_and_csv_are_pro_only(self):
        lease = self.make_lease()
        self.client.post(reverse('payment_create', args=[lease.pk]), self.payment_payload())
        self.client.post(reverse('issue_create', args=[lease.pk]), {
            'title': 'Leaking faucet', 'description': 'Told landlord on Viber', 'reported_on': date.today().isoformat(),
        })
        evidence = Evidence.objects.create(lease=lease, kind='move_in', title='Wall crack', taken_on=date.today())

        r = self.client.get(reverse('proof_pack', args=[lease.pk]))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r['Location'], reverse('billing:upgrade'))
        r = self.client.get(reverse('export_csv', args=[lease.pk]))
        self.assertEqual(r.status_code, 302)

        self.go_pro()
        r = self.client.get(reverse('proof_pack', args=[lease.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Tenancy Proof Pack')
        self.assertContains(r, 'Wall crack')
        self.assertContains(r, 'Leaking faucet')
        r = self.client.get(reverse('export_csv', args=[lease.pk]))
        self.assertEqual(r['Content-Type'], 'text/csv')
        self.assertIn('GC-123456', r.content.decode())
        self.assertEqual(evidence.lease, lease)

    def test_evidence_photo_is_pro_only(self):
        lease = self.make_lease()
        self.client.post(reverse('evidence_create', args=[lease.pk]), {
            'kind': 'move_in', 'title': 'Kitchen', 'taken_on': date.today().isoformat(),
            'notes': 'Clean', 'photo': make_image(),
        })
        e = Evidence.objects.get(lease=lease)
        self.assertFalse(e.photo)

        self.go_pro()
        self.client.post(reverse('evidence_create', args=[lease.pk]), {
            'kind': 'move_out', 'title': 'Bedroom', 'taken_on': date.today().isoformat(),
            'notes': 'Wall dented', 'photo': make_image(),
        })
        e2 = Evidence.objects.get(lease=lease, kind='move_out')
        self.assertTrue(e2.photo)
        # Uploaded evidence uses an absolute /media/ URL and requires a signed-in user.
        self.assertTrue(e2.photo.url.startswith('/media/evidence/'))
        r = self.client.get(e2.photo.url)
        self.assertEqual(r.status_code, 200)
        r.close()
        self.client.logout()
        r = self.client.get(e2.photo.url)
        self.assertEqual(r.status_code, 302)
        self.assertIn('/accounts/login/', r['Location'])

    def test_issue_status_cycle_and_delete(self):
        lease = self.make_lease()
        self.client.post(reverse('issue_create', args=[lease.pk]), {
            'title': 'Broken aircon', 'description': '', 'reported_on': date.today().isoformat(),
        })
        issue = Issue.objects.get(lease=lease)
        self.assertEqual(issue.status, 'open')
        self.client.post(reverse('issue_cycle_status', args=[issue.pk]))
        issue.refresh_from_db()
        self.assertEqual((issue.status, issue.resolved_on), ('waiting', None))
        self.client.post(reverse('issue_cycle_status', args=[issue.pk]))
        issue.refresh_from_db()
        self.assertEqual(issue.status, 'resolved')
        self.assertEqual(issue.resolved_on, date.today())
        self.client.post(reverse('issue_cycle_status', args=[issue.pk]))
        issue.refresh_from_db()
        self.assertEqual((issue.status, issue.resolved_on), ('open', None))
        self.client.post(reverse('issue_delete', args=[issue.pk]))
        self.assertFalse(Issue.objects.filter(pk=issue.pk).exists())

    def test_delete_lease_cascades(self):
        lease = self.make_lease()
        self.client.post(reverse('payment_create', args=[lease.pk]), self.payment_payload())
        self.assertEqual(Payment.objects.count(), 1)
        r = self.client.post(reverse('lease_delete', args=[lease.pk]))
        self.assertEqual(r.status_code, 302)
        self.assertEqual((Lease.objects.count(), Payment.objects.count()), (0, 0))
