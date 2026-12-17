from django.db import migrations


def fill_email(apps, schema_editor):
    """Copy each existing user's email (lower-cased) onto its profile; the first holder of an address keeps it."""
    StudentProfile = apps.get_model("accounts", "StudentProfile")
    seen = set()
    for p in StudentProfile.objects.select_related("user").order_by("pk"):
        email = (p.user.email or "").strip().lower()
        if email and email not in seen:
            seen.add(email)
            p.email = email
            p.save(update_fields=["email"])


class Migration(migrations.Migration):
    dependencies = [("accounts", "0003_email_and_comments")]
    operations = [migrations.RunPython(fill_email, migrations.RunPython.noop)]
