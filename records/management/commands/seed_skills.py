from django.core.management.base import BaseCommand

from records.models import ApprovedSkill

SEED = {
    "TECHNICAL": ["Python", "Java", "C++", "JavaScript", "SQL", "Data Analysis", "Machine Learning", "Web Development",
                  "Mobile Development", "Cloud Computing", "Cyber Security", "Networking", "UI/UX Design", "Embedded Systems"],
    "SOFT": ["Communication", "Teamwork", "Leadership", "Problem Solving", "Time Management", "Public Speaking",
             "Critical Thinking", "Project Management", "Adaptability", "Negotiation"],
    "LANGUAGE": ["Arabic", "English", "French", "German", "Spanish", "Turkish"],
    "TOOL": ["Git", "Docker", "Linux", "Figma", "Excel", "Power BI", "Tableau", "AutoCAD", "MATLAB", "Jira"],
}


class Command(BaseCommand):
    help = "Populate the admin-curated ApprovedSkill list (safe to re-run)."

    def handle(self, *args, **opts):
        created = 0
        for category, names in SEED.items():
            for name in names:
                _, new = ApprovedSkill.objects.get_or_create(name=name, defaults={"category": category})
                created += new
        self.stdout.write(self.style.SUCCESS(f"Seeded {created} new skills."))
