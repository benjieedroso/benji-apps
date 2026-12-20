import json

from django.contrib.auth.decorators import login_required
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST

from billing.services import is_pro_user
from care.models import DoseLog, Recipient
from localai.client import stream_response

SYSTEM_PROMPT = (
    'You are a calm, practical caregiving assistant inside CareCircle. Summarise only the '
    'facts given. Never give medical advice, dosages or diagnoses - if something looks like a '
    'medical concern, tell the caregiver to contact the doctor. Plain text only - no markdown, '
    'no asterisks, short sentences, under 110 words. Use bullet points with "-" only.'
)


def _error(message, status=400):
    return JsonResponse({'ok': False, 'error': message}, status=status)


def _payload(request):
    try:
        data = json.loads(request.body.decode('utf-8') or '{}')
    except (ValueError, UnicodeDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


@login_required
@require_POST
def brief(request):
    if not is_pro_user(request.user):
        return _error('The AI care briefing is part of Family Pro. Upgrade to unlock it.', 403)

    data = _payload(request)
    try:
        recipient_id = int(data.get('object_id'))
    except (TypeError, ValueError):
        return _error('Choose a care recipient first.')
    recipient = get_object_or_404(Recipient, pk=recipient_id)
    if not recipient.can_access(request.user):
        raise Http404('Not allowed')

    focus = str(data.get('input') or '').strip()[:600]
    today = timezone.localdate()
    now = timezone.now()

    meds = list(recipient.medications.all())
    active_meds = [m for m in meds if m.is_active]
    logs = {
        log.medication_id: log
        for log in DoseLog.objects.filter(medication__recipient=recipient, date=today)
    }
    med_lines = []
    for med in active_meds:
        log = logs.get(med.pk)
        state = 'not recorded yet' if log is None else ('given' if log.given else 'skipped')
        detail = f'- {med.name}'
        if med.dose:
            detail += f' {med.dose}'
        if med.frequency:
            detail += f', {med.frequency}'
        if med.time_of_day:
            detail += f' at {med.time_of_day}'
        detail += f' - today: {state}'
        med_lines.append(detail)

    upcoming = [a for a in recipient.appointments.all() if a.is_upcoming][:4]
    appointment_lines = [
        f'- {a.starts_at:%Y-%m-%d %H:%M} {a.title}'
        + (f' with {a.doctor}' if a.doctor else '')
        + (f' at {a.location}' if a.location else '')
        for a in upcoming
    ]
    notes = list(recipient.care_notes.all()[:5])
    note_lines = [f'- {n.created_at:%Y-%m-%d} ({n.get_category_display()}): {n.text[:220]}' for n in notes]

    facts = [
        f'Care recipient: {recipient.name}' + (f' ({recipient.relationship})' if recipient.relationship else ''),
        f'Date: {today:%Y-%m-%d}',
    ]
    if recipient.age is not None:
        facts.append(f'Age: {recipient.age}')
    if recipient.conditions:
        facts.append(f'Conditions: {recipient.conditions[:400]}')
    if recipient.allergies:
        facts.append(f'Allergies: {recipient.allergies[:300]}')
    if recipient.doctor_name:
        facts.append(f'Doctor: {recipient.doctor_name} {recipient.doctor_phone}'.strip())
    facts.append('Active medications:')
    facts.extend(med_lines or ['- none recorded'])
    facts.append('Upcoming appointments:')
    facts.extend(appointment_lines or ['- none scheduled'])
    facts.append('Recent care notes:')
    facts.extend(note_lines or ['- none'])

    request_line = focus or 'Give me a short briefing for today: what matters, what is still pending, and what to keep an eye on.'
    user_prompt = 'FACTS:\n' + '\n'.join(facts) + f'\n\nCAREGIVER REQUEST: {request_line}\n\nWrite the briefing now.'
    return stream_response(SYSTEM_PROMPT, user_prompt, max_tokens=200, temperature=0.3)
