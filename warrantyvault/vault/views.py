import csv
from datetime import date
from decimal import Decimal

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from billing.services import is_pro_user

from .forms import ItemForm
from .models import Item


def _limit():
    return int(getattr(settings, 'FREE_ITEM_LIMIT', 8))


def _owned_item(request, pk):
    return get_object_or_404(Item, pk=pk, owner=request.user)


def home(request):
    if not request.user.is_authenticated:
        return render(request, 'landing.html')
    pro = is_pro_user(request.user)
    limit = _limit()
    items = list(Item.objects.filter(owner=request.user))

    active = [i for i in items if i.warranty_status in ('active', 'expiring')]
    expiring = [i for i in items if i.warranty_status == 'expiring']
    expired = [i for i in items if i.warranty_status == 'expired']
    returns = [i for i in items if i.return_status in ('open', 'closing')]
    protected_value = sum((i.price for i in active if i.price), Decimal('0'))

    upcoming = sorted((i for i in items if i.warranty_status in ('active', 'expiring') and i.warranty_months),
                      key=lambda i: i.warranty_end)[:4]
    closing_returns = sorted(returns, key=lambda i: i.return_by)[:4]

    filter_key = request.GET.get('filter', 'all')
    q = request.GET.get('q', '').strip()
    filtered = items
    if filter_key == 'active':
        filtered = active
    elif filter_key == 'expiring':
        filtered = expiring
    elif filter_key == 'expired':
        filtered = expired
    elif filter_key == 'returns':
        filtered = returns
    elif filter_key == 'none':
        filtered = [i for i in items if i.warranty_status == 'none']
    if q:
        needle = q.lower()
        filtered = [
            i for i in filtered
            if needle in ' '.join([i.name, i.brand, i.model_number, i.serial_number, i.store]).lower()
        ]
    filtered = sorted(filtered, key=lambda i: (i.warranty_end is None, i.warranty_end or date.max, i.name.lower()))

    filters = [
        ('all', 'All', len(items)),
        ('active', 'Active', len(active)),
        ('expiring', 'Expiring soon', len(expiring)),
        ('expired', 'Expired', len(expired)),
        ('returns', 'Return windows', len(returns)),
        ('none', 'No warranty', len(items) - len(active) - len(expired)),
    ]
    return render(request, 'vault/dashboard.html', {
        'items': filtered,
        'total_count': len(items),
        'active_count': len(active),
        'expiring_count': len(expiring),
        'expired_count': len(expired),
        'returns_count': len(returns),
        'protected_value': protected_value,
        'upcoming': upcoming,
        'closing_returns': closing_returns,
        'filters': filters,
        'filter_key': filter_key,
        'q': q,
        'pro': pro,
        'limit': limit,
        'at_limit': (not pro) and len(items) >= limit,
        'remaining': max(limit - len(items), 0),
    })


@login_required
def item_create(request):
    pro = is_pro_user(request.user)
    limit = _limit()
    if not pro and Item.objects.filter(owner=request.user).count() >= limit:
        messages.warning(
            request,
            f'You have reached the Free plan limit of {limit} items. Upgrade to Pro for unlimited items.',
        )
        return redirect('billing:upgrade')
    form = ItemForm(request.POST or None, request.FILES or None, can_upload_receipt=pro)
    if request.method == 'POST' and form.is_valid():
        item = form.save(commit=False)
        item.owner = request.user
        item.save()
        messages.success(request, f'"{item.name}" was added to your vault.')
        return redirect('item_detail', pk=item.pk)
    return render(request, 'vault/item_form.html', {
        'form': form, 'title': 'Add an item', 'submit_label': 'Add to vault', 'pro': pro, 'item': None,
    })


@login_required
def item_edit(request, pk):
    item = _owned_item(request, pk)
    pro = is_pro_user(request.user)
    form = ItemForm(request.POST or None, request.FILES or None, instance=item, can_upload_receipt=pro)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, f'"{item.name}" was updated.')
        return redirect('item_detail', pk=item.pk)
    return render(request, 'vault/item_form.html', {
        'form': form, 'title': 'Edit item', 'submit_label': 'Save changes', 'pro': pro, 'item': item,
    })


@login_required
def item_detail(request, pk):
    item = _owned_item(request, pk)
    return render(request, 'vault/item_detail.html', {'item': item, 'pro': is_pro_user(request.user)})


@login_required
@require_POST
def item_delete(request, pk):
    item = _owned_item(request, pk)
    name = item.name
    item.delete()
    messages.success(request, f'"{name}" was removed from your vault.')
    return redirect('home')


@login_required
def export_csv(request):
    if not is_pro_user(request.user):
        messages.warning(request, 'CSV export is a Pro feature. Upgrade to download your whole vault.')
        return redirect('billing:upgrade')
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="warrantyvault-export.csv"'
    writer = csv.writer(response)
    writer.writerow([
        'Name', 'Category', 'Brand', 'Model', 'Serial', 'Store', 'Price', 'Purchased',
        'Warranty months', 'Warranty ends', 'Return window (days)', 'Return by',
        'Receipt reference', 'Claim contact', 'Notes',
    ])
    for item in Item.objects.filter(owner=request.user):
        writer.writerow([
            item.name, item.get_category_display(), item.brand, item.model_number, item.serial_number,
            item.store, item.price if item.price is not None else '', item.purchase_date,
            item.warranty_months, item.warranty_end or '', item.return_window_days, item.return_by or '',
            item.receipt_note, item.claim_contact, item.notes.replace('\n', ' '),
        ])
    return response
