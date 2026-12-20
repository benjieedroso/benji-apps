from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from billing.models import BillingProfile

from .models import Appointment, CareNote, DoseLog, Medication, Membership, Recipient


class CareCircleTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('ana', 'ana@example.com', 'Str0ng-pass-2026')
        self.client.force_login(self.user)

    def make_recipient(self, name='Lola Maria', owner=None):
        owner = owner or self.user
        r = Recipient.objects.create(owner=owner, name=name, relationship='Grandmother')
        Membership.objects.create(recipient=r, user=owner, role='owner')
        return r

    def make_med(self, recipient, name='Metformin', **kw):
        return Medication.objects.create(recipient=recipient, name=name, **kw)

    def go_pro(self):
        BillingProfile.objects.update_or_create(user=self.user, defaults={'plan': 'pro', 'status': 'demo'})

    def recipient_payload(self, **kw):
        data = {
            'name': 'Lola Maria', 'relationship': 'Grandmother', 'birth_date': '1952-05-10',
            'blood_type': 'O+', 'allergies': 'Penicillin', 'conditions': 'Type 2 diabetes',
            'doctor_name': 'Dr. Reyes', 'doctor_phone': '0917 111 2222',
            'emergency_contact': 'Tita Joy 0917 333 4444', 'pharmacy': 'Mercury Drug', 'notes': '',
        }
        data.update(kw)
        return data

    def test_anonymous_home_shows_landing_and_private_pages_require_login(self):
        self.client.logout()
        r = self.client.get(reverse('home'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Create free account')
        private = self.client.get(reverse('billing:upgrade'))
        self.assertEqual(private.status_code, 302)
        self.assertIn('/accounts/login/', private['Location'])

    def test_create_recipient_creates_owner_membership_and_invite_code(self):
        r = self.client.get(reverse('home'))
        self.assertContains(r, 'Who are you caring for?')
        r = self.client.post(reverse('recipient_create'), self.recipient_payload())
        self.assertEqual(r.status_code, 302)
        recipient = Recipient.objects.get(owner=self.user)
        self.assertTrue(recipient.invite_code)
        self.assertEqual(len(recipient.invite_code), 8)
        self.assertTrue(recipient.is_owner(self.user))
        self.assertTrue(Membership.objects.filter(recipient=recipient, user=self.user, role='owner').exists())
        self.assertEqual(recipient.age, timezone.localdate().year - 1952 - ((timezone.localdate().month, timezone.localdate().day) < (5, 10)))

        r = self.client.get(reverse('recipient_detail', args=[recipient.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Today's medication checklist")
        self.assertContains(r, 'Penicillin')
        self.assertContains(r, 'Invite family with Family Pro')

    @override_settings(FREE_RECIPIENT_LIMIT=1)
    def test_free_recipient_limit_then_pro_unlocks(self):
        self.make_recipient('Lola Maria')
        r = self.client.get(reverse('recipient_create'))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r['Location'], reverse('billing:upgrade'))
        r = self.client.post(reverse('recipient_create'), self.recipient_payload(name='Second person'))
        self.assertEqual(Recipient.objects.count(), 1)

        self.client.post(reverse('billing:checkout'))  # demo upgrade
        self.assertEqual(BillingProfile.objects.get(user=self.user).plan, 'pro')
        r = self.client.post(reverse('recipient_create'), self.recipient_payload(name='Second person'))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Recipient.objects.filter(owner=self.user).count(), 2)

    @override_settings(FREE_MED_LIMIT=2)
    def test_free_active_med_limit_and_stopped_meds_dont_count(self):
        recipient = self.make_recipient()
        for name in ('Metformin', 'Amlodipine'):
            r = self.client.post(reverse('med_create', args=[recipient.pk]), {
                'name': name, 'dose': '1 tablet', 'frequency': 'Once daily', 'time_of_day': '8:00 AM',
                'with_food': 'after', 'prescriber': 'Dr. Reyes', 'notes': '', 'is_active': 'on',
            })
            self.assertEqual(r.status_code, 302)
        self.assertEqual(recipient.medications.count(), 2)
        # third active med blocked for Free users
        r = self.client.post(reverse('med_create', args=[recipient.pk]), {
            'name': 'Atorvastatin', 'dose': '', 'frequency': '', 'time_of_day': '', 'with_food': '',
            'prescriber': '', 'notes': '', 'is_active': 'on',
        })
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r['Location'], reverse('billing:upgrade'))
        self.assertEqual(recipient.medications.count(), 2)
        # stopping one frees a slot
        med = recipient.medications.get(name='Amlodipine')
        self.client.post(reverse('med_edit', args=[med.pk]), {
            'name': 'Amlodipine', 'dose': '1 tablet', 'frequency': 'Once daily', 'time_of_day': '',
            'with_food': '', 'prescriber': '', 'notes': 'Stopped by doctor', 'is_active': '',
        })
        med.refresh_from_db()
        self.assertFalse(med.is_active)
        r = self.client.post(reverse('med_create', args=[recipient.pk]), {
            'name': 'Atorvastatin', 'dose': '', 'frequency': '', 'time_of_day': '', 'with_food': '',
            'prescriber': '', 'notes': '', 'is_active': 'on',
        })
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r['Location'], reverse('recipient_detail', args=[recipient.pk]) + '#medications')
        self.assertEqual(recipient.active_medications.__len__(), 2)

        # Pro can add beyond the free limit
        self.go_pro()
        r = self.client.post(reverse('med_create', args=[recipient.pk]), {
            'name': 'Vitamin D', 'dose': '', 'frequency': '', 'time_of_day': '', 'with_food': '',
            'prescriber': '', 'notes': '', 'is_active': 'on',
        })
        self.assertEqual(r.status_code, 302)
        self.assertEqual(len(recipient.active_medications), 3)

    def test_dose_checklist_given_skip_undo(self):
        recipient = self.make_recipient()
        med = self.make_med(recipient, 'Metformin', dose='500 mg', time_of_day='8:00 AM')
        self.make_med(recipient, 'Amlodipine', is_active=False)
        r = self.client.get(reverse('recipient_detail', args=[recipient.pk]))
        self.assertContains(r, '0 of 1 given')
        self.assertContains(r, 'Due')

        r = self.client.post(reverse('dose_mark', args=[med.pk]), {'action': 'given'})
        self.assertEqual(r.status_code, 302)
        log = DoseLog.objects.get(medication=med, date=timezone.localdate())
        self.assertTrue(log.given)
        self.assertEqual(log.recorded_by, self.user)
        r = self.client.get(reverse('recipient_detail', args=[recipient.pk]))
        self.assertContains(r, '1 of 1 given')
        self.assertContains(r, 'Recorded ')

        self.client.post(reverse('dose_mark', args=[med.pk]), {'action': 'skip'})
        log.refresh_from_db()
        self.assertFalse(log.given)
        self.assertEqual(log.note, 'Skipped / held')
        r = self.client.get(reverse('recipient_detail', args=[recipient.pk]))
        self.assertContains(r, '0 of 1 given')
        self.assertContains(r, 'Skipped / held')

        self.client.post(reverse('dose_mark', args=[med.pk]), {'action': 'clear'})
        self.assertFalse(DoseLog.objects.filter(medication=med).exists())

    def test_appointments_and_notes(self):
        recipient = self.make_recipient()
        future = timezone.now() + timedelta(days=3)
        past = timezone.now() - timedelta(days=3)
        r = self.client.post(reverse('appointment_create', args=[recipient.pk]), {
            'title': 'Cardiology follow-up', 'doctor': 'Dr. Santos', 'location': 'St. Luke&#x27;s',
            'starts_at': timezone.localtime(future).strftime('%Y-%m-%dT%H:%M'),
            'notes': 'Ask about dosage', 'outcome': '',
        })
        self.assertEqual(r.status_code, 302)
        self.assertEqual(recipient.appointments.count(), 1)
        appt = recipient.appointments.get()
        self.assertEqual(appt.state, 'upcoming')

        self.client.post(reverse('appointment_create', args=[recipient.pk]), {
            'title': 'Dental check', 'starts_at': timezone.localtime(past).strftime('%Y-%m-%dT%H:%M'),
        })
        old = recipient.appointments.get(title='Dental check')
        self.assertEqual(old.state, 'past')

        r = self.client.get(reverse('recipient_detail', args=[recipient.pk]))
        self.assertContains(r, 'Cardiology follow-up')
        self.assertContains(r, 'Ask about dosage')
        self.assertContains(r, 'Past &amp; completed appointments (1)')

        self.client.post(reverse('appointment_edit', args=[appt.pk]), {
            'title': 'Cardiology follow-up', 'doctor': 'Dr. Santos', 'location': "St. Luke's",
            'starts_at': timezone.localtime(future).strftime('%Y-%m-%dT%H:%M'),
            'notes': 'Ask about dosage', 'completed': 'on', 'outcome': 'Continue same dose',
        })
        appt.refresh_from_db()
        self.assertTrue(appt.completed)
        self.assertEqual(appt.outcome, 'Continue same dose')

        # notes
        r = self.client.post(reverse('note_create', args=[recipient.pk]), {'category': 'handoff', 'text': 'Ate lunch, mild cough'})
        self.assertEqual(r.status_code, 302)
        note = CareNote.objects.get(recipient=recipient)
        self.assertEqual(note.author, self.user)
        r = self.client.post(reverse('note_create', args=[recipient.pk]), {'category': 'handoff', 'text': '   '})
        self.assertEqual(CareNote.objects.count(), 1)
        r = self.client.get(reverse('recipient_detail', args=[recipient.pk]))
        self.assertContains(r, 'Ate lunch, mild cough')

        self.client.post(reverse('note_delete', args=[note.pk]))
        self.assertFalse(CareNote.objects.filter(pk=note.pk).exists())

        self.client.post(reverse('appointment_delete', args=[appt.pk]))
        self.assertFalse(Appointment.objects.filter(pk=appt.pk).exists())

    def test_unrelated_user_gets_404(self):
        recipient = self.make_recipient()
        med = self.make_med(recipient)
        stranger = get_user_model().objects.create_user('stranger', 's@example.com', 'Str0ng-pass-2026')
        self.client.force_login(stranger)
        self.assertEqual(self.client.get(reverse('recipient_detail', args=[recipient.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('dose_mark', args=[med.pk]), {'action': 'given'}).status_code, 404)
        self.assertEqual(self.client.get(reverse('summary_print', args=[recipient.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('home')).status_code, 200)
        self.assertNotContains(self.client.get(reverse('home')), 'Lola Maria')

    def test_invite_requires_pro_to_regenerate_and_pro_member_join(self):
        recipient = self.make_recipient()
        r = self.client.post(reverse('regenerate_code', args=[recipient.pk]))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r['Location'], reverse('billing:upgrade'))

        self.go_pro()
        old_code = recipient.invite_code
        r = self.client.get(reverse('recipient_detail', args=[recipient.pk]))
        self.assertContains(r, old_code)
        self.client.post(reverse('regenerate_code', args=[recipient.pk]))
        recipient.refresh_from_db()
        self.assertNotEqual(recipient.invite_code, old_code)
        code = recipient.invite_code

        # A second family member joins with the code.
        sib = get_user_model().objects.create_user('ben', 'ben@example.com', 'Str0ng-pass-2026')
        self.client.force_login(sib)
        r = self.client.post(reverse('invite_join'), {'code': code.lower()})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r['Location'], reverse('recipient_detail', args=[recipient.pk]))
        self.assertTrue(recipient.can_access(sib) and not recipient.is_owner(sib))

        # The member sees the shared checklist and can check off a dose.
        med = self.make_med(recipient)
        r = self.client.get(reverse('recipient_detail', args=[recipient.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'You are a caregiver')
        self.assertNotContains(r, 'Invite a family member')
        self.client.post(reverse('dose_mark', args=[med.pk]), {'action': 'given'})
        self.assertTrue(DoseLog.objects.filter(medication=med, recorded_by=sib).exists())
        # Members cannot edit or delete the recipient profile, or remove people.
        self.assertEqual(self.client.get(reverse('recipient_edit', args=[recipient.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('recipient_delete', args=[recipient.pk])).status_code, 404)
        membership = Membership.objects.get(recipient=recipient, user=sib)
        self.assertEqual(self.client.post(reverse('member_remove', args=[membership.pk])).status_code, 404)

        # Bad code does nothing.
        self.client.post(reverse('invite_join'), {'code': 'NOPE1234'})
        # Owner removes the member.
        self.client.force_login(self.user)
        r = self.client.post(reverse('member_remove', args=[membership.pk]))
        self.assertEqual(r.status_code, 302)
        self.assertFalse(Membership.objects.filter(pk=membership.pk).exists())
        self.client.force_login(sib)
        self.assertEqual(self.client.get(reverse('recipient_detail', args=[recipient.pk])).status_code, 404)
        # Bad code gives an error message, not a crash.
        r = self.client.post(reverse('invite_join'), {'code': 'NOPE1234'}, follow=True)
        self.assertContains(r, 'not valid')

    def test_summary_print_is_pro_only(self):
        recipient = self.make_recipient()
        recipient.allergies = 'Penicillin'
        recipient.save(update_fields=['allergies'])
        self.make_med(recipient, 'Metformin', dose='500 mg')
        self.client.post(reverse('note_create', args=[recipient.pk]), {'category': 'observation', 'text': 'Doing well'})
        r = self.client.get(reverse('summary_print', args=[recipient.pk]))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r['Location'], reverse('billing:upgrade'))

        self.go_pro()
        r = self.client.get(reverse('summary_print', args=[recipient.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Doctor Visit Summary')
        self.assertContains(r, 'Metformin')
        self.assertContains(r, 'Penicillin')
        self.assertContains(r, 'Doing well')

    def test_owner_only_edit_and_delete_cascade(self):
        recipient = self.make_recipient()
        self.make_med(recipient)
        self.client.post(reverse('note_create', args=[recipient.pk]), {'category': 'other', 'text': 'Note'})
        r = self.client.post(reverse('recipient_edit', args=[recipient.pk]), self.recipient_payload(name='Lola Maria Santos'))
        self.assertEqual(r.status_code, 302)
        recipient.refresh_from_db()
        self.assertEqual(recipient.name, 'Lola Maria Santos')
        self.client.post(reverse('recipient_delete', args=[recipient.pk]))
        self.assertEqual(Recipient.objects.count(), 0)
        self.assertEqual(Medication.objects.count(), 0)
        self.assertEqual(CareNote.objects.count(), 0)
