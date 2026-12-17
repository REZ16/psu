import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models
from django.db.models import F, Q

from core.utils import SanitizedImagesMixin
from core.validators import AllowedDomainValidator, validate_allowed_url, validate_image_upload


def evidence_path(instance, filename):
    return f"evidence/{uuid.uuid4().hex}.webp"


class ApprovedSkill(models.Model):
    class Category(models.TextChoices):
        TECHNICAL = "TECHNICAL", "Technical"
        SOFT = "SOFT", "Soft skill"
        LANGUAGE = "LANGUAGE", "Language"
        TOOL = "TOOL", "Tool"

    name = models.CharField(max_length=60, unique=True)
    category = models.CharField(max_length=10, choices=Category.choices)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["category", "name"]

    def __str__(self):
        return self.name


class StudentSkill(models.Model):
    class Proficiency(models.TextChoices):
        BEGINNER = "BEGINNER", "Beginner"
        INTERMEDIATE = "INTERMEDIATE", "Intermediate"
        ADVANCED = "ADVANCED", "Advanced"

    student = models.ForeignKey("accounts.StudentProfile", on_delete=models.CASCADE, related_name="student_skills")
    skill = models.ForeignKey(ApprovedSkill, on_delete=models.PROTECT, related_name="+")
    proficiency = models.CharField(max_length=12, choices=Proficiency.choices)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["student", "skill"], name="unique_student_skill")]

    def __str__(self):
        return f"{self.skill} ({self.get_proficiency_display()})"

    def clean(self):
        if self.skill_id and not self.skill.is_active:
            raise ValidationError({"skill": "This skill is no longer available."})
        if self.student_id and self.skill_id and StudentSkill.objects.filter(
                student_id=self.student_id, skill_id=self.skill_id).exclude(pk=self.pk).exists():
            raise ValidationError({"skill": "You already added this skill."})


class AchievementRecord(SanitizedImagesMixin, models.Model):
    class Category(models.TextChoices):
        COURSE_CERT = "COURSE_CERT", "Courses & certificates"
        TRAINING_INTERNSHIP = "TRAINING_INTERNSHIP", "Training & internships"
        PROJECT = "PROJECT", "Projects"
        WORKSHOP_EVENT = "WORKSHOP_EVENT", "Workshops & events"
        COMPETITION = "COMPETITION", "Competitions"
        AWARD_ACHIEVEMENT = "AWARD_ACHIEVEMENT", "Awards & achievements"

    student = models.ForeignKey("accounts.StudentProfile", on_delete=models.CASCADE, related_name="achievements")
    category = models.CharField(max_length=20, choices=Category.choices)
    title = models.CharField(max_length=120)
    issuer_or_organization = models.CharField("Issuer / organization", max_length=120)
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True, help_text="Leave empty for a single-day event.")
    description = models.CharField(max_length=500)
    evidence_image = models.ImageField(upload_to=evidence_path, blank=True, validators=[
        FileExtensionValidator(["jpg", "jpeg", "png", "webp"]), validate_image_upload],
        help_text="One image (JPEG, PNG or WebP, up to 2 MB).")
    reference_url = models.URLField(blank=True, max_length=200,
                                    validators=[AllowedDomainValidator("REFERENCE_URL_DOMAINS")])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    image_fields = {"evidence_image": {"max_dim": 1200, "max_bytes": 500 * 1024}}

    class Meta:
        ordering = ["-start_date", "-created_at"]
        constraints = [models.CheckConstraint(
            condition=Q(end_date__isnull=True) | Q(end_date__gte=F("start_date")), name="end_date_after_start")]

    def __str__(self):
        return self.title

    def clean(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({"end_date": "End date can't be before the start date."})


class SocialLink(models.Model):
    class Platform(models.TextChoices):
        LINKEDIN = "LINKEDIN", "LinkedIn"
        GITHUB = "GITHUB", "GitHub"
        BEHANCE = "BEHANCE", "Behance"
        PORTFOLIO = "PORTFOLIO", "Portfolio"
        KAGGLE = "KAGGLE", "Kaggle"
        LEETCODE = "LEETCODE", "LeetCode"

    student = models.ForeignKey("accounts.StudentProfile", on_delete=models.CASCADE, related_name="links")
    platform = models.CharField(max_length=10, choices=Platform.choices)
    url = models.URLField(max_length=200)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["student", "platform"], name="unique_student_platform")]

    def __str__(self):
        return f"{self.get_platform_display()}: {self.url}"

    def clean(self):
        if self.platform and self.url:
            try:
                validate_allowed_url(self.url, settings.SOCIAL_LINK_DOMAINS.get(self.platform, []))
            except ValidationError as e:
                raise ValidationError({"url": e.messages})
        if self.student_id and self.platform and SocialLink.objects.filter(
                student_id=self.student_id, platform=self.platform).exclude(pk=self.pk).exists():
            raise ValidationError({"platform": "You already added a link for this platform."})


class Comment(models.Model):
    post = models.ForeignKey(AchievementRecord, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey("accounts.StudentProfile", on_delete=models.CASCADE, related_name="comments")
    text = models.CharField(max_length=300)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.author}: {self.text[:40]}"
