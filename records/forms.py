from django import forms

from core.forms import BootstrapFormMixin

from .models import AchievementRecord, ApprovedSkill, Comment, SocialLink, StudentSkill


class AchievementForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = AchievementRecord
        fields = ["category", "title", "issuer_or_organization", "start_date", "end_date",
                  "description", "evidence_image", "reference_url"]
        widgets = {
            "start_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "end_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "description": forms.Textarea(attrs={"rows": 4}),
        }


class StudentSkillForm(BootstrapFormMixin, forms.ModelForm):
    skill = forms.ModelChoiceField(queryset=ApprovedSkill.objects.filter(is_active=True), empty_label="Choose a skill")

    class Meta:
        model = StudentSkill
        fields = ["skill", "proficiency"]


class SocialLinkForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = SocialLink
        fields = ["platform", "url"]


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ["text"]
