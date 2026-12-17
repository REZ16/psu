import io
import os
import tempfile

from datetime import date

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from accounts.models import Major, StudentProfile
from core.validators import validate_allowed_url, validate_image_upload
from records.models import AchievementRecord, Comment

PW = "correct-horse-battery-9"


def make_student(name, uid, **kw):
    u = User.objects.create_user(name, f"{name}@eng.psu.edu.eg", PW)
    return StudentProfile.objects.create(user=u, university_id=uid, full_name=name.title(),
                                         major=Major.ENG, graduation_year=date.today().year + 1, **kw)


def make_record(p, **kw):
    return AchievementRecord.objects.create(student=p, category="PROJECT", title="T", issuer_or_organization="O",
                                            start_date="2025-01-01", description="d", **kw)


@override_settings(MEDIA_ROOT=tempfile.mkdtemp(), SECURE_SSL_REDIRECT=False)
class SecurityTests(TestCase):
    def test_idor_edit_and_delete_blocked(self):
        a, b = make_student("alice", "111111111"), make_student("bob", "222222222")
        rec = make_record(a)
        self.client.login(username="bob", password=PW)
        self.assertEqual(self.client.get(reverse("records:achievement_edit", args=[rec.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("records:achievement_delete", args=[rec.pk])).status_code, 404)
        self.assertTrue(AchievementRecord.objects.filter(pk=rec.pk).exists())

    def test_create_binds_owner_and_ignores_tampering(self):
        a, b = make_student("alice", "111111111"), make_student("bob", "222222222")
        self.client.login(username="bob", password=PW)
        r = self.client.post(reverse("records:achievement_add"), {
            "category": "PROJECT", "title": "Mine", "issuer_or_organization": "PSU", "start_date": "2025-01-01",
            "description": "x", "student": a.pk})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(AchievementRecord.objects.get(title="Mine").student, b)

    def test_end_date_before_start_rejected(self):
        a = make_student("alice", "111111111")
        self.client.login(username="alice", password=PW)
        r = self.client.post(reverse("records:achievement_add"), {
            "category": "PROJECT", "title": "X", "issuer_or_organization": "PSU", "start_date": "2025-05-01",
            "end_date": "2025-01-01", "description": "x"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(AchievementRecord.objects.exists())

    def test_non_images_rejected(self):
        for name, data in [("a.png", b"MZ\x90\x00 not an image"), ("a.svg", b"<svg onload=alert(1)/>"),
                           ("a.png", b"%PDF-1.4 ..."), ("a.jpg", b"PK\x03\x04zip")]:
            with self.assertRaises(ValidationError):
                validate_image_upload(SimpleUploadedFile(name, data))

    def test_gif_rejected_even_though_valid_image(self):
        buf = io.BytesIO()
        Image.new("RGB", (10, 10)).save(buf, "GIF")
        with self.assertRaises(ValidationError):
            validate_image_upload(SimpleUploadedFile("a.png", buf.getvalue()))

    def test_oversize_rejected(self):
        with self.assertRaises(ValidationError):
            validate_image_upload(SimpleUploadedFile("a.jpg", b"\xff\xd8" + b"0" * (2 * 1024 * 1024 + 1)))

    def test_image_pipeline_strips_exif_resizes_compresses_renames(self):
        p = make_student("alice", "111111111")
        img = Image.frombytes("RGB", (2000, 1500), os.urandom(2000 * 1500 * 3))
        exif = Image.Exif()
        exif[0x010F] = "SecretCameraMaker"
        buf = io.BytesIO()
        img.save(buf, "JPEG", exif=exif, quality=90)
        rec = make_record(p, evidence_image=SimpleUploadedFile("../../evil.jpg", buf.getvalue()))
        rec.refresh_from_db()
        self.assertRegex(rec.evidence_image.name, r"^evidence/[0-9a-f]{32}\.webp$")
        self.assertLessEqual(rec.evidence_image.size, 500 * 1024)
        with Image.open(rec.evidence_image.path) as out:
            self.assertEqual(out.format, "WEBP")
            self.assertLessEqual(max(out.size), 1200)
            self.assertFalse(out.getexif())
            self.assertNotIn(b"SecretCameraMaker", open(rec.evidence_image.path, "rb").read())

    def test_url_allowlist(self):
        validate_allowed_url("https://github.com/psu-student", ["github.com"])
        validate_allowed_url("https://www.linkedin.com/in/x", ["linkedin.com"])
        for bad in ["http://github.com/x", "javascript:alert(1)", "https://127.0.0.1/x", "https://evil.com/x",
                    "https://github.com.evil.com/", "https://notgithub.com/", "https://bit.ly/abc",
                    "https://user@github.com/", "https://github.com:8443/x", "//github.com/x", "https:///x"]:
            with self.assertRaises(ValidationError, msg=bad):
                validate_allowed_url(bad, ["github.com"])

    def test_social_link_platform_domain_enforced(self):
        make_student("alice", "111111111")
        self.client.login(username="alice", password=PW)
        r = self.client.post(reverse("records:link_add"), {"platform": "LINKEDIN", "url": "https://github.com/x"})
        self.assertEqual(r.status_code, 200)
        r = self.client.post(reverse("records:link_add"), {"platform": "LINKEDIN", "url": "https://linkedin.com/in/x"})
        self.assertEqual(r.status_code, 302)
        r = self.client.post(reverse("records:link_add"), {"platform": "LINKEDIN", "url": "https://linkedin.com/in/y"})
        self.assertEqual(r.status_code, 200)  # duplicate platform handled as form error, not a 500

    def test_private_profile_hidden_and_output_escaped(self):
        p = make_student("alice", "111111111", bio="<script>alert(1)</script>")
        url = reverse("records:profile", args=["alice"])
        r = self.client.get(url)
        self.assertContains(r, "&lt;script&gt;alert(1)&lt;/script&gt;")
        self.assertNotContains(r, "<script>alert(1)")
        self.assertIn("frame-ancestors 'none'", r["Content-Security-Policy"])
        self.assertEqual(r["X-Frame-Options"], "DENY")
        p.is_public = False
        p.save()
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_registration_requires_psu_domain(self):
        data = {"username": "newbie", "email": "newbie@gmail.com", "password1": PW, "password2": PW,
                "university_id": "333333333", "full_name": "New Bie", "major": "ENG", "graduation_year": date.today().year + 1}
        self.assertEqual(self.client.post(reverse("accounts:register"), data).status_code, 200)
        self.assertFalse(User.objects.filter(username="newbie").exists())
        data["email"] = "newbie@psu.edu.eg.evil.com"
        self.assertEqual(self.client.post(reverse("accounts:register"), data).status_code, 200)
        data["graduation_year"] = date.today().year + 6
        data["email"] = "newbie@eng.psu.edu.eg"
        self.assertEqual(self.client.post(reverse("accounts:register"), data).status_code, 200)  # year out of range
        data["graduation_year"] = date.today().year + 5
        self.assertEqual(self.client.post(reverse("accounts:register"), data).status_code, 302)
        self.assertTrue(StudentProfile.objects.filter(university_id="333333333").exists())

    def test_feed_shows_public_only(self):
        a, b = make_student("alice", "111111111"), make_student("bob", "222222222")
        make_record(a).__class__.objects.filter(student=a).update(title="AlicePost")
        make_record(b)
        b.is_public = False
        b.save()
        self.client.login(username="alice", password=PW)
        r = self.client.get(reverse("records:feed"))
        self.assertContains(r, "AlicePost")
        self.assertEqual(len(r.context["posts"]), 1)

    def test_dashboard_requires_login(self):
        self.assertEqual(self.client.get(reverse("records:dashboard")).status_code, 302)


    def _reg(self, **over):
        data = {"username": "u1", "email": "mohamed.ali", "password1": PW, "password2": PW,
                "university_id": "444444444", "full_name": "M Ali", "major": "ENG",
                "graduation_year": date.today().year + 1}
        data.update(over)
        return self.client.post(reverse("accounts:register"), data)

    def test_name_only_email_is_completed_and_duplicates_blocked(self):
        self.assertEqual(self._reg().status_code, 302)
        self.assertEqual(User.objects.get(username="u1").email, "mohamed.ali@eng.psu.edu.eg")
        self.client.logout()
        for email in ["mohamed.ali", "MOHAMED.ALI", "Mohamed.Ali@eng.psu.edu.eg", " mohamed.ali@eng.psu.edu.eg "]:
            r = self._reg(username="dup", email=email, university_id="555555555")
            self.assertEqual(r.status_code, 200, email)
        self.assertFalse(User.objects.filter(username="dup").exists())
        self.assertEqual(self._reg(username="dup2", email="mohamed+x", university_id="666666666").status_code, 200)

    def test_db_enforces_unique_email(self):
        from django.db import IntegrityError, transaction
        make_student("alice", "111111111")
        StudentProfile.objects.filter(user__username="alice").update(email="a@eng.psu.edu.eg")
        b = make_student("bob", "222222222")
        with self.assertRaises(IntegrityError), transaction.atomic():
            StudentProfile.objects.filter(pk=b.pk).update(email="a@eng.psu.edu.eg")

    def test_comments_add_delete_and_permissions(self):
        a, b, c = make_student("alice", "111111111"), make_student("bob", "222222222"), make_student("carol", "333333333")
        post = make_record(a)
        add = reverse("records:comment_add", args=[post.pk])
        self.client.login(username="bob", password=PW)
        self.assertEqual(self.client.post(add, {"text": "<b>Nice!</b>"}).status_code, 302)
        cm = Comment.objects.get()
        self.assertContains(self.client.get(reverse("records:feed")), "&lt;b&gt;Nice!&lt;/b&gt;")
        self.assertEqual(self.client.post(add, {"text": "x" * 301}).status_code, 302)  # rejected, not saved
        self.assertEqual(self.client.post(add, {"text": "   "}).status_code, 302)
        self.assertEqual(Comment.objects.count(), 1)
        self.assertEqual(self.client.get(add).status_code, 405)  # POST only
        delete = reverse("records:comment_delete", args=[cm.pk])
        self.client.logout(); self.client.login(username="carol", password=PW)
        self.assertEqual(self.client.post(delete).status_code, 404)  # stranger can't delete
        self.client.logout(); self.client.login(username="alice", password=PW)
        self.assertEqual(self.client.post(delete).status_code, 302)  # post owner can
        self.assertFalse(Comment.objects.exists())

    def test_cannot_comment_on_private_post(self):
        a, b = make_student("alice", "111111111"), make_student("bob", "222222222")
        post = make_record(a)
        a.is_public = False; a.save()
        self.client.login(username="bob", password=PW)
        self.assertEqual(self.client.post(reverse("records:comment_add", args=[post.pk]), {"text": "hi"}).status_code, 404)
