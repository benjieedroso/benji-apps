import json
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST

from billing.services import is_pro_user
from dues.models import DuesPayment, Group, Member
from dues.views import _meeting_stats, _period_summary, current_period
from localai.client import stream_response

ZERO = Decimal('0.00')

REMINDER_PROMPT = (
    'You write short, friendly payment reminders for a club treasurer. Use only the facts '
    'provided. Be warm, never shaming. Plain text, no markdown, under 80 words, ready to paste '
    'into Messenger or SMS. Include the amount due, the dues period and the group name. '
    'Amounts use the currency shown in the facts.'
)

SUMMARY_PROMPT = (
    'You write concise treasurer updates for a club, church or team. Use only the numbers and '
    'facts provided; never invent figures. Plain text with short lines, no markdown tables, '
    'under 110 words, no markdown or asterisks. Mention collection progress, who still owes, '
    'and recent attendance.'
)


def _error(message, status=400):
    return JsonResponse({'ok': False, 'error': message}, status=status)


def _payload(request):
    try:
        data = json.loads(request.body.decode('utf-8') or '{}')
    except (ValueError, UnicodeDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _money(group, value):
    return f'{group.currency} {value:,.2f}'


@login_required
@require_POST
def reminder(request):
    if not is_pro_user(request.user):
        return _error('AI reminders are part of Pro. Upgrade to unlock them.', 403)

    data = _payload(request)
    try:
        member_id = int(data.get('object_id'))
    except (TypeError, ValueError):
        return _error('Choose a member first.')
    member = get_object_or_404(Member.objects.select_related('group'), pk=member_id, group__owner=request.user)
    group = member.group

    period = (data.get('period') or '').strip()[:40] or current_period()
    payments = list(DuesPayment.objects.filter(member=member, period__iexact=period))
    paid = sum((p.amount for p in payments), ZERO)
    balance = max(group.dues_amount - paid, ZERO)
    extra = str(data.get('input') or '').strip()[:400]

    facts = [
        f'Group: {group.name}',
        f'Member: {member.name}',
        f'Dues period: {period}',
        f'Regular dues: {_money(group, group.dues_amount)} ({group.get_cycle_display().lower()})',
        f'Paid for this period: {_money(group, paid)}',
        f'Balance: {_money(group, balance)}',
    ]
    if member.notes:
        facts.append(f'Member notes: {member.notes[:200]}')
    request_line = extra or 'Write a reminder asking for the remaining balance for this period.'
    user_prompt = 'FACTS:\n' + '\n'.join(facts) + f'\n\nTREASURER REQUEST: {request_line}\n\nWrite the reminder now.'
    return stream_response(REMINDER_PROMPT, user_prompt, max_tokens=180, temperature=0.4)


@login_required
@require_POST
def summary(request):
    if not is_pro_user(request.user):
        return _error('AI group summaries are part of Pro. Upgrade to unlock them.', 403)

    data = _payload(request)
    try:
        group_id = int(data.get('object_id'))
    except (TypeError, ValueError):
        return _error('Choose a group first.')
    group = get_object_or_404(Group, pk=group_id, owner=request.user)

    period = (data.get('period') or '').strip()[:40] or current_period()
    members = list(group.members.all())
    payments = list(DuesPayment.objects.filter(member__group=group).select_related('member'))
    info = _period_summary(group, period, members, payments)
    active = info['active_members']
    owing = sorted([m for m in active if m.balance > 0], key=lambda m: m.balance, reverse=True)[:5]
    owing_lines = [
        f'- {m.name}: {_money(group, m.balance)} outstanding (paid {_money(group, m.paid_in_period)})'
        for m in owing
    ] or ['- nobody owes anything this period']

    meetings = _meeting_stats(list(group.meetings.all()[:3]), info['active_count'])
    meeting_lines = [
        f'- {meeting.date:%Y-%m-%d} {meeting.title}: {meeting.present_count} present, '
        f'{meeting.absent_count} absent, {meeting.excused_count} excused'
        for meeting in meetings
    ] or ['- no meetings recorded']

    facts = [
        f'Group: {group.name}',
        f'Period: {period}',
        f'Active members: {info["active_count"]}',
        f'Expected dues: {_money(group, info["expected"])}',
        f'Collected from active members: {_money(group, info["collected_active"])}',
        f'Collected this period in total: {_money(group, info["collected"])}',
        f'Outstanding: {_money(group, info["outstanding"])}',
        f'Paid in full: {info["paid_count"]}, partial: {info["partial_count"]}, unpaid: {info["unpaid_count"]}',
        'Members still owing:',
    ]
    facts.extend(owing_lines)
    facts.append('Recent meeting attendance:')
    facts.extend(meeting_lines)

    extra = str(data.get('input') or '').strip()[:400]
    request_line = extra or 'Write a treasurer status update I can post in the group chat.'
    user_prompt = 'FACTS:\n' + '\n'.join(facts) + f'\n\nTREASURER REQUEST: {request_line}\n\nWrite the update now.'
    return stream_response(SUMMARY_PROMPT, user_prompt, max_tokens=200, temperature=0.2)
