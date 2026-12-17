import io
import uuid

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from PIL import Image, ImageOps


def process_image(upload, max_dim=1200, max_bytes=500 * 1024, square=False):
    """Re-encode an upload as WebP: EXIF/ICC dropped, resized, compressed under max_bytes, uuid filename.

    Re-encoding from decoded pixels also destroys any polyglot/embedded payloads in the original file.
    """
    upload.seek(0)
    with Image.open(upload) as src:
        img = ImageOps.exif_transpose(src)  # apply rotation before metadata is dropped
        img.load()
    img = img.convert("RGBA" if "A" in img.getbands() else "RGB")
    if square:
        img = ImageOps.fit(img, (max_dim, max_dim), Image.Resampling.LANCZOS)
    else:
        img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    for quality in (85, 75, 65, 55, 45, 35):
        buf = io.BytesIO()
        img.save(buf, "WEBP", quality=quality, method=4)  # no exif=/icc_profile= passed => none written
        if buf.tell() <= max_bytes:
            break
    while buf.tell() > max_bytes and min(img.size) > 150:
        img = img.resize((int(img.width * 0.85), int(img.height * 0.85)), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, "WEBP", quality=35, method=4)
    return ContentFile(buf.getvalue(), name=f"{uuid.uuid4().hex}.webp")


class SanitizedImagesMixin:
    """Model mixin. Set image_fields = {"field": {process_image kwargs}}.

    Sanitizes every newly uploaded image on save (forms, admin, shell alike) and removes replaced/deleted files.
    """
    image_fields = {}

    def save(self, *args, **kwargs):
        old = {}
        if self.pk:
            old = type(self).objects.filter(pk=self.pk).values(*self.image_fields).first() or {}
        for name, opts in self.image_fields.items():
            f = getattr(self, name)
            if f and not f._committed:
                setattr(self, name, process_image(f.file, **opts))
        super().save(*args, **kwargs)
        for name, prev in old.items():
            if prev and prev != getattr(self, name).name:
                default_storage.delete(prev)

    def delete(self, *args, **kwargs):
        names = [getattr(self, n).name for n in self.image_fields]
        result = super().delete(*args, **kwargs)
        for n in filter(None, names):
            default_storage.delete(n)
        return result
