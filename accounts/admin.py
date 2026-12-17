from django.contrib import admin

from records.models import AchievementRecord, SocialLink, StudentSkill

from .models import StudentProfile


class SkillInline(admin.TabularInline):
    model = StudentSkill
    extra = 0
    autocomplete_fields = ["skill"]


class LinkInline(admin.TabularInline):
    model = SocialLink
    extra = 0


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = ("full_name", "university_id", "email", "major", "graduation_year", "is_public")
    readonly_fields = ("email",)
    list_filter = ("major", "graduation_year", "is_public")
    search_fields = ("full_name", "university_id", "user__username", "user__email")
    actions = ["make_private"]
    inlines = [SkillInline, LinkInline]

    @admin.action(description="Hide selected profiles from public view")
    def make_private(self, request, queryset):
        self.message_user(request, f"{queryset.update(is_public=False)} profile(s) hidden.")
