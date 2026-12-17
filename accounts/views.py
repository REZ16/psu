from django.contrib import messages
from django.contrib.auth import login
from django.db import IntegrityError
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, UpdateView

from .forms import LoginForm, ProfileForm, RegistrationForm
from .models import StudentProfile


class StudentLoginView(LoginView):
    authentication_form = LoginForm
    template_name = "form.html"
    redirect_authenticated_user = True
    extra_context = {"form_title": "Log in", "submit_label": "Log in",
                     "alt_text": "New here?", "alt_url": reverse_lazy("accounts:register"), "alt_label": "Create an account"}


class RegisterView(CreateView):
    form_class = RegistrationForm
    template_name = "form.html"
    success_url = reverse_lazy("records:dashboard")
    extra_context = {"form_title": "Create your Skill Record", "submit_label": "Create account",
                     "alt_text": "Already registered?", "alt_url": reverse_lazy("accounts:login"), "alt_label": "Log in"}

    def form_valid(self, form):
        try:
            user = form.save()
        except IntegrityError:
            form.add_error("email", "An account with this email or university ID already exists.")
            return self.form_invalid(form)
        login(self.request, user)
        messages.success(self.request, "Welcome! Add your first achievement to get started.")
        return redirect(self.success_url)


class ProfileView(LoginRequiredMixin, UpdateView):
    form_class = ProfileForm
    template_name = "form.html"
    success_url = reverse_lazy("records:dashboard")
    extra_context = {"form_title": "Edit your profile", "submit_label": "Save profile"}

    def get_object(self, queryset=None):
        return getattr(self.request.user, "studentprofile", None) or StudentProfile(user=self.request.user)

    def form_valid(self, form):
        messages.success(self.request, "Profile saved.")
        return super().form_valid(form)
