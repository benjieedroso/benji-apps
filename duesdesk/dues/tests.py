from datetime import date
from decimal import Decimal
from urllib.parse import quote

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from billing.models import BillingProfile

from .models import Attendance, DuesPayment, Group, Meeting, Member


def current_period():
    return timezone.localdate().strftime('%B %Y')


class DuesDeskTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('treasurer', 'tres@example.com', 'Str0ng-pass-2026')
        self.client.force_login(self.user)

    def make_group(self, name='Barangay Youth Club', dues='100.00', owner=None, **kw):
        return Group.objects.create(
            owner=owner or self.user, name=name, dues_amount=Decimal(dues), cycle='monthly', **kw
        )

    def make_member(self, group, name, **kw):
        return Member.objects.create(group=group, name=name, **kw)

    def make_payment(self, member, amount='100.00', period=None, **kw):
        return DuesPayment.objects.create(
            member=member, period=period or current_period(), amount=Decimal(amount),
            method=kw.pop('method', 'cash'), recorded_by=kw.pop('recorded_by', self.user), **kw
        )

    def go_pro(self, user=None):
        BillingProfile.objects.update_or_create(user=user or self.user, defaults={'plan': 'pro', 'status': 'demo'})

    def payment_payload(self, member, **kw):
        data = {
            'member': member.pk, 'period': current_period(), 'amount': '100.00',
            'paid_on': timezone.localdate().isoformat(), 'method': 'gcash',
            'reference': 'GC-998877', 'notes': '',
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

    def test_create_group_member_payment_and_balances(self):
        r = self.client.get(reverse('home'))
        self.assertContains(r, 'Start with your first group')

        r = self.client.post(reverse('group_create'), {
            'name': 'Barangay Youth Club', 'description': 'Youth org', 'currency': 'PHP',
            'dues_amount': '100.00', 'cycle': 'monthly',
        })
        self.assertEqual(r.status_code, 302)
        group = Group.objects.get(owner=self.user)
        self.assertEqual(group.name, 'Barangay Youth Club')
        self.assertEqual(group.owner, self.user)

        names = ['Juan Dela Cruz', 'Maria Clara', 'Jose Rizal']
        for name in names:
            r = self.client.post(reverse('member_create', args=[group.pk]), {
                'name': name, 'email': '', 'phone': '', 'joined_on': timezone.localdate().isoformat(),
                'is_active': 'on', 'notes': '',
            })
            self.assertEqual(r.status_code, 302)
        self.assertEqual(group.members.count(), 3)
        juan = group.members.get(name='Juan Dela Cruz')
        maria = group.members.get(name='Maria Clara')
        jose = group.members.get(name='Jose Rizal')

        r = self.client.post(reverse('member_payment_create', args=[group.pk, juan.pk]), self.payment_payload(juan, amount='100.00'))
        self.assertEqual(r.status_code, 302)
        self.assertIn('#payments', r['Location'])
        r = self.client.post(reverse('member_payment_create', args=[group.pk, maria.pk]), self.payment_payload(maria, amount='40.00', reference='GC-PARTIAL'))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(DuesPayment.objects.filter(member__group=group).count(), 2)

        r = self.client.get(reverse('group_detail', args=[group.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context['active_count'], 3)
        self.assertEqual(r.context['paid_count'], 1)
        self.assertEqual(r.context['partial_count'], 1)
        self.assertEqual(r.context['unpaid_count'], 1)
        self.assertEqual(r.context['expected'], Decimal('300.00'))
        self.assertEqual(r.context['collected'], Decimal('140.00'))
        self.assertEqual(r.context['outstanding'], Decimal('160.00'))
        self.assertEqual(r.context['rate'], 47)
        self.assertEqual(r.context['rate_bar'], 47)
        html = r.content.decode()
        self.assertIn('Juan Dela Cruz', html)
        self.assertIn('GC-PARTIAL', html)
        self.assertEqual(html.count('badge-green">Paid<'), 1)
        self.assertEqual(html.count('badge-amber">Partial<'), 1)
        self.assertEqual(html.count('badge-red">Unpaid<'), 1)
        # inactive members don't exist yet
        self.assertEqual(r.context['members_inactive'], [])

        # A payment for another period shows when switching period.
        self.make_payment(jose, '100.00', period='January 2027', reference='GC-JAN')
        r = self.client.get(reverse('group_detail', args=[group.pk]), {'period': 'January 2027'})
        self.assertEqual(r.context['period'], 'January 2027')
        self.assertEqual(r.context['paid_count'], 1)
        self.assertEqual(r.context['partial_count'], 0)
        self.assertEqual(r.context['unpaid_count'], 2)
        self.assertEqual(r.context['collected'], Decimal('100.00'))
        self.assertEqual(r.context['outstanding'], Decimal('200.00'))
        self.assertContains(r, 'GC-JAN')
        self.assertNotContains(r, 'GC-PARTIAL')
        self.assertIn('January 2027', r.context['periods'])
        self.assertIn(current_period(), r.context['periods'])

    def test_inactive_member_excluded_from_active_counts_but_history_kept(self):
        group = self.make_group()
        active = self.make_member(group, 'Active Person')
        former = self.make_member(group, 'Former Person', is_active=False)
        self.make_payment(active, '100.00')
        r = self.client.get(reverse('group_detail', args=[group.pk]))
        self.assertEqual(r.context['active_count'], 1)
        self.assertEqual(r.context['expected'], Decimal('100.00'))
        self.assertEqual(r.context['outstanding'], Decimal('0.00'))
        self.assertEqual(r.context['rate'], 100)
        self.assertEqual([m.pk for m in r.context['members_inactive']], [former.pk])
        self.assertContains(r, 'Inactive / former members (1)')

    def test_payment_validation(self):
        group = self.make_group()
        member = self.make_member(group, 'Juan')
        r = self.client.post(reverse('member_payment_create', args=[group.pk, member.pk]), self.payment_payload(member, amount='0'))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(DuesPayment.objects.count(), 0)
        self.assertContains(r, 'greater than zero')
        r = self.client.post(reverse('member_payment_create', args=[group.pk, member.pk]), self.payment_payload(member, period='   '))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(DuesPayment.objects.count(), 0)
        # Member from another group cannot be selected for this group's payment.
        other_group = self.make_group('Other Group')
        outsider = self.make_member(other_group, 'Outsider')
        r = self.client.post(reverse('payment_create', args=[group.pk]), self.payment_payload(outsider))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(DuesPayment.objects.count(), 0)

    @override_settings(FREE_GROUP_LIMIT=1, FREE_MEMBER_LIMIT=2)
    def test_free_limits_then_demo_upgrade_unlocks(self):
        group = self.make_group()
        first = self.make_member(group, 'One')
        self.make_member(group, 'Two')

        # Second group blocked on Free.
        r = self.client.get(reverse('group_create'))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r['Location'], reverse('billing:upgrade'))
        r = self.client.post(reverse('group_create'), {'name': 'Second Group', 'dues_amount': '50', 'currency': 'PHP', 'cycle': 'monthly'})
        self.assertEqual(Group.objects.count(), 1)
        self.assertEqual(r['Location'], reverse('billing:upgrade'))

        # Third member blocked on Free.
        r = self.client.get(reverse('member_create', args=[group.pk]))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r['Location'], reverse('billing:upgrade'))
        r = self.client.post(reverse('member_create', args=[group.pk]), {'name': 'Three', 'is_active': 'on'})
        self.assertEqual(r['Location'], reverse('billing:upgrade'))
        self.assertEqual(group.members.count(), 2)

        # Demo checkout switches to Pro.
        r = self.client.post(reverse('billing:checkout'))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(BillingProfile.objects.get(user=self.user).plan, 'pro')

        r = self.client.post(reverse('member_create', args=[group.pk]), {'name': 'Three', 'is_active': 'on'})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(group.members.count(), 3)
        r = self.client.post(reverse('group_create'), {'name': 'Second Group', 'dues_amount': '50', 'currency': 'PHP', 'cycle': 'monthly'})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Group.objects.filter(owner=self.user).count(), 2)
        self.assertEqual(first.group_id, group.pk)

    def test_payment_create_via_group_url_and_validation(self):
        group = self.make_group(dues='250.00', currency='PHP')
        member = self.make_member(group, 'Juan')
        r = self.client.get(reverse('payment_create', args=[group.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Record a dues payment')
        r = self.client.post(reverse('payment_create', args=[group.pk]), self.payment_payload(member, amount='250.00', reference='OR-1'))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r['Location'], reverse('group_detail', args=[group.pk]) + '?period=' + quote(current_period(), safe='') + '#payments')
        payment = DuesPayment.objects.get(member=member)
        self.assertEqual(payment.recorded_by, self.user)
        self.assertEqual(payment.receipt_no, f'DD-{payment.pk:05d}')
        self.assertEqual(payment.get_method_display(), 'GCash / e-wallet')

        # Payment delete
        r = self.client.post(reverse('payment_delete', args=[payment.pk]))
        self.assertEqual(r.status_code, 302)
        self.assertFalse(DuesPayment.objects.filter(pk=payment.pk).exists())

    def test_attendance_checkin_is_pro_only_and_saves_statuses(self):
        group = self.make_group()
        a = self.make_member(group, 'Ana')
        b = self.make_member(group, 'Ben')
        c = self.make_member(group, 'Cara')
        self.client.post(reverse('meeting_create', args=[group.pk]), {
            'title': 'Monthly assembly', 'date': timezone.localdate().isoformat(), 'notes': 'Budget approval',
        })
        meeting = Meeting.objects.get(group=group)
        self.assertEqual(meeting.group, group)

        # Free: check-in redirects to upgrade, nothing saved.
        r = self.client.get(reverse('meeting_checkin', args=[meeting.pk]))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r['Location'], reverse('billing:upgrade'))
        r = self.client.post(reverse('meeting_checkin', args=[meeting.pk]), {f'status_{a.pk}': 'present'})
        self.assertEqual(r['Location'], reverse('billing:upgrade'))
        self.assertEqual(Attendance.objects.count(), 0)

        # Group detail shows the Pro badge prompt instead of a working check-in link.
        r = self.client.get(reverse('group_detail', args=[group.pk]))
        self.assertContains(r, 'Check in attendance <span class="badge badge-amber">Pro</span>')
        self.assertContains(r, 'No attendance recorded yet.')

        self.go_pro()
        r = self.client.get(reverse('meeting_checkin', args=[meeting.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Who showed up?')
        self.assertEqual(r.context['unmarked_count'], 3)

        r = self.client.post(reverse('meeting_checkin', args=[meeting.pk]), {
            f'status_{a.pk}': 'present', f'status_{b.pk}': 'excused', f'status_{c.pk}': 'absent',
        })
        self.assertEqual(r.status_code, 302)
        statuses = dict(Attendance.objects.filter(meeting=meeting).values_list('member_id', 'status'))
        self.assertEqual(statuses, {a.pk: 'present', b.pk: 'excused', c.pk: 'absent'})
        r = self.client.get(reverse('meeting_checkin', args=[meeting.pk]))
        self.assertEqual((r.context['present_count'], r.context['excused_count'], r.context['absent_count'], r.context['unmarked_count']), (1, 1, 1, 0))

        # Submitting with a member left unmarked removes their record.
        r = self.client.post(reverse('meeting_checkin', args=[meeting.pk]), {f'status_{a.pk}': 'present', f'status_{c.pk}': ''})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(list(Attendance.objects.filter(meeting=meeting).values_list('member_id', 'status')), [(a.pk, 'present')])

        r = self.client.get(reverse('group_detail', args=[group.pk]))
        meeting = r.context['meetings'][0]
        self.assertEqual((meeting.present_count, meeting.absent_count, meeting.excused_count, meeting.unmarked_count), (1, 0, 0, 2))
        self.assertEqual(meeting.attendance_pct, 33)
        self.assertContains(r, 'Check in attendance')

        # Delete meeting cascades attendance.
        r = self.client.post(reverse('meeting_delete', args=[meeting.pk]))
        self.assertEqual(r.status_code, 302)
        self.assertEqual((Meeting.objects.count(), Attendance.objects.count()), (0, 0))

    def test_statements_reports_and_csv_are_pro_only(self):
        group = self.make_group(currency='PHP')
        member = self.make_member(group, 'Juan Dela Cruz', email='juan@example.com')
        payment = self.make_payment(member, '100.00', reference='GC-5566', period='December 2026')
        self.make_payment(member, '50.00', reference='CASH-2', period='December 2026')
        self.client.post(reverse('meeting_create', args=[group.pk]), {'title': 'Assembly', 'date': '2026-12-15', 'notes': ''})
        meeting = Meeting.objects.get(group=group)
        Attendance.objects.create(meeting=meeting, member=member, status='present')

        for name, args in [
            ('member_statement', [member.pk]), ('group_report', [group.pk]), ('export_csv', [group.pk]),
        ]:
            r = self.client.get(reverse(name, args=args))
            self.assertEqual(r.status_code, 302, name)
            self.assertEqual(r['Location'], reverse('billing:upgrade'), name)

        self.go_pro()

        r = self.client.get(reverse('member_statement', args=[member.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Member Dues Statement')
        self.assertContains(r, '150.00')
        self.assertContains(r, 'GC-5566')
        self.assertContains(r, 'CASH-2')
        self.assertContains(r, 'juan@example.com')
        # 150 paid vs 100 regular dues → zero balance for the period, total paid 150.
        self.assertEqual(r.context['total_paid'], Decimal('150.00'))
        self.assertEqual(r.context['period_rows'], [{'period': 'December 2026', 'paid': Decimal('150.00'), 'balance': Decimal('0.00')}])

        r = self.client.get(reverse('group_report', args=[group.pk]), {'period': 'December 2026'})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Group Dues &amp; Attendance Report')
        self.assertContains(r, 'Juan Dela Cruz')
        self.assertContains(r, 'Assembly')
        self.assertContains(r, '150.00')
        self.assertEqual(r.context['collected'], Decimal('150.00'))
        self.assertEqual(r.context['outstanding'], Decimal('0.00'))
        self.assertEqual(r.context['paid_count'], 1)
        self.assertEqual(r.context['meetings'][0].present_count, 1)

        r = self.client.get(reverse('export_csv', args=[group.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r['Content-Type'], 'text/csv')
        self.assertIn('attachment; filename="duesdesk-barangay-youth-club-payments.csv"', r['Content-Disposition'])
        body = r.content.decode()
        self.assertIn('GC-5566', body)
        self.assertIn('Juan Dela Cruz', body)
        self.assertIn('treasurer', body)
        self.assertEqual(body.count('Juan Dela Cruz'), 2)
        self.assertEqual(payment.member_id, member.pk)

    def test_ownership_isolation(self):
        group = self.make_group()
        member = self.make_member(group, 'Juan')
        payment = self.make_payment(member, '100.00')
        meeting = Meeting.objects.create(group=group, title='Assembly', date=timezone.localdate())

        other = get_user_model().objects.create_user('stranger', 's@example.com', 'Str0ng-pass-2026')
        self.go_pro(other)
        self.client.force_login(other)

        self.assertEqual(self.client.get(reverse('group_detail', args=[group.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('group_edit', args=[group.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('group_delete', args=[group.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('member_create', args=[group.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('member_edit', args=[member.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('member_delete', args=[member.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('payment_delete', args=[payment.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('meeting_checkin', args=[meeting.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('member_statement', args=[member.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('group_report', args=[group.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('export_csv', args=[group.pk])).status_code, 404)
        self.assertTrue(Group.objects.filter(pk=group.pk).exists())
        self.assertEqual(self.client.get(reverse('home')).status_code, 200)
        self.assertNotContains(self.client.get(reverse('home')), 'Barangay Youth Club')

    def test_group_edit_delete_cascade(self):
        group = self.make_group()
        member = self.make_member(group, 'Juan')
        self.make_payment(member, '100.00')
        Meeting.objects.create(group=group, title='Assembly', date=timezone.localdate())
        r = self.client.post(reverse('group_edit', args=[group.pk]), {
            'name': 'Renamed Club', 'description': '', 'currency': 'USD', 'dues_amount': '25.00', 'cycle': 'annual',
        })
        self.assertEqual(r.status_code, 302)
        group.refresh_from_db()
        self.assertEqual((group.name, group.currency, group.dues_amount, group.cycle), ('Renamed Club', 'USD', Decimal('25.00'), 'annual'))
        r = self.client.post(reverse('group_delete', args=[group.pk]))
        self.assertEqual(r.status_code, 302)
        self.assertEqual((Group.objects.count(), Member.objects.count(), DuesPayment.objects.count(), Meeting.objects.count()), (0, 0, 0, 0))
        self.assertEqual(date.today().year > 2000, True)
