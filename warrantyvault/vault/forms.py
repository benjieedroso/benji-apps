from django import forms

from .models import Item


class ItemForm(forms.ModelForm):
    class Meta:
        model = Item
        fields = [
            'name', 'category', 'brand', 'model_number', 'serial_number',
            'store', 'price', 'purchase_date', 'warranty_months', 'return_window_days',
            'receipt', 'receipt_note', 'claim_contact', 'notes',
        ]
        widgets = {
            'purchase_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'notes': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Coverage details, exclusions, anything you may need when claiming...'}),
            'claim_contact': forms.TextInput(attrs={'placeholder': 'e.g. 1-800 hotline, service@store.com, warranty.yourbrand.com'}),
            'receipt_note': forms.TextInput(attrs={'placeholder': 'e.g. Email from Shopee dated 12 Mar 2026'}),
        }

    def __init__(self, *args, can_upload_receipt=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['purchase_date'].input_formats = ['%Y-%m-%d']
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'form-input')
        self.fields['receipt'].widget.attrs['accept'] = 'image/*'
        self.fields['warranty_months'].widget.attrs.update({'min': 0, 'max': 600})
        self.fields['return_window_days'].widget.attrs.update({'min': 0, 'max': 3650})
        self.fields['price'].widget.attrs.update({'step': '0.01', 'min': 0})
        if not can_upload_receipt:
            # Receipt photo uploads are a Pro feature.
            self.fields.pop('receipt')

    def clean_price(self):
        value = self.cleaned_data.get('price')
        if value is not None and value < 0:
            raise forms.ValidationError('Price cannot be negative.')
        return value
