import ipaddress
from datetime import date
from urllib.parse import urlparse

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.utils.deconstruct import deconstructible
from PIL import Image

ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_UPLOAD_BYTES = 2 * 1024 * 1024
Image.MAX_IMAGE_PIXELS = 25_000_000  # decompression-bomb guard

university_id_validator = RegexValidator(r"^\d{9}$", "University ID must be exactly 9 digits.")


def validate_graduation_year(value):
    year = date.today().year
    if not (year - 10 <= value <= year + 5):
        raise ValidationError(f"Graduation year must be between {year - 10} and {year + 5}.")


def graduation_year_choices(include=None):
    """Current year up to 5 years ahead (plus an already-saved value, so old profiles stay editable)."""
    year = date.today().year
    years = set(range(year, year + 6)) | ({include} if include else set())
    return [(y, str(y)) for y in sorted(years)]


def validate_image_upload(f):
    """Checks real file contents (magic bytes via Pillow), not the extension or the MIME header."""
    if getattr(f, "_committed", False):  # already-stored file: nothing new to validate
        return
    if f.size > MAX_UPLOAD_BYTES:
        raise ValidationError("Image must be 2 MB or smaller.")
    try:
        f.seek(0)
        with Image.open(f) as img:
            fmt = img.format
            img.verify()
    except Exception:
        raise ValidationError("Upload a valid JPEG, PNG or WebP image.")
    finally:
        f.seek(0)
    if fmt not in ALLOWED_IMAGE_FORMATS:
        raise ValidationError("Only JPEG, PNG and WebP images are allowed.")


def validate_allowed_url(value, domains):
    p = urlparse(value)
    if p.scheme != "https":
        raise ValidationError("Link must start with https://")
    if "@" in p.netloc or p.username or p.password:
        raise ValidationError("Links with embedded credentials are not allowed.")
    host = (p.hostname or "").lower().rstrip(".")
    if not host:
        raise ValidationError("Enter a valid link.")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise ValidationError("IP addresses are not allowed in links.")
    if p.port not in (None, 443):
        raise ValidationError("Custom ports are not allowed.")
    if not any(host == d or host.endswith("." + d) for d in domains):
        raise ValidationError("This website is not on the approved list: " + ", ".join(sorted(domains)))


@deconstructible
class AllowedDomainValidator:
    """Validates against a list stored in settings (looked up at call time so it stays configurable)."""

    def __init__(self, setting_name):
        self.setting_name = setting_name

    def __call__(self, value):
        validate_allowed_url(value, getattr(settings, self.setting_name))

    def __eq__(self, other):
        return isinstance(other, AllowedDomainValidator) and other.setting_name == self.setting_name
