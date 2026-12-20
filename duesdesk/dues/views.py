import csv
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal
from urllib.parse import quote

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.http import require_POST

from billing.services import is_pro_user

from .forms import GroupForm, MeetingForm, MemberForm, PaymentForm
from .models import Attendance, DuesPayment, Group, Meeting, Member

ZERO = Decimal('0.00')


def current_period():
    return timezone.localdate().strftime('%B %Y')


def _group_limit():
    return int(getattr(settings, 'FREE_GROUP_LIMIT', 1))


def _member_limit():
    return int(getattr(settings, 'FREE_MEMBER_LIMIT', 15))


def _period_sort_key(label):
    try:
        return (0, datetime.strptime(label, '%B %Y').date(), label.lower())
    except (ValueError, TypeError):
        return (1, date.min, (label or '').lower())


def _owned_group(request, pk):
    return get_object_or_404(Group, pk=pk, owner=request.user)


def _owned_member(request, pk):
    return get_object_or_404(Member.objects.select_related('group'), pk=pk, group__owner=request.user)


def _owned_payment(request, pk):
    return get_object_or_404(DuesPayment.objects.select_related('member__group'), pk=pk, member__group__owner=request.user)


def _owned_meeting(request, pk):
    return get_object_or_404(Meeting.objects.select_related('group'), pk=pk, group__owner=request.user)


def _detail_url(group_pk, period=None, anchor=''):
    url = reverse('group_detail', kwargs={'pk': group_pk})
    if period:
        url += '?period=' + quote(period, safe='')
    return url + anchor


def _period_summary(group, period, members, payments):
    """Attach per-member period figures and return group-level totals."""
    key = period.strip().lower()
    paid_by_member = defaultdict(lambda: Decimal('0.00'))
    period_payments = []
    for payment in payments:
        if payment.period.strip().lower() == key:
            paid_by_member[payment.member_id] += payment.amount
            period_payments.append(payment)

    for member in members:
        member.paid_in_period = paid_by_member.get(member.pk, ZERO).quantize(Decimal('0.01'))
        member.balance = max(group.dues_amount - member.paid_in_period, ZERO).quantize(Decimal('0.01'))
        if group.dues_amount <= 0:
            status = 'na'
        elif member.paid_in_period >= group.dues_amount:
            status = 'paid'
        elif member.paid_in_period > 0:
            status = 'partial'
        else:
            status = 'unpaid'
        member.period_status = status
        member.period_status_label = {
            'na': 'No dues set', 'paid': 'Paid', 'partial': 'Partial', 'unpaid': 'Unpaid',
        }[status]
        member.period_badge_class = {
            'na': 'badge-slate', 'paid': 'badge-green', 'partial': 'badge-amber', 'unpaid': 'badge-red',
        }[status]

    active = [m for m in members if m.is_active]
    expected = (group.dues_amount * len(active)).quantize(Decimal('0.01'))
    collected_active = sum((m.paid_in_period for m in active), ZERO).quantize(Decimal('0.01'))
    collected = sum((p.amount for p in period_payments), ZERO).quantize(Decimal('0.01'))
    outstanding = max(expected - collected_active, ZERO).quantize(Decimal('0.01'))
    rate = int(round(100 * collected_active / expected)) if expected > 0 else 0
    return {
        'period': period,
        'active_members': active,
        'inactive_members': [m for m in members if not m.is_active],
        'period_payments': sorted(period_payments, key=lambda p: (-p.paid_on.toordinal(), -p.pk)),
        'expected': expected,
        'collected_active': collected_active,
        'collected': collected,
        'outstanding': outstanding,
        'rate': rate,
        'rate_bar': min(max(rate, 0), 100),
        'paid_count': sum(1 for m in active if m.period_status == 'paid'),
        'partial_count': sum(1 for m in active if m.period_status == 'partial'),
        'unpaid_count': sum(1 for m in active if m.period_status == 'unpaid'),
        'active_count': len(active),
    }


def _meeting_stats(meetings, member_count):
    for meeting in meetings:
        rows = list(meeting.attendances.all())
        meeting.present_count = sum(1 for a in rows if a.status == 'present')
        meeting.absent_count = sum(1 for a in rows if a.status == 'absent')
        meeting.excused_count = sum(1 for a in rows if a.status == 'excused')
        meeting.marked_count = len(rows)
        meeting.unmarked_count = max(member_count - meeting.marked_count, 0)
        meeting.attendance_pct = int(round(100 * meeting.present_count / member_count)) if member_count else 0
    return meetings


def home(request):
    if not request.user.is_authenticated:
        return render(request, 'landing.html')
    pro = is_pro_user(request.user)
    groups = list(Group.objects.filter(owner=request.user))
    for group in groups:
        group.member_total = Member.objects.filter(group=group).count()
        group.active_total = Member.objects.filter(group=group, is_active=True).count()
        group.collected_total = (
            DuesPayment.objects.filter(member__group=group).aggregate(total=Sum('amount'))['total'] or ZERO
        )
        group.meeting_total = Meeting.objects.filter(group=group).count()
    limit = _group_limit()
    return render(request, 'dues/home.html', {
        'groups': groups,
        'pro': pro,
        'group_limit': limit,
        'group_limit_reached': (not pro) and len(groups) >= limit,
        'total_collected': sum((g.collected_total for g in groups), ZERO),
        'total_members': sum(g.active_total for g in groups),
    })


@login_required
def group_create(request):
    pro = is_pro_user(request.user)
    if not pro and Group.objects.filter(owner=request.user).count() >= _group_limit():
        messages.warning(
            request,
            f'The Free plan includes {_group_limit()} group. Upgrade to Pro for unlimited groups, members and attendance.',
        )
        return redirect('billing:upgrade')
    form = GroupForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        group = form.save(commit=False)
        group.owner = request.user
        group.save()
        messages.success(request, f'"{group.name}" was created. Add your members next.')
        return redirect('group_detail', pk=group.pk)
    return render(request, 'dues/group_form.html', {
        'form': form, 'title': 'Create a group', 'submit_label': 'Create group', 'group': None,
    })


@login_required
def group_edit(request, pk):
    group = _owned_group(request, pk)
    form = GroupForm(request.POST or None, instance=group)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Group settings updated.')
        return redirect('group_detail', pk=group.pk)
    return render(request, 'dues/group_form.html', {
        'form': form, 'title': f'Edit {group.name}', 'submit_label': 'Save changes', 'group': group,
    })


@login_required
@require_POST
def group_delete(request, pk):
    group = _owned_group(request, pk)
    name = group.name
    group.delete()
    messages.success(request, f'"{name}" and all its members, payments and meetings were deleted.')
    return redirect('home')


@login_required
def group_detail(request, pk):
    pro = is_pro_user(request.user)
    group = _owned_group(request, pk)
    members = list(group.members.all())
    payments = list(DuesPayment.objects.filter(member__group=group).select_related('member', 'recorded_by'))
    period = (request.GET.get('period') or '').strip() or current_period()
    summary = _period_summary(group, period, members, payments)
    periods = sorted({p.period for p in payments} | {current_period(), period}, key=_period_sort_key, reverse=True)
    meetings = _meeting_stats(list(group.meetings.prefetch_related('attendances').all()), summary['active_count'])

    member_limit = _member_limit()
    member_total = len(members)
    return render(request, 'dues/group_detail.html', {
        'group': group,
        'members_active': summary['active_members'],
        'members_inactive': summary['inactive_members'],
        'payments': summary['period_payments'],
        'meetings': meetings,
        'periods': periods,
        **{k: summary[k] for k in (
            'period', 'expected', 'collected_active', 'collected', 'outstanding', 'rate', 'rate_bar',
            'paid_count', 'partial_count', 'unpaid_count', 'active_count',
        )},
        'member_total': member_total,
        'pro': pro,
        'member_limit': member_limit,
        'member_limit_reached': (not pro) and member_total >= member_limit,
        'today': timezone.localdate(),
    })


# ---------------- Members ----------------

@login_required
def member_create(request, group_pk):
    group = _owned_group(request, group_pk)
    pro = is_pro_user(request.user)
    limit = _member_limit()
    if not pro and group.members.count() >= limit:
        messages.warning(
            request,
            f'The Free plan includes up to {limit} members per group. Upgrade to Pro to add more members.',
        )
        return redirect('billing:upgrade')
    form = MemberForm(request.POST or None, initial={'is_active': True, 'joined_on': timezone.localdate()})
    if request.method == 'POST' and form.is_valid():
        member = form.save(commit=False)
        member.group = group
        member.save()
        messages.success(request, f'{member.name} was added to {group.name}.')
        return redirect(_detail_url(group.pk, anchor='#members'))
    return render(request, 'dues/member_form.html', {
        'form': form, 'group': group, 'title': 'Add a member', 'submit_label': 'Add member', 'member': None,
    })


@login_required
def member_edit(request, pk):
    member = _owned_member(request, pk)
    form = MemberForm(request.POST or None, instance=member)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, f'{member.name} was updated.')
        return redirect(_detail_url(member.group_id, anchor='#members'))
    return render(request, 'dues/member_form.html', {
        'form': form, 'group': member.group, 'title': f'Edit {member.name}', 'submit_label': 'Save changes', 'member': member,
    })


@login_required
@require_POST
def member_delete(request, pk):
    member = _owned_member(request, pk)
    group_pk = member.group_id
    name = member.name
    member.delete()
    messages.success(request, f'{name} and their payment and attendance records were deleted.')
    return redirect(_detail_url(group_pk, anchor='#members'))


# ---------------- Payments ----------------

@login_required
def payment_create(request, group_pk, member_pk=None):
    group = _owned_group(request, group_pk)
    member = None
    if member_pk is not None:
        member = get_object_or_404(Member, pk=member_pk, group=group)
    initial = {
        'period': (request.GET.get('period') or '').strip() or current_period(),
        'paid_on': timezone.localdate(),
        'amount': group.dues_amount,
    }
    if member is not None:
        initial['member'] = member.pk
    elif request.GET.get('member'):
        initial['member'] = request.GET.get('member')
    form = PaymentForm(request.POST or None, group=group, initial=initial)
    if request.method == 'POST' and form.is_valid():
        payment = form.save(commit=False)
        payment.recorded_by = request.user
        payment.save()
        messages.success(
            request,
            f'Payment of {group.currency} {payment.amount:,.2f} for {payment.member.name} ({payment.period}) recorded.',
        )
        return redirect(_detail_url(group.pk, period=payment.period, anchor='#payments'))
    return render(request, 'dues/payment_form.html', {
        'form': form, 'group': group, 'member': member, 'title': 'Record a dues payment',
        'submit_label': 'Record payment', 'payment': None,
    })


@login_required
@require_POST
def payment_delete(request, pk):
    payment = _owned_payment(request, pk)
    group_pk, period = payment.member.group_id, payment.period
    payment.delete()
    messages.success(request, 'Payment deleted.')
    return redirect(_detail_url(group_pk, period=period, anchor='#payments'))


# ---------------- Meetings & attendance ----------------

@login_required
def meeting_create(request, group_pk):
    group = _owned_group(request, group_pk)
    form = MeetingForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        meeting = form.save(commit=False)
        meeting.group = group
        meeting.save()
        messages.success(request, f'Meeting "{meeting.title}" was added.')
        return redirect(_detail_url(group.pk, anchor='#meetings'))
    return render(request, 'dues/meeting_form.html', {
        'form': form, 'group': group, 'title': 'Add a meeting', 'submit_label': 'Add meeting',
    })


@login_required
@require_POST
def meeting_delete(request, pk):
    meeting = _owned_meeting(request, pk)
    group_pk = meeting.group_id
    title = meeting.title
    meeting.delete()
    messages.success(request, f'Meeting "{title}" and its attendance were deleted.')
    return redirect(_detail_url(group_pk, anchor='#meetings'))


@login_required
def meeting_checkin(request, pk):
    meeting = _owned_meeting(request, pk)
    if not is_pro_user(request.user):
        messages.warning(request, 'Meeting attendance check-in is a Pro feature. Upgrade to Pro to track who showed up.')
        return redirect('billing:upgrade')
    group = meeting.group
    members = list(group.members.all())
    if request.method == 'POST':
        for member in members:
            status = (request.POST.get(f'status_{member.pk}') or '').strip()
            if status in ('present', 'absent', 'excused'):
                Attendance.objects.update_or_create(
                    meeting=meeting, member=member, defaults={'status': status},
                )
            else:
                Attendance.objects.filter(meeting=meeting, member=member).delete()
        messages.success(request, 'Attendance saved.')
        return redirect('meeting_checkin', pk=meeting.pk)

    existing = {a.member_id: a for a in meeting.attendances.all()}
    for member in members:
        attendance = existing.get(member.pk)
        member.attendance_status = attendance.status if attendance else ''
    present = sum(1 for m in members if m.attendance_status == 'present')
    absent = sum(1 for m in members if m.attendance_status == 'absent')
    excused = sum(1 for m in members if m.attendance_status == 'excused')
    return render(request, 'dues/meeting_checkin.html', {
        'meeting': meeting,
        'group': group,
        'members': members,
        'present_count': present,
        'absent_count': absent,
        'excused_count': excused,
        'marked_count': present + absent + excused,
        'unmarked_count': len(members) - (present + absent + excused),
    })


# ---------------- Printable statements & reports ----------------

@login_required
def member_statement(request, pk):
    if not is_pro_user(request.user):
        messages.warning(request, 'Printable member statements are a Pro feature. Upgrade to unlock them.')
        return redirect('billing:upgrade')
    member = _owned_member(request, pk)
    group = member.group
    payments = list(member.payments.select_related('recorded_by').all())
    total_paid = sum((p.amount for p in payments), ZERO).quantize(Decimal('0.01'))
    by_period = defaultdict(lambda: Decimal('0.00'))
    for payment in payments:
        by_period[payment.period] += payment.amount
    period_rows = [
        {'period': period, 'paid': amount.quantize(Decimal('0.01')),
         'balance': max(group.dues_amount - amount, ZERO).quantize(Decimal('0.01'))}
        for period, amount in sorted(by_period.items(), key=lambda kv: _period_sort_key(kv[0]), reverse=True)
    ]
    return render(request, 'dues/member_statement.html', {
        'member': member,
        'group': group,
        'payments': payments,
        'period_rows': period_rows,
        'total_paid': total_paid,
        'generated_on': timezone.localdate(),
        'pro': True,
    })


@login_required
def group_report(request, pk):
    if not is_pro_user(request.user):
        messages.warning(request, 'The printable group dues report is a Pro feature. Upgrade to unlock it.')
        return redirect('billing:upgrade')
    group = _owned_group(request, pk)
    members = list(group.members.all())
    payments = list(DuesPayment.objects.filter(member__group=group).select_related('member', 'recorded_by'))
    period = (request.GET.get('period') or '').strip() or current_period()
    summary = _period_summary(group, period, members, payments)
    periods = sorted({p.period for p in payments} | {current_period(), period}, key=_period_sort_key, reverse=True)
    meetings = _meeting_stats(list(group.meetings.prefetch_related('attendances').all()), summary['active_count'])
    return render(request, 'dues/group_report.html', {
        'group': group,
        **{k: summary[k] for k in (
            'period', 'period_payments', 'expected', 'collected_active', 'collected', 'outstanding',
            'rate', 'rate_bar', 'paid_count', 'partial_count', 'unpaid_count', 'active_count',
        )},
        'members_active': summary['active_members'],
        'members_inactive': summary['inactive_members'],
        'meetings': meetings,
        'periods': periods,
        'generated_on': timezone.localdate(),
    })


@login_required
def export_csv(request, pk):
    if not is_pro_user(request.user):
        messages.warning(request, 'CSV export is a Pro feature. Upgrade to download your full dues record.')
        return redirect('billing:upgrade')
    group = _owned_group(request, pk)
    filename = f'duesdesk-{slugify(group.name) or "group"}-payments.csv'
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    writer = csv.writer(response)
    writer.writerow(['Receipt no', 'Member', 'Email', 'Period', 'Amount', 'Currency', 'Paid on', 'Method', 'Reference', 'Recorded by', 'Notes'])
    payments = (
        DuesPayment.objects.filter(member__group=group)
        .select_related('member', 'recorded_by')
        .order_by('member__name', 'paid_on', 'id')
    )
    for payment in payments:
        writer.writerow([
            payment.receipt_no, payment.member.name, payment.member.email, payment.period, payment.amount,
            group.currency, payment.paid_on, payment.get_method_display(), payment.reference,
            payment.recorded_by.username if payment.recorded_by else '', payment.notes,
        ])
    return response
