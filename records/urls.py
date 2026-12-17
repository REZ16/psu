from django.urls import path

from . import views as v

app_name = "records"
urlpatterns = [
    path("", v.LandingView.as_view(), name="landing"),
    path("feed/", v.FeedView.as_view(), name="feed"),
    path("achievements/<int:pk>/comment/", v.comment_add, name="comment_add"),
    path("comments/<int:pk>/delete/", v.comment_delete, name="comment_delete"),
    path("dashboard/", v.DashboardView.as_view(), name="dashboard"),
    path("student/<str:username>/", v.public_profile, name="profile"),
    path("achievements/new/", v.AchievementCreate.as_view(), name="achievement_add"),
    path("achievements/<int:pk>/edit/", v.AchievementUpdate.as_view(), name="achievement_edit"),
    path("achievements/<int:pk>/delete/", v.AchievementDelete.as_view(), name="achievement_delete"),
    path("skills/new/", v.SkillCreate.as_view(), name="skill_add"),
    path("skills/<int:pk>/edit/", v.SkillUpdate.as_view(), name="skill_edit"),
    path("skills/<int:pk>/delete/", v.SkillDelete.as_view(), name="skill_delete"),
    path("links/new/", v.LinkCreate.as_view(), name="link_add"),
    path("links/<int:pk>/edit/", v.LinkUpdate.as_view(), name="link_edit"),
    path("links/<int:pk>/delete/", v.LinkDelete.as_view(), name="link_delete"),
]
