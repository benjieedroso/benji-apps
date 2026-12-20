from datetime import date

from django import forms

from .models import Group, Meeting, Member, DuesPayment


class _StyledModelForm(forms.ModelForm):
    def _style(self):
        for field in self.fields.values():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs.setdefault('class', 'form-check')
            else:
                field.widget.attrs.setdefault('class', 'form-input')


class GroupForm(_StyledModelForm):
    class Meta:
        model = Group
        fields = ['name', 'description', 'currency', 'dues_amount', 'cycle']
        widgets = {
            'name': forms.TextInput(attrs={'placeholder': 'e.g. Barangay Youth Club'}),
            'description': forms.Textarea(attrs={'rows': 2, 'placeholder': 'What is this group for? Who are the members?'}),
            'currency': forms.TextInput(attrs={'placeholder': 'PHP'}),
            'dues_amount': forms.NumberInput(attrs={'step': '0.01', 'min': 0}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style()
        self.fields['dues_amount'].widget.attrs.update({'step': '0.01', 'min': 0})
        self.fields['currency'].widget.attrs.update({'maxlength': 8})

    def clean_name(self):
        name = (self.cleaned_data.get('name') or '').strip()
        if not name:
            raise forms.ValidationError('Give your group a name.')
        return name

    def clean_dues_amount(self):
        amount = self.cleaned_data.get('dues_amount')
        if amount is not None and amount < 0:
            raise forms.ValidationError('Dues cannot be negative. Use 0 if there are no regular dues.')
        return amount


class MemberForm(_StyledModelForm):
    class Meta:
        model = Member
        fields = ['name', 'email', 'phone', 'joined_on', 'is_active', 'notes']
        widgets = {
            'name': forms.TextInput(attrs={'placeholder': 'e.g. Juan Dela Cruz'}),
            'email': forms.EmailInput(attrs={'placeholder': 'juan@example.com'}),
            'phone': forms.TextInput(attrs={'placeholder': '0917 000 0000'}),
            'joined_on': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'notes': forms.TextInput(attrs={'placeholder': 'e.g. Paid first dues in cash'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['joined_on'].input_formats = ['%Y-%m-%d']
        self._style()

    def clean_name(self):
        name = (self.cleaned_data.get('name') or '').strip()
        if not name:
            raise forms.ValidationError('Enter the member\'s name.')
        return name


class PaymentForm(_StyledModelForm):
    member = forms.ModelChoiceField(queryset=Member.objects.none(), label='Member', empty_label=None)

    class Meta:
        model = DuesPayment
        fields = ['member', 'period', 'amount', 'paid_on', 'method', 'reference', 'notes']
        widgets = {
            'period': forms.TextInput(attrs={'placeholder': 'e.g. December 2026'}),
            'paid_on': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'reference': forms.TextInput(attrs={'placeholder': 'GCash ref no. / OR no. / check no.'}),
            'notes': forms.TextInput(attrs={'placeholder': 'e.g. Partial payment for December'}),
        }

    def __init__(self, *args, group=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['member'].queryset = group.members.all() if group is not None else Member.objects.none()
        self.fields['member'].empty_label = None
        self.fields['paid_on'].input_formats = ['%Y-%m-%d']
        self._style()

    def clean_period(self):
        period = (self.cleaned_data.get('period') or '').strip()
        if not period:
            raise forms.ValidationError('Enter the period this payment covers, e.g. "December 2026".')
        return period

    def clean_amount(self):
        amount = self.cleaned_data.get('amount')
        if amount is not None and amount <= 0:
            raise forms.ValidationError('Payment amount must be greater than zero.')
        return amount


class MeetingForm(_StyledModelForm):
    class Meta:
        model = Meeting
        fields = ['title', 'date', 'notes']
        widgets = {
            'title': forms.TextInput(attrs={'placeholder': 'e.g. Monthly general assembly'}),
            'date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'notes': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Agenda, venue, minutes...'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['date'].input_formats = ['%Y-%m-%d']
        self.fields['date'].initial = date.today()
        self._style()

    def clean_title(self):
        title = (self.cleaned_data.get('title') or '').strip()
        if not title:
            raise forms.ValidationError('Give the meeting a title.')
        return title
