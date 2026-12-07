from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.password_validation import validate_password

User = get_user_model()


class PatientRegistrationForm(UserCreationForm):
    ALLOWED_ROLES = ('seeker', 'pharmacy')

    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ('username', 'email')

    def __init__(self, *args, role='seeker', **kwargs):
        super().__init__(*args, **kwargs)
        self.role = role if role in self.ALLOWED_ROLES else 'seeker'
        self.fields['username'].widget.attrs.update({'placeholder': 'maria_santos'})
        self.fields['email'].widget.attrs.update({'placeholder': 'maria@example.com'})
        self.fields['password1'].widget.attrs.update({'placeholder': '••••••••••••'})
        self.fields['password2'].widget.attrs.update({'placeholder': '••••••••••••'})

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("This email is already registered.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        user.role = self.role
        if commit:
            user.save()
        return user


class UserProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'email', 'phone_number', 'area', 'avatar')
        widgets = {
            'first_name': forms.TextInput(attrs={'placeholder': 'Maria'}),
            'last_name': forms.TextInput(attrs={'placeholder': 'Santos'}),
            'email': forms.EmailInput(attrs={'placeholder': 'maria.santos@example.com'}),
            'phone_number': forms.TextInput(attrs={'placeholder': '+63 917 555 0123'}),
            'area': forms.TextInput(attrs={'placeholder': 'Lahug, Cebu City'}),
            'avatar': forms.FileInput(attrs={'accept': 'image/png, image/jpeg', 'style': 'display: none;'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name in ('phone_number', 'area', 'avatar'):
            if field_name not in self.fields:
                self.fields[field_name] = forms.CharField(required=False)


class ForgotPasswordForm(forms.Form):
    identifier = forms.CharField(
        label="Username or email",
        widget=forms.TextInput(attrs={'placeholder': 'maria_santos or maria@example.com'}),
    )
    new_password = forms.CharField(
        label="New password",
        widget=forms.PasswordInput(attrs={'placeholder': '••••••••••••'}),
    )
    confirm_password = forms.CharField(
        label="Confirm password",
        widget=forms.PasswordInput(attrs={'placeholder': '••••••••••••'}),
    )

    def clean_identifier(self):
        val = self.cleaned_data['identifier'].strip()
        user = User.objects.filter(username__iexact=val).first() or User.objects.filter(email__iexact=val).first()
        if not user:
            raise forms.ValidationError("No account found with that username or email.")
        self.target_user = user
        return val

    def clean_new_password(self):
        pw = self.cleaned_data['new_password']
        validate_password(pw, user=getattr(self, 'target_user', None))
        return pw

    def clean(self):
        cleaned = super().clean()
        pw1 = cleaned.get('new_password')
        pw2 = cleaned.get('confirm_password')
        if pw1 and pw2 and pw1 != pw2:
            self.add_error('confirm_password', "Passwords do not match.")
        return cleaned

    def save(self):
        user = self.target_user
        user.set_password(self.cleaned_data['new_password'])
        user.save()
        return user