import uuid

from django.conf import settings
from django.core.validators import FileExtensionValidator, MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from core.utils import SanitizedImagesMixin
from core.validators import university_id_validator, validate_graduation_year, validate_image_upload


class Major(models.TextChoices):  # faculties of Port Said University (psu.edu.eg)
    ENG = "ENG", "Faculty of Engineering"
    SCI = "SCI", "Faculty of Science"
    MED = "MED", "Faculty of Medicine"
    PHARM = "PHARM", "Faculty of Pharmacy"
    NURS = "NURS", "Faculty of Nursing"
    COM = "COM", "Faculty of Commerce"
    ARTS = "ARTS", "Faculty of Arts"
    LAW = "LAW", "Faculty of Law"
    MTIS = "MTIS", "Faculty of Management Technology and Information Systems"
    EDU = "EDU", "Faculty of Education"
    SPEC = "SPEC", "Faculty of Specific Education"
    ECE = "ECE", "Faculty of Education for Early Childhood"
    PE = "PE", "Faculty of Physical Education"


def avatar_path(instance, filename):
    return f"avatars/{uuid.uuid4().hex}.webp"  # client filename is never used


class StudentProfile(SanitizedImagesMixin, models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="studentprofile")
    university_id = models.CharField(max_length=9, unique=True, validators=[university_id_validator])
    email = models.EmailField(max_length=120, unique=True, null=True, blank=True, editable=False,
                              help_text="Lower-cased copy used to guarantee one account per email.")
    full_name = models.CharField(max_length=100)
    major = models.CharField("Faculty", max_length=10, choices=Major.choices)
    graduation_year = models.PositiveSmallIntegerField(
        validators=[validate_graduation_year, MinValueValidator(2000), MaxValueValidator(2100)])
    bio = models.CharField(max_length=300, blank=True)
    avatar = models.ImageField(upload_to=avatar_path, blank=True, validators=[
        FileExtensionValidator(["jpg", "jpeg", "png", "webp"]), validate_image_upload])
    is_public = models.BooleanField(default=True, help_text="Allow anyone with the link to view your profile.")

    image_fields = {"avatar": {"max_dim": 400, "max_bytes": 500 * 1024, "square": True}}

    class Meta:
        constraints = [models.CheckConstraint(
            condition=Q(graduation_year__gte=2000) & Q(graduation_year__lte=2100), name="grad_year_range")]

    def __str__(self):
        return f"{self.full_name} ({self.university_id})"

    @property
    def completion_percent(self):
        steps = [bool(self.bio), bool(self.avatar), self.student_skills.exists(),
                 self.achievements.exists(), self.links.exists()]
        return 40 + 12 * sum(steps)  # name/major/year/ID are mandatory => 40% baseline
