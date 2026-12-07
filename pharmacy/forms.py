from decimal import Decimal

from django import forms
from .models import Medicine, Pharmacy


class PharmacyForm(forms.ModelForm):
    class Meta:
        model = Pharmacy
        fields = ('name', 'location', 'contact_number', 'opening_hours', 'is_active')
        widgets = {
            'name': forms.TextInput(attrs={'placeholder': 'Cebu Care Pharmacy', 'class': 'form-control'}),
            'location': forms.TextInput(attrs={'placeholder': 'Colon, Cebu City', 'class': 'form-control'}),
            'contact_number': forms.TextInput(attrs={'placeholder': '+63 32 255 0142', 'class': 'form-control'}),
            'opening_hours': forms.TextInput(attrs={
                'placeholder': 'Open today · 8:00 AM – 9:00 PM',
                'class': 'form-control',
            }),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def clean_name(self):
        name = (self.cleaned_data.get('name') or '').strip()
        if len(name) < 3:
            raise forms.ValidationError("Pharmacy name must be at least 3 characters.")
        qs = Pharmacy.objects.filter(name__iexact=name)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("A pharmacy with this name already exists.")
        return name

    def clean_location(self):
        location = (self.cleaned_data.get('location') or '').strip()
        if len(location) < 3:
            raise forms.ValidationError("Location must be at least 3 characters.")
        return location

    def clean_contact_number(self):
        contact = (self.cleaned_data.get('contact_number') or '').strip()
        return contact

    def clean_opening_hours(self):
        hours = (self.cleaned_data.get('opening_hours') or '').strip()
        return hours


class MedicineForm(forms.ModelForm):
    class Meta:
        model = Medicine
        fields = ('name', 'generic_name', 'strength', 'price', 'description', 'status')
        widgets = {
            'name': forms.TextInput(attrs={'placeholder': 'Biogesic', 'class': 'form-control'}),
            'generic_name': forms.TextInput(attrs={'placeholder': 'Paracetamol', 'class': 'form-control'}),
            'strength': forms.TextInput(attrs={'placeholder': '500 mg', 'class': 'form-control'}),
            'price': forms.NumberInput(attrs={
                'placeholder': '8.00',
                'step': '0.01',
                'min': '0',
                'class': 'form-control',
            }),
            'description': forms.Textarea(attrs={
                'rows': 3,
                'placeholder': 'General information only. Do not include medical advice or dosing.',
                'class': 'form-control',
            }),
            'status': forms.RadioSelect(),
        }

    def __init__(self, *args, pharmacy=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.pharmacy = pharmacy or (self.instance.pharmacy if self.instance and self.instance.pk else None)

    def clean_name(self):
        name = (self.cleaned_data.get('name') or '').strip()
        if not name:
            raise forms.ValidationError("Medicine name is required.")
        return name

    def clean_strength(self):
        return (self.cleaned_data.get('strength') or '').strip()

    def clean_price(self):
        price = self.cleaned_data.get('price')
        if price is not None and price < Decimal('0.00'):
            raise forms.ValidationError("Price cannot be negative.")
        return price

    def clean(self):
        cleaned = super().clean()
        name = (cleaned.get('name') or '').strip()
        strength = (cleaned.get('strength') or '').strip()

        if self.pharmacy and name:
            qs = Medicine.objects.filter(
                pharmacy=self.pharmacy,
                name__iexact=name,
                strength__iexact=strength,
            )
            if self.instance and self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise forms.ValidationError("This pharmacy already lists this medicine.")
        return cleaned