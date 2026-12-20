from datetime import date

from django import forms

from .models import Evidence, Issue, Lease, Payment


class LeaseForm(forms.ModelForm):
    class Meta:
        model = Lease
        fields = [
            'label', 'address', 'landlord_name', 'landlord_contact', 'monthly_rent',
            'deposit_amount', 'move_in_date', 'move_out_date', 'notes',
        ]
        widgets = {
            'address': forms.Textarea(attrs={'rows': 2}),
            'notes': forms.Textarea(attrs={'rows': 3}),
            'move_in_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'move_out_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'label': forms.TextInput(attrs={'placeholder': 'e.g. Studio near university'}),
            'landlord_contact': forms.TextInput(attrs={'placeholder': 'Phone, email or Messenger'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'form-input')
        self.fields['monthly_rent'].widget.attrs.update({'step': '0.01', 'min': 0})
        self.fields['deposit_amount'].widget.attrs.update({'step': '0.01', 'min': 0})

    def clean(self):
        cleaned = super().clean()
        move_in = cleaned.get('move_in_date')
        move_out = cleaned.get('move_out_date')
        if move_in and move_out and move_out < move_in:
            self.add_error('move_out_date', 'Move-out date cannot be before the move-in date.')
        return cleaned


class PaymentForm(forms.ModelForm):
    class Meta:
        model = Payment
        fields = ['period', 'due_date', 'paid_on', 'amount', 'method', 'reference', 'notes']
        widgets = {
            'due_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'paid_on': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'period': forms.TextInput(attrs={'placeholder': 'e.g. March 2026'}),
            'reference': forms.TextInput(attrs={'placeholder': 'GCash ref 1234567890 / OR no.'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'form-input')
        self.fields['amount'].widget.attrs.update({'step': '0.01', 'min': 0.01})

    def clean_amount(self):
        amount = self.cleaned_data.get('amount')
        if amount is not None and amount <= 0:
            raise forms.ValidationError('Amount must be greater than zero.')
        return amount

    def clean_period(self):
        period = (self.cleaned_data.get('period') or '').strip()
        if not period:
            raise forms.ValidationError('Tell us which month or period this payment covers.')
        return period


class EvidenceForm(forms.ModelForm):
    class Meta:
        model = Evidence
        fields = ['kind', 'title', 'taken_on', 'notes', 'photo']
        widgets = {
            'taken_on': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'notes': forms.Textarea(attrs={'rows': 3}),
            'title': forms.TextInput(attrs={'placeholder': 'e.g. Kitchen wall crack before move-in'}),
        }

    def __init__(self, *args, can_upload_photo=False, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'form-input')
        self.fields['taken_on'].initial = date.today()
        self.fields['photo'].widget.attrs['accept'] = 'image/*'
        if not can_upload_photo:
            self.fields.pop('photo')


class IssueForm(forms.ModelForm):
    class Meta:
        model = Issue
        fields = ['title', 'description', 'reported_on']
        widgets = {
            'reported_on': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'description': forms.Textarea(attrs={'rows': 4, 'placeholder': 'What is broken? When did you tell the landlord, and how?'}),
            'title': forms.TextInput(attrs={'placeholder': 'e.g. Bathroom leak'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'form-input')
        self.fields['reported_on'].initial = date.today()
