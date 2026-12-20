from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User


class SignupForm(UserCreationForm):
    email = forms.EmailField(required=True, help_text='Used for receipts and account recovery.')

    class Meta:
        model = User
        fields = ('username', 'email')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].help_text = 'Letters, digits and @/./+/-/_ only.'
        for name, field in self.fields.items():
            field.widget.attrs['class'] = 'form-input'
            field.widget.attrs['autocomplete'] = 'email' if name == 'email' else 'off'
            if name == 'password1':
                field.widget.attrs['autocomplete'] = 'new-password'
                field.help_text = 'At least 8 characters, not entirely numeric.'
            if name == 'password2':
                field.widget.attrs['autocomplete'] = 'new-password'

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email already exists.')
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        if commit:
            user.save()
        return user
