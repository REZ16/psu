from django.contrib import admin

from .models import AchievementRecord, ApprovedSkill, Comment, SocialLink, StudentSkill


@admin.register(ApprovedSkill)
class ApprovedSkillAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "is_active")
    list_filter = ("category", "is_active")
    search_fields = ("name",)
    actions = ["activate", "deactivate"]

    @admin.action(description="Activate selected skills")
    def activate(self, request, queryset):
        self.message_user(request, f"{queryset.update(is_active=True)} skill(s) activated.")

    @admin.action(description="Deactivate selected skills (hidden from new selections)")
    def deactivate(self, request, queryset):
        self.message_user(request, f"{queryset.update(is_active=False)} skill(s) deactivated.")


@admin.register(AchievementRecord)
class AchievementRecordAdmin(admin.ModelAdmin):
    list_display = ("title", "student", "category", "issuer_or_organization", "start_date", "has_image")
    list_filter = ("category", "start_date")
    search_fields = ("title", "issuer_or_organization", "student__full_name", "student__university_id")
    date_hierarchy = "start_date"
    readonly_fields = ("created_at", "updated_at")
    raw_id_fields = ("student",)
    actions = ["remove_evidence"]

    @admin.display(boolean=True, description="Image")
    def has_image(self, obj):
        return bool(obj.evidence_image)

    @admin.action(description="Remove evidence image from selected records")
    def remove_evidence(self, request, queryset):
        for rec in queryset.exclude(evidence_image=""):
            rec.evidence_image = ""
            rec.save()
        self.message_user(request, "Evidence images removed.")


@admin.register(SocialLink)
class SocialLinkAdmin(admin.ModelAdmin):
    list_display = ("student", "platform", "url")
    list_filter = ("platform",)
    search_fields = ("student__full_name", "url")
    raw_id_fields = ("student",)


@admin.register(StudentSkill)
class StudentSkillAdmin(admin.ModelAdmin):
    list_display = ("student", "skill", "proficiency")
    list_filter = ("proficiency", "skill__category")
    search_fields = ("student__full_name", "skill__name")
    raw_id_fields = ("student",)
    autocomplete_fields = ("skill",)


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("short_text", "author", "post", "created_at")
    search_fields = ("text", "author__full_name", "post__title")
    list_filter = ("created_at",)
    raw_id_fields = ("author", "post")
    date_hierarchy = "created_at"

    @admin.display(description="Comment")
    def short_text(self, obj):
        return obj.text[:60]
