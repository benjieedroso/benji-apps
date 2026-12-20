import secrets
from datetime import date

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone


def new_invite_code():
    while True:
        code = secrets.token_hex(4).upper()  # 8 characters, easy to read aloud
        if not Recipient.objects.filter(invite_code=code).exists():
            return code


class Recipient(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='owned_recipients')
    members = models.ManyToManyField(settings.AUTH_USER_MODEL, through='Membership', related_name='care_recipients')
    name = models.CharField(max_length=160, help_text='Who are you caring for?')
    relationship = models.CharField(max_length=80, blank=True, help_text='e.g. Mother, Lolo, Spouse, Myself')
    birth_date = models.DateField(null=True, blank=True)
    blood_type = models.CharField(max_length=10, blank=True)
    allergies = models.TextField(blank=True, help_text='Medicines, food, latex...')
    conditions = models.TextField(blank=True, help_text='Main diagnoses and ongoing conditions')
    doctor_name = models.CharField(max_length=160, blank=True)
    doctor_phone = models.CharField(max_length=80, blank=True)
    emergency_contact = models.CharField(max_length=200, blank=True, help_text='Name and phone number')
    pharmacy = models.CharField(max_length=160, blank=True)
    notes = models.TextField(blank=True)
    invite_code = models.CharField(max_length=12, unique=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name', 'id']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.invite_code:
            self.invite_code = new_invite_code()
        super().save(*args, **kwargs)

    def rotate_invite_code(self):
        self.invite_code = new_invite_code()
        self.save(update_fields=['invite_code'])
        return self.invite_code

    def get_absolute_url(self):
        return reverse('recipient_detail', kwargs={'pk': self.pk})

    def can_access(self, user):
        if not getattr(user, 'is_authenticated', False):
            return False
        return self.owner_id == user.pk or self.members.filter(pk=user.pk).exists()

    def is_owner(self, user):
        return bool(getattr(user, 'is_authenticated', False) and self.owner_id == user.pk)

    @property
    def age(self):
        if not self.birth_date:
            return None
        today = date.today()
        return today.year - self.birth_date.year - ((today.month, today.day) < (self.birth_date.month, self.birth_date.day))

    @property
    def active_medications(self):
        return [m for m in self.medications.all() if m.is_active]

    @property
    def member_count(self):
        return len(list(self.memberships.all()))


class Membership(models.Model):
    ROLE_CHOICES = [
        ('owner', 'Circle owner'),
        ('member', 'Caregiver'),
    ]

    recipient = models.ForeignKey(Recipient, on_delete=models.CASCADE, related_name='memberships')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='care_memberships')
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='member')
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('recipient', 'user')
        ordering = ['joined_at', 'id']

    def __str__(self):
        return f'{self.user} - {self.recipient} ({self.role})'


class Medication(models.Model):
    FOOD_CHOICES = [
        ('', 'No preference'),
        ('before', 'Before food'),
        ('with', 'With food'),
        ('after', 'After food'),
    ]

    recipient = models.ForeignKey(Recipient, on_delete=models.CASCADE, related_name='medications')
    name = models.CharField(max_length=160)
    dose = models.CharField(max_length=80, blank=True, help_text='e.g. 1 tablet, 5 mL')
    frequency = models.CharField(max_length=120, blank=True, help_text='e.g. Once daily, every 8 hours')
    time_of_day = models.CharField(max_length=60, blank=True, help_text='When it is given, e.g. 8:00 AM, after breakfast')
    with_food = models.CharField(max_length=10, choices=FOOD_CHOICES, blank=True)
    prescriber = models.CharField(max_length=160, blank=True)
    is_active = models.BooleanField(default=True, help_text='Uncheck when the doctor stops this medicine.')
    notes = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-is_active', 'name', 'id']

    def __str__(self):
        return f'{self.name} {self.dose}'.strip()

    def get_absolute_url(self):
        return reverse('recipient_detail', kwargs={'pk': self.recipient_id})

    @property
    def food_label(self):
        return self.get_with_food_display() if self.with_food else 'No food preference'


class DoseLog(models.Model):
    """One check-off per medication per day: given (True) or skipped/held (False)."""

    medication = models.ForeignKey(Medication, on_delete=models.CASCADE, related_name='logs')
    date = models.DateField(default=timezone.localdate)
    given = models.BooleanField(default=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    note = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('medication', 'date')
        ordering = ['-date', '-id']

    def __str__(self):
        return f'{self.medication.name} on {self.date}: {"given" if self.given else "skipped"}'


class Appointment(models.Model):
    recipient = models.ForeignKey(Recipient, on_delete=models.CASCADE, related_name='appointments')
    title = models.CharField(max_length=200)
    doctor = models.CharField(max_length=160, blank=True)
    location = models.CharField(max_length=200, blank=True)
    starts_at = models.DateTimeField()
    notes = models.TextField(blank=True, help_text='Questions to ask, fasting instructions, what to bring...')
    completed = models.BooleanField(default=False)
    outcome = models.TextField(blank=True, help_text='What the doctor said, new prescriptions, next steps')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['starts_at', 'id']

    def __str__(self):
        return f'{self.title} ({self.starts_at:%b %d, %Y})'

    @property
    def is_upcoming(self):
        return (not self.completed) and self.starts_at >= timezone.now()

    @property
    def state(self):
        if self.completed:
            return 'completed'
        if self.starts_at < timezone.now():
            return 'past'
        return 'upcoming'

    @property
    def badge_class(self):
        return {'upcoming': 'badge-blue', 'past': 'badge-amber', 'completed': 'badge-green'}[self.state]


class CareNote(models.Model):
    CATEGORY_CHOICES = [
        ('observation', 'Observation'),
        ('visit', 'Visit / call'),
        ('question', 'Question for doctor'),
        ('handoff', 'Handoff note'),
        ('other', 'Other'),
    ]

    recipient = models.ForeignKey(Recipient, on_delete=models.CASCADE, related_name='care_notes')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='observation')
    text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f'{self.get_category_display()}: {self.text[:40]}'

    @property
    def badge_class(self):
        return {
            'observation': 'badge-slate', 'visit': 'badge-blue', 'question': 'badge-amber',
            'handoff': 'badge-brand', 'other': 'badge-slate',
        }[self.category]
