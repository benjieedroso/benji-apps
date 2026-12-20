import json
from datetime import date

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST

from billing.services import is_pro_user
from ledger.models import Lease
from localai.client import stream_response

SYSTEM_PROMPT = (
    'You write short, polite but firm messages from a tenant to their landlord. Use only the '
    'facts provided; never invent dates, amounts or promises. Plain text, no markdown, no '
    'subject line. Under 120 words. Do not give legal advice. Amounts are in the local currency '
    'exactly as written in the facts.'
)


def _error(message, status=400):
    return JsonResponse({'ok': False, 'error': message}, status=status)


def _payload(request):
    try:
        data = json.loads(request.body.decode('utf-8') or '{}')
    except (ValueError, UnicodeDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _facts(lease, tenant_name):
    lines = [
        f'Tenant: {tenant_name}',
        f'Property: {lease.label}' + (f' - {lease.address}' if lease.address else ''),
        f'Landlord: {lease.landlord_name or "not recorded"}',
        f'Monthly rent: {lease.monthly_rent}',
        f'Deposit: {lease.deposit_amount}',
        f'Move-in date: {lease.move_in_date:%Y-%m-%d}',
        f'Payments logged: {lease.payment_count} totalling {lease.paid_total}',
    ]
    if lease.move_out_date:
        lines.append(f'Move-out date: {lease.move_out_date:%Y-%m-%d}')
    if lease.notes:
        lines.append(f'Lease notes: {lease.notes[:400]}')
    open_issues = [issue for issue in lease.issues.all() if issue.status != 'resolved'][:5]
    if open_issues:
        lines.append('Open maintenance issues:')
        for issue in open_issues:
            detail = f'- {issue.title} (reported {issue.reported_on:%Y-%m-%d}, status {issue.get_status_display()})'
            if issue.description:
                detail += f': {issue.description[:250]}'
            lines.append(detail)
    else:
        lines.append('Open maintenance issues: none recorded')
    recent_evidence = list(lease.evidence.all()[:3])
    if recent_evidence:
        lines.append('Recent evidence on file: ' + '; '.join(
            f'{e.title} ({e.get_kind_display()}, {e.taken_on:%Y-%m-%d})' for e in recent_evidence
        ))
    return '\n'.join(lines)


@login_required
@require_POST
def draft(request):
    if not is_pro_user(request.user):
        return _error('AI message drafting is part of Pro. Upgrade to unlock it.', 403)

    data = _payload(request)
    try:
        lease_id = int(data.get('object_id'))
    except (TypeError, ValueError):
        return _error('Choose a lease first.')
    lease = get_object_or_404(Lease, pk=lease_id, owner=request.user)

    extra = str(data.get('input') or '').strip()[:600]
    tenant_name = request.user.get_full_name() or request.user.get_username()
    focus = extra or 'Ask the landlord to fix the open issues and confirm a date when the repair will happen.'
    user_prompt = (
        f'Today is {date.today():%Y-%m-%d}.\n\nFACTS:\n{_facts(lease, tenant_name)}\n\n'
        f'WHAT THE TENANT WANTS TO SAY: {focus}\n\n'
        'Write the message now. Start with a greeting and end with the tenant\'s name.'
    )
    return stream_response(SYSTEM_PROMPT, user_prompt, max_tokens=200, temperature=0.3)
