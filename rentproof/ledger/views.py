import csv
from datetime import date
from decimal import Decimal

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from billing.services import is_pro_user

from .forms import EvidenceForm, IssueForm, LeaseForm, PaymentForm
from .models import Evidence, Issue, Lease, Payment


def month_label(day=None):
    return (day or date.today()).strftime('%B %Y')


def _lease_limit():
    return int(getattr(settings, 'FREE_LEASE_LIMIT', 1))


def _payment_limit():
    return int(getattr(settings, 'FREE_PAYMENT_LIMIT', 6))


def _owned_lease(request, pk):
    return get_object_or_404(Lease, pk=pk, owner=request.user)


def _owned_payment(request, pk):
    return get_object_or_404(Payment.objects.select_related('lease'), pk=pk, lease__owner=request.user)


def _owned_evidence(request, pk):
    return get_object_or_404(Evidence, pk=pk, lease__owner=request.user)


def _owned_issue(request, pk):
    return get_object_or_404(Issue.objects.select_related('lease'), pk=pk, lease__owner=request.user)


def home(request):
    if not request.user.is_authenticated:
        return render(request, 'landing.html')
    pro = is_pro_user(request.user)
    leases = list(
        Lease.objects.filter(owner=request.user)
        .prefetch_related('payments', 'issues')
    )
    for lease in leases:
        lease.paid = lease.paid_total
        lease.count = lease.payment_count
        lease.issues_open = lease.open_issue_count

    total_paid = sum((l.paid for l in leases), Decimal('0.00'))
    active_count = sum(1 for l in leases if l.is_active)
    open_issues = sum(l.issues_open for l in leases)
    lease_limit = _lease_limit()
    return render(request, 'ledger/home.html', {
        'leases': leases,
        'total_paid': total_paid,
        'active_count': active_count,
        'open_issues': open_issues,
        'total_payments': sum(l.count for l in leases),
        'pro': pro,
        'lease_limit': lease_limit,
        'lease_limit_reached': (not pro) and len(leases) >= lease_limit,
    })


@login_required
def lease_create(request):
    pro = is_pro_user(request.user)
    if not pro and Lease.objects.filter(owner=request.user).count() >= _lease_limit():
        messages.warning(request, 'The Free plan includes 1 lease. Upgrade to Pro for unlimited leases and payments.')
        return redirect('billing:upgrade')
    form = LeaseForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        lease = form.save(commit=False)
        lease.owner = request.user
        lease.save()
        messages.success(request, f'"{lease.label}" was added. Start logging payments and evidence.')
        return redirect('lease_detail', pk=lease.pk)
    return render(request, 'ledger/lease_form.html', {
        'form': form, 'title': 'Add a lease', 'submit_label': 'Create lease', 'lease': None, 'pro': pro,
    })


@login_required
def lease_edit(request, pk):
    lease = _owned_lease(request, pk)
    form = LeaseForm(request.POST or None, instance=lease)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Lease details updated.')
        return redirect('lease_detail', pk=lease.pk)
    return render(request, 'ledger/lease_form.html', {
        'form': form, 'title': 'Edit lease', 'submit_label': 'Save changes', 'lease': lease,
        'pro': is_pro_user(request.user),
    })


@login_required
@require_POST
def lease_delete(request, pk):
    lease = _owned_lease(request, pk)
    label = lease.label
    lease.delete()
    messages.success(request, f'"{label}" and all its records were deleted.')
    return redirect('home')


@login_required
def lease_detail(request, pk):
    pro = is_pro_user(request.user)
    lease = _owned_lease(request, pk)
    payments = list(lease.payments.all())
    running = Decimal('0.00')
    for payment in payments:
        running += payment.amount
        payment.running_total = running
    evidence = list(lease.evidence.all())
    issues = list(lease.issues.all())
    payment_limit = _payment_limit()
    return render(request, 'ledger/lease_detail.html', {
        'lease': lease,
        'payments': payments,
        'paid_total': running,
        'evidence': evidence,
        'issues': issues,
        'open_issues': sum(1 for i in issues if i.status != 'resolved'),
        'pro': pro,
        'payment_limit': payment_limit,
        'payments_left': max(payment_limit - len(payments), 0),
        'payment_limit_reached': (not pro) and len(payments) >= payment_limit,
        'today': date.today(),
    })


@login_required
def payment_create(request, lease_pk):
    pro = is_pro_user(request.user)
    lease = _owned_lease(request, lease_pk)
    if not pro and lease.payments.count() >= _payment_limit():
        messages.warning(
            request,
            f'The Free plan includes {_payment_limit()} payments per lease. Upgrade to Pro to keep logging payments.',
        )
        return redirect('billing:upgrade')
    initial = {
        'period': request.GET.get('period') or month_label(),
        'paid_on': date.today(),
        'amount': lease.monthly_rent,
    }
    form = PaymentForm(request.POST or None, initial=initial)
    if request.method == 'POST' and form.is_valid():
        payment = form.save(commit=False)
        payment.lease = lease
        payment.save()
        messages.success(request, f'Payment of {payment.amount} for {payment.period} recorded as {payment.receipt_no}.')
        return redirect('lease_detail', pk=lease.pk)
    return render(request, 'ledger/payment_form.html', {
        'form': form, 'lease': lease, 'title': 'Record a payment', 'submit_label': 'Record payment', 'payment': None,
    })


@login_required
def payment_edit(request, pk):
    payment = _owned_payment(request, pk)
    form = PaymentForm(request.POST or None, instance=payment)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Payment updated.')
        return redirect('lease_detail', pk=payment.lease_id)
    return render(request, 'ledger/payment_form.html', {
        'form': form, 'lease': payment.lease, 'title': 'Edit payment', 'submit_label': 'Save changes', 'payment': payment,
    })


@login_required
@require_POST
def payment_delete(request, pk):
    payment = _owned_payment(request, pk)
    lease_pk = payment.lease_id
    payment.delete()
    messages.success(request, 'Payment deleted.')
    return redirect('lease_detail', pk=lease_pk)


@login_required
def receipt_print(request, pk):
    payment = _owned_payment(request, pk)
    return render(request, 'ledger/receipt_print.html', {'payment': payment, 'lease': payment.lease})


@login_required
def evidence_create(request, lease_pk):
    pro = is_pro_user(request.user)
    lease = _owned_lease(request, lease_pk)
    form = EvidenceForm(request.POST or None, request.FILES or None, can_upload_photo=pro)
    if request.method == 'POST' and form.is_valid():
        evidence = form.save(commit=False)
        evidence.lease = lease
        evidence.save()
        messages.success(request, 'Evidence saved to this lease.')
        return redirect(reverse('lease_detail', kwargs={'pk': lease.pk}) + '#evidence')
    return render(request, 'ledger/evidence_form.html', {
        'form': form, 'lease': lease, 'pro': pro, 'title': 'Add evidence',
    })


@login_required
@require_POST
def evidence_delete(request, pk):
    evidence = _owned_evidence(request, pk)
    lease_pk = evidence.lease_id
    evidence.delete()
    messages.success(request, 'Evidence deleted.')
    return redirect(reverse('lease_detail', kwargs={'pk': lease_pk}) + '#evidence')


@login_required
def issue_create(request, lease_pk):
    lease = _owned_lease(request, lease_pk)
    form = IssueForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        issue = form.save(commit=False)
        issue.lease = lease
        issue.status = 'open'
        issue.save()
        messages.success(request, 'Maintenance issue logged.')
        return redirect(reverse('lease_detail', kwargs={'pk': lease.pk}) + '#issues')
    return render(request, 'ledger/issue_form.html', {'form': form, 'lease': lease, 'title': 'Log a maintenance issue'})


@login_required
@require_POST
def issue_cycle_status(request, pk):
    issue = _owned_issue(request, pk)
    issue.status = issue.next_status
    issue.resolved_on = date.today() if issue.status == 'resolved' else None
    issue.save(update_fields=['status', 'resolved_on'])
    messages.success(request, f'"{issue.title}" is now: {issue.get_status_display()}.')
    return redirect(reverse('lease_detail', kwargs={'pk': issue.lease_id}) + '#issues')


@login_required
@require_POST
def issue_delete(request, pk):
    issue = _owned_issue(request, pk)
    lease_pk = issue.lease_id
    issue.delete()
    messages.success(request, 'Issue deleted.')
    return redirect(reverse('lease_detail', kwargs={'pk': lease_pk}) + '#issues')


@login_required
def proof_pack(request, pk):
    if not is_pro_user(request.user):
        messages.warning(request, 'The printable Proof Pack is a Pro feature. Upgrade to unlock it.')
        return redirect('billing:upgrade')
    lease = _owned_lease(request, pk)
    payments = list(lease.payments.all())
    running = Decimal('0.00')
    for payment in payments:
        running += payment.amount
        payment.running_total = running
    return render(request, 'ledger/proof_pack.html', {
        'lease': lease,
        'payments': payments,
        'paid_total': running,
        'evidence': list(lease.evidence.all()),
        'issues': list(lease.issues.all()),
        'generated_on': date.today(),
    })


@login_required
def export_csv(request, pk):
    if not is_pro_user(request.user):
        messages.warning(request, 'CSV export is a Pro feature. Upgrade to download your ledger.')
        return redirect('billing:upgrade')
    lease = _owned_lease(request, pk)
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="rentproof-ledger.csv"'
    writer = csv.writer(response)
    writer.writerow([
        'Receipt no', 'Period', 'Due date', 'Paid on', 'Amount', 'Method', 'Reference', 'Notes',
    ])
    for payment in lease.payments.all():
        writer.writerow([
            payment.receipt_no, payment.period, payment.due_date or '', payment.paid_on,
            payment.amount, payment.get_method_display(), payment.reference, payment.notes,
        ])
    return response
