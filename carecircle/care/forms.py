from datetime import datetime

from django import forms
from django.utils import timezone

from .models import Appointment, CareNote, Medication, Recipient


class _StyledModelForm(forms.ModelForm):
    def _style(self):
        for name, field in self.fields.items():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs.setdefault('class', 'form-check')
            else:
                field.widget.attrs.setdefault('class', 'form-input')


class RecipientForm(_StyledModelForm):
    class Meta:
        model = Recipient
        fields = [
            'name', 'relationship', 'birth_date', 'blood_type', 'allergies', 'conditions',
            'doctor_name', 'doctor_phone', 'emergency_contact', 'pharmacy', 'notes',
        ]
        widgets = {
            'birth_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'allergies': forms.Textarea(attrs={'rows': 2, 'placeholder': 'e.g. Penicillin, shellfish'}),
            'conditions': forms.Textarea(attrs={'rows': 3, 'placeholder': 'e.g. Type 2 diabetes, hypertension'}),
            'notes': forms.Textarea(attrs={'rows': 2}),
            'name': forms.TextInput(attrs={'placeholder': 'e.g. Lola Maria'}),
            'relationship': forms.TextInput(attrs={'placeholder': 'e.g. Grandmother'}),
            'emergency_contact': forms.TextInput(attrs={'placeholder': 'e.g. Tita Joy 0917 000 0000'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['birth_date'].input_formats = ['%Y-%m-%d']
        self._style()


class MedicationForm(_StyledModelForm):
    class Meta:
        model = Medication
        fields = ['name', 'dose', 'frequency', 'time_of_day', 'with_food', 'prescriber', 'notes', 'is_active']
        widgets = {
            'name': forms.TextInput(attrs={'placeholder': 'e.g. Metformin'}),
            'dose': forms.TextInput(attrs={'placeholder': 'e.g. 500 mg tablet'}),
            'frequency': forms.TextInput(attrs={'placeholder': 'e.g. Twice daily'}),
            'time_of_day': forms.TextInput(attrs={'placeholder': 'e.g. 8:00 AM and 8:00 PM'}),
            'prescriber': forms.TextInput(attrs={'placeholder': 'Dr. Reyes'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()


class AppointmentForm(_StyledModelForm):
    class Meta:
        model = Appointment
        fields = ['title', 'doctor', 'location', 'starts_at', 'notes', 'completed', 'outcome']
        widgets = {
            'title': forms.TextInput(attrs={'placeholder': 'e.g. Cardiology follow-up'}),
            'doctor': forms.TextInput(attrs={'placeholder': 'Dr. Santos'}),
            'location': forms.TextInput(attrs={'placeholder': 'Hospital / clinic / room'}),
            'starts_at': forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'),
            'notes': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Questions to ask, what to bring, fasting...'}),
            'outcome': forms.Textarea(attrs={'rows': 3, 'placeholder': 'What the doctor said, new prescriptions, next steps'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['starts_at'].input_formats = ['%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M', '%Y-%m-%dT%H:%M:%S']
        if self.instance and self.instance.pk and timezone.is_aware(self.instance.starts_at):
            self.initial['starts_at'] = timezone.localtime(self.instance.starts_at)
        self._style()


class CareNoteForm(_StyledModelForm):
    class Meta:
        model = CareNote
        fields = ['category', 'text']
        widgets = {
            'text': forms.Textarea(attrs={
                'rows': 2,
                'placeholder': 'What happened? e.g. "Ate lunch, took morning meds, mild cough since last night."',
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()

    def clean_text(self):
        text = (self.cleaned_data.get('text') or '').strip()
        if not text:
            raise forms.ValidationError('Write a short note first.')
        return text
