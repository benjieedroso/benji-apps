import json
from datetime import date

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from billing.services import is_pro_user
from localai.client import stream_response
from vault.models import Item

SYSTEM_PROMPT = (
    'You are a helpful assistant inside WarrantyVault, a personal receipt, warranty and '
    'return-window tracker. Answer only from the item list the user provides. If the list '
    'does not contain the answer, say that you do not have that information. '
    'Compare dates carefully: the warranty that expires first is the one with the earliest '
    'warranty end date. Be brief (under 100 words), use plain text, and never invent dates, '
    'prices or stores.'
)


def _error(message, status=400):
    return JsonResponse({'ok': False, 'error': message}, status=status)


def _payload(request):
    try:
        data = json.loads(request.body.decode('utf-8') or '{}')
    except (ValueError, UnicodeDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _item_line(item):
    parts = [item.name]
    if item.brand:
        parts.append(item.brand)
    if item.store:
        parts.append(f'from {item.store}')
    parts.append(f'bought {item.purchase_date:%Y-%m-%d}')
    if item.price is not None:
        parts.append(f'price {item.price}')
    if item.warranty_end:
        parts.append(f'warranty ends {item.warranty_end:%Y-%m-%d} ({item.days_left} days)')
    else:
        parts.append('no warranty tracked')
    if item.return_by:
        parts.append(f'return by {item.return_by:%Y-%m-%d} ({item.return_days_left} days)')
    if item.receipt_note:
        parts.append(f'receipt: {item.receipt_note}')
    if item.claim_contact:
        parts.append(f'claim contact: {item.claim_contact}')
    return '- ' + ', '.join(parts)


@login_required
@require_POST
def ask(request):
    if not is_pro_user(request.user):
        return _error('The offline AI assistant is part of Pro. Upgrade to unlock it.', 403)

    data = _payload(request)
    question = str(data.get('input') or '').strip()[:600]
    if not question:
        return _error('Type a question about your items first.')

    items = list(Item.objects.filter(owner=request.user).order_by('-purchase_date', '-id')[:40])
    if not items:
        return _error('Add at least one item to your vault first.')
    # Soonest-expiring warranty first; items without a warranty go last. Small local
    # models answer date questions far more reliably when the list is already ordered.
    items.sort(key=lambda item: (item.warranty_end is None, item.warranty_end or date.max, item.name))

    lines = '\n'.join(_item_line(item) for item in items)
    user_prompt = (
        f'Today is {date.today():%Y-%m-%d}.\n\n'
        f'MY ITEMS (soonest-expiring warranty first):\n{lines}\n\nQUESTION: {question}'
    )
    return stream_response(SYSTEM_PROMPT, user_prompt, max_tokens=160, temperature=0.1)
