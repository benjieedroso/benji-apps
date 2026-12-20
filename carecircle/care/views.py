from datetime import date

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from billing.services import is_pro_user

from .forms import AppointmentForm, CareNoteForm, MedicationForm, RecipientForm
from .models import Appointment, CareNote, DoseLog, Medication, Membership, Recipient


def _recipient_limit():
    return int(getattr(settings, 'FREE_RECIPIENT_LIMIT', 1))


def _med_limit():
    return int(getattr(settings, 'FREE_MED_LIMIT', 3))


def _get_recipient(request, pk):
    """Any circle member (owner or invited caregiver) may access the circle."""
    recipient = get_object_or_404(
        Recipient.objects.prefetch_related('memberships__user', 'medications', 'appointments', 'care_notes'),
        pk=pk,
    )
    if not recipient.can_access(request.user):
        raise Http404('Care circle not found')
    return recipient


def _get_owned(request, pk):
    return get_object_or_404(Recipient, pk=pk, owner=request.user)


def _get_med(request, pk):
    med = get_object_or_404(Medication.objects.select_related('recipient'), pk=pk)
    if not med.recipient.can_access(request.user):
        raise Http404('Medication not found')
    return med


def _get_appointment(request, pk):
    appt = get_object_or_404(Appointment.objects.select_related('recipient'), pk=pk)
    if not appt.recipient.can_access(request.user):
        raise Http404('Appointment not found')
    return appt


def _detail_url(recipient_pk, anchor=''):
    return reverse('recipient_detail', kwargs={'pk': recipient_pk}) + anchor


def home(request):
    if not request.user.is_authenticated:
        return render(request, 'landing.html')
    user = request.user
    pro = is_pro_user(user)
    recipients = list(
        Recipient.objects.filter(Q(owner=user) | Q(memberships__user=user))
        .distinct()
        .prefetch_related('memberships__user', 'medications', 'appointments')
    )
    today = timezone.localdate()
    now = timezone.now()
    for recipient in recipients:
        meds = [m for m in recipient.medications.all() if m.is_active]
        logs = {
            log.medication_id: log
            for log in DoseLog.objects.filter(medication__recipient=recipient, date=today)
        }
        recipient.today_total = len(meds)
        recipient.today_done = sum(1 for m in meds if m.pk in logs)
        recipient.today_given = sum(1 for m in meds if m.pk in logs and logs[m.pk].given)
        recipient.today_pct = int(round(100 * recipient.today_done / len(meds))) if meds else 0
        recipient.active_med_count = len(meds)
        upcoming = [a for a in recipient.appointments.all() if not a.completed and a.starts_at >= now]
        recipient.next_appointment = min(upcoming, key=lambda a: a.starts_at) if upcoming else None
        recipient.member_total = len(recipient.memberships.all())
        recipient.user_is_owner = recipient.owner_id == user.pk

    owned_count = Recipient.objects.filter(owner=user).count()
    limit = _recipient_limit()
    return render(request, 'care/home.html', {
        'recipients': recipients,
        'pro': pro,
        'limit': limit,
        'owned_count': owned_count,
        'at_limit': (not pro) and owned_count >= limit,
        'today': today,
    })


@login_required
def recipient_create(request):
    pro = is_pro_user(request.user)
    limit = _recipient_limit()
    if not pro and Recipient.objects.filter(owner=request.user).count() >= limit:
        messages.warning(request, 'The Free plan includes 1 care recipient. Upgrade to Family Pro to care for more people.')
        return redirect('billing:upgrade')
    form = RecipientForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        recipient = form.save(commit=False)
        recipient.owner = request.user
        recipient.save()
        Membership.objects.create(recipient=recipient, user=request.user, role='owner')
        messages.success(request, f'{recipient.name} was added to your care circles.')
        return redirect('recipient_detail', pk=recipient.pk)
    return render(request, 'care/recipient_form.html', {
        'form': form, 'title': 'Add a care recipient', 'submit_label': 'Create care circle', 'recipient': None,
    })


@login_required
def recipient_edit(request, pk):
    recipient = _get_owned(request, pk)
    form = RecipientForm(request.POST or None, instance=recipient)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Care profile updated.')
        return redirect('recipient_detail', pk=recipient.pk)
    return render(request, 'care/recipient_form.html', {
        'form': form, 'title': f'Edit {recipient.name}', 'submit_label': 'Save changes', 'recipient': recipient,
    })


@login_required
@require_POST
def recipient_delete(request, pk):
    recipient = _get_owned(request, pk)
    name = recipient.name
    recipient.delete()
    messages.success(request, f'{name} and all related care records were deleted.')
    return redirect('home')


@login_required
@require_POST
def invite_join(request):
    code = (request.POST.get('code') or '').strip().upper()
    if not code:
        messages.error(request, 'Enter an invite code to join a care circle.')
        return redirect('home')
    recipient = Recipient.objects.filter(invite_code=code).first()
    if recipient is None:
        messages.error(request, 'That invite code is not valid. Ask the circle owner for a fresh code.')
        return redirect('home')
    if recipient.owner_id == request.user.pk:
        messages.info(request, f'You already own the circle for {recipient.name}.')
        return redirect('recipient_detail', pk=recipient.pk)
    membership, created = Membership.objects.get_or_create(
        recipient=recipient, user=request.user, defaults={'role': 'member'},
    )
    if created:
        messages.success(request, f'You joined the care circle for {recipient.name}.')
    else:
        messages.info(request, f'You are already a member of the circle for {recipient.name}.')
    return redirect('recipient_detail', pk=recipient.pk)


@login_required
@require_POST
def regenerate_code(request, pk):
    recipient = _get_owned(request, pk)
    if not is_pro_user(request.user):
        messages.warning(request, 'Inviting family members is a Family Pro feature. Upgrade to share this circle.')
        return redirect('billing:upgrade')
    code = recipient.rotate_invite_code()
    messages.success(request, f'New invite code generated: {code}. Previous codes no longer work.')
    return redirect(_detail_url(recipient.pk, '#circle'))


@login_required
@require_POST
def member_remove(request, pk):
    membership = get_object_or_404(Membership.objects.select_related('recipient'), pk=pk)
    if membership.recipient.owner_id != request.user.pk:
        raise Http404('Not allowed')
    if membership.role == 'owner' or membership.user_id == membership.recipient.owner_id:
        messages.error(request, 'The circle owner cannot be removed.')
        return redirect(_detail_url(membership.recipient_id, '#circle'))
    recipient_pk = membership.recipient_id
    username = membership.user.username
    membership.delete()
    messages.success(request, f'{username} was removed from this circle.')
    return redirect(_detail_url(recipient_pk, '#circle'))


@login_required
def recipient_detail(request, pk):
    user = request.user
    pro = is_pro_user(user)
    recipient = _get_recipient(request, pk)
    today = timezone.localdate()
    now = timezone.now()

    meds = list(recipient.medications.all())
    active_meds = [m for m in meds if m.is_active]
    inactive_meds = [m for m in meds if not m.is_active]
    logs = {
        log.medication_id: log
        for log in DoseLog.objects.filter(medication__recipient=recipient, date=today).select_related('recorded_by')
    }
    for med in active_meds:
        med.today_log = logs.get(med.pk)
        med.today_state = 'pending' if med.today_log is None else ('given' if med.today_log.given else 'skipped')
    given_today = sum(1 for m in active_meds if m.today_state == 'given')
    done_today = sum(1 for m in active_meds if m.today_state != 'pending')

    appointments = list(recipient.appointments.all())
    upcoming = [a for a in appointments if a.is_upcoming]
    past = sorted([a for a in appointments if not a.is_upcoming], key=lambda a: a.starts_at, reverse=True)[:8]

    notes = list(recipient.care_notes.select_related('author').all()[:25])
    memberships = list(recipient.memberships.select_related('user'))
    is_owner = recipient.owner_id == user.pk
    med_limit = _med_limit()
    med_limit_reached = (not pro) and len(active_meds) >= med_limit

    return render(request, 'care/recipient_detail.html', {
        'recipient': recipient,
        'active_meds': active_meds,
        'inactive_meds': inactive_meds,
        'given_today': given_today,
        'done_today': done_today,
        'today_pct': int(round(100 * given_today / len(active_meds))) if active_meds else 0,
        'upcoming': upcoming,
        'past_appointments': past,
        'notes': notes,
        'note_form': CareNoteForm(),
        'memberships': memberships,
        'is_owner': is_owner,
        'pro': pro,
        'can_invite': pro and is_owner,
        'med_limit': med_limit,
        'med_limit_reached': med_limit_reached,
        'today': today,
    })


# ---------------- Doses ----------------

@login_required
@require_POST
def dose_mark(request, med_pk):
    med = _get_med(request, med_pk)
    action = request.POST.get('action', 'given')
    today = timezone.localdate()
    if action == 'given':
        DoseLog.objects.update_or_create(
            medication=med, date=today,
            defaults={'given': True, 'recorded_by': request.user, 'note': ''},
        )
        messages.success(request, f'{med.name}: marked as given today.')
    elif action == 'skip':
        DoseLog.objects.update_or_create(
            medication=med, date=today,
            defaults={'given': False, 'recorded_by': request.user, 'note': 'Skipped / held'},
        )
        messages.warning(request, f'{med.name}: marked as skipped today.')
    elif action == 'clear':
        DoseLog.objects.filter(medication=med, date=today).delete()
        messages.info(request, f'{med.name}: today\'s check-off was cleared.')
    return redirect(_detail_url(med.recipient_id, f'#med-{med.pk}'))


# ---------------- Medications ----------------

@login_required
def med_create(request, recipient_pk):
    recipient = _get_recipient(request, recipient_pk)
    pro = is_pro_user(request.user)
    if not pro and len(recipient.active_medications) >= _med_limit():
        messages.warning(
            request,
            f'The Free plan tracks up to {_med_limit()} active medications per person. Upgrade to Family Pro for unlimited medications.',
        )
        return redirect('billing:upgrade')
    form = MedicationForm(request.POST or None, initial={'is_active': True})
    if request.method == 'POST' and form.is_valid():
        med = form.save(commit=False)
        med.recipient = recipient
        med.save()
        messages.success(request, f'{med.name} was added to {recipient.name}\'s medications.')
        return redirect(_detail_url(recipient.pk, '#medications'))
    return render(request, 'care/med_form.html', {
        'form': form, 'recipient': recipient, 'title': 'Add a medication', 'submit_label': 'Add medication', 'med': None,
    })


@login_required
def med_edit(request, med_pk):
    med = _get_med(request, med_pk)
    form = MedicationForm(request.POST or None, instance=med)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, f'{med.name} was updated.')
        return redirect(_detail_url(med.recipient_id, '#medications'))
    return render(request, 'care/med_form.html', {
        'form': form, 'recipient': med.recipient, 'title': f'Edit {med.name}', 'submit_label': 'Save changes', 'med': med,
    })


@login_required
@require_POST
def med_delete(request, med_pk):
    med = _get_med(request, med_pk)
    recipient_pk = med.recipient_id
    name = med.name
    med.delete()
    messages.success(request, f'{name} and its dose history were deleted.')
    return redirect(_detail_url(recipient_pk, '#medications'))


# ---------------- Appointments ----------------

@login_required
def appointment_create(request, recipient_pk):
    recipient = _get_recipient(request, recipient_pk)
    form = AppointmentForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        appt = form.save(commit=False)
        appt.recipient = recipient
        appt.save()
        messages.success(request, f'Appointment "{appt.title}" was scheduled.')
        return redirect(_detail_url(recipient.pk, '#appointments'))
    return render(request, 'care/appointment_form.html', {
        'form': form, 'recipient': recipient, 'title': 'Schedule an appointment', 'submit_label': 'Save appointment', 'appt': None,
    })


@login_required
def appointment_edit(request, appt_pk):
    appt = _get_appointment(request, appt_pk)
    form = AppointmentForm(request.POST or None, instance=appt)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, f'Appointment "{appt.title}" was updated.')
        return redirect(_detail_url(appt.recipient_id, '#appointments'))
    return render(request, 'care/appointment_form.html', {
        'form': form, 'recipient': appt.recipient, 'title': 'Edit appointment', 'submit_label': 'Save changes', 'appt': appt,
    })


@login_required
@require_POST
def appointment_delete(request, appt_pk):
    appt = _get_appointment(request, appt_pk)
    recipient_pk = appt.recipient_id
    appt.delete()
    messages.success(request, 'Appointment deleted.')
    return redirect(_detail_url(recipient_pk, '#appointments'))


# ---------------- Notes ----------------

@login_required
@require_POST
def note_create(request, recipient_pk):
    recipient = _get_recipient(request, recipient_pk)
    form = CareNoteForm(request.POST)
    if form.is_valid():
        note = form.save(commit=False)
        note.recipient = recipient
        note.author = request.user
        note.save()
        messages.success(request, 'Care note added.')
    else:
        first_error = next(iter(form.errors.values()), ['Please check the note.'])[0]
        messages.error(request, f'Note not saved: {first_error}')
    return redirect(_detail_url(recipient.pk, '#notes'))


@login_required
@require_POST
def note_delete(request, pk):
    note = get_object_or_404(CareNote.objects.select_related('recipient'), pk=pk)
    recipient = note.recipient
    if not recipient.can_access(request.user):
        raise Http404('Note not found')
    if note.author_id != request.user.pk and recipient.owner_id != request.user.pk:
        raise Http404('Not allowed')
    note.delete()
    messages.success(request, 'Care note deleted.')
    return redirect(_detail_url(recipient.pk, '#notes'))


# ---------------- Printable summary ----------------

@login_required
def summary_print(request, pk):
    pro = is_pro_user(request.user)
    recipient = _get_recipient(request, pk)
    if not pro:
        messages.warning(request, 'The printable doctor-visit summary is a Family Pro feature. Upgrade to unlock it.')
        return redirect('billing:upgrade')
    active_meds = list(recipient.medications.all())
    active_meds = [m for m in active_meds if m.is_active]
    today = timezone.localdate()
    logs = {
        log.medication_id: log
        for log in DoseLog.objects.filter(medication__recipient=recipient, date=today)
    }
    for med in active_meds:
        med.today_log = logs.get(med.pk)
    now = timezone.now()
    upcoming = [a for a in recipient.appointments.all() if not a.completed and a.starts_at >= now][:5]
    recent_notes = list(recipient.care_notes.select_related('author').all()[:10])
    return render(request, 'care/summary_print.html', {
        'recipient': recipient,
        'active_meds': active_meds,
        'upcoming': upcoming,
        'recent_notes': recent_notes,
        'generated_on': today,
    })
