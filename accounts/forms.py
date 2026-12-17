import re

from django import forms
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.db import transaction

from core.forms import BootstrapFormMixin
from core.validators import graduation_year_choices, university_id_validator

from .models import Major, StudentProfile

User = get_user_model()


class LoginForm(BootstrapFormMixin, AuthenticationForm):
    pass


class RegistrationForm(BootstrapFormMixin, UserCreationForm):
    email = forms.CharField(max_length=120, label="University email",
                            help_text="Type only your name, e.g. mohamed.ali. The university domain is added for you.")
    university_id = forms.CharField(max_length=9, min_length=9, validators=[university_id_validator])
    full_name = forms.CharField(max_length=100)
    major = forms.ChoiceField(label="Faculty", choices=[("", "Select your faculty")] + Major.choices)
    graduation_year = forms.TypedChoiceField(coerce=int, choices=[])

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["graduation_year"].choices = [("", "Select year")] + graduation_year_choices()
        self.fields["email"].widget.attrs.update({
            "data-suffix": "@" + settings.DEFAULT_EMAIL_DOMAIN, "placeholder": "your.name",
            "autocapitalize": "none", "autocomplete": "email", "spellcheck": "false"})

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if "@" not in email:  # typed only the name: complete it
            email = f"{email}@{settings.DEFAULT_EMAIL_DOMAIN}"
        local, _, domain = email.rpartition("@")
        if not re.fullmatch(r"[a-z0-9._-]{2,64}", local):
            raise forms.ValidationError("Use letters, numbers, dots, hyphens or underscores only (no spaces or +).")
        if not any(domain == d or domain.endswith("." + d) for d in settings.ALLOWED_EMAIL_DOMAINS):
            raise forms.ValidationError("Use your university email, e.g. name@%s." % settings.DEFAULT_EMAIL_DOMAIN)
        if StudentProfile.objects.filter(email=email).exists() or User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def clean_university_id(self):
        uid = self.cleaned_data["university_id"]
        if StudentProfile.objects.filter(university_id=uid).exists():
            raise forms.ValidationError("This university ID is already registered.")
        return uid

    @transaction.atomic
    def save(self, commit=True):
        user = super().save(commit=True)
        d = self.cleaned_data
        StudentProfile.objects.create(
            user=user, email=user.email, university_id=d["university_id"], full_name=d["full_name"],
            major=d["major"], graduation_year=d["graduation_year"])
        return user


class ProfileForm(BootstrapFormMixin, forms.ModelForm):
    graduation_year = forms.TypedChoiceField(coerce=int, choices=[])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["graduation_year"].choices = graduation_year_choices(self.instance.graduation_year)

    class Meta:
        model = StudentProfile
        fields = ["full_name", "major", "graduation_year", "bio", "avatar", "is_public"]
        widgets = {"bio": forms.Textarea(attrs={"rows": 3})}
