from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count, Prefetch
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, ListView, TemplateView, UpdateView

from accounts.models import StudentProfile

from .forms import AchievementForm, CommentForm, SocialLinkForm, StudentSkillForm
from .models import AchievementRecord, ApprovedSkill, Comment, SocialLink, StudentSkill


class LandingView(TemplateView):
    template_name = "landing.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["recent"] = (AchievementRecord.objects.filter(student__is_public=True)
                         .select_related("student", "student__user").order_by("-created_at")[:3])
        ctx["numbers"] = {"students": StudentProfile.objects.count(),
                          "achievements": AchievementRecord.objects.count(),
                          "skills": ApprovedSkill.objects.filter(is_active=True).count()}
        ctx["samples"] = (StudentProfile.objects.filter(is_public=True)
                          .annotate(n=Count("achievements")).filter(n__gt=0).order_by("-n")[:6])
        return ctx


class ProfileRequiredMixin(LoginRequiredMixin):
    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not hasattr(request.user, "studentprofile"):
            messages.info(request, "Set up your student profile first.")
            return redirect("accounts:profile")
        return super().dispatch(request, *args, **kwargs)


class FeedView(ProfileRequiredMixin, ListView):
    """Newest achievements from students with public profiles, Facebook-style."""
    template_name = "feed.html"
    context_object_name = "posts"
    paginate_by = 10

    def get_queryset(self):
        comments = Comment.objects.select_related("author", "author__user").order_by("created_at")
        return (AchievementRecord.objects.filter(student__is_public=True)
                .select_related("student", "student__user")
                .prefetch_related(Prefetch("comments", queryset=comments)).order_by("-created_at"))

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["show_comments"] = True
        ctx["page_param"] = self.request.GET.get("page", "")
        return ctx


class OwnedMixin(ProfileRequiredMixin):
    """Object-level authorization: every query is scoped to the logged-in student (others get a 404)."""
    label = ""
    success_url = reverse_lazy("records:dashboard")

    def get_queryset(self):
        return self.model.objects.filter(student=self.request.user.studentprofile)


class OwnedFormMixin(OwnedMixin):
    template_name = "form.html"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        if kwargs.get("instance") is None:  # create: bind owner BEFORE validation so model.clean() can use it
            kwargs["instance"] = self.model(student=self.request.user.studentprofile)
        return kwargs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(form_title=("Edit " if self.object else "Add ") + self.label, submit_label="Save",
                   back_url=self.success_url)
        return ctx

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, f"{self.label.capitalize()} saved.")
        return response


class OwnedDeleteMixin(OwnedMixin):
    template_name = "confirm_delete.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(label=self.label, back_url=self.success_url)
        return ctx

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, f"{self.label.capitalize()} deleted.")
        return response


def crud(model, form, label):
    base = {"model": model, "label": label}
    return (type(f"{model.__name__}Create", (OwnedFormMixin, CreateView), {**base, "form_class": form}),
            type(f"{model.__name__}Update", (OwnedFormMixin, UpdateView), {**base, "form_class": form}),
            type(f"{model.__name__}Delete", (OwnedDeleteMixin, DeleteView), base))


AchievementCreate, AchievementUpdate, AchievementDelete = crud(AchievementRecord, AchievementForm, "achievement")
SkillCreate, SkillUpdate, SkillDelete = crud(StudentSkill, StudentSkillForm, "skill")
LinkCreate, LinkUpdate, LinkDelete = crud(SocialLink, SocialLinkForm, "link")


class DashboardView(ProfileRequiredMixin, TemplateView):
    template_name = "dashboard.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        p = self.request.user.studentprofile
        counts = dict(p.achievements.values_list("category").annotate(n=Count("id")))
        ctx.update(
            profile=p,
            achievements=p.achievements.all(),
            skills=p.student_skills.select_related("skill").order_by("skill__category", "skill__name"),
            links=p.links.all(),
            category_counts=[(label, counts.get(value, 0)) for value, label in AchievementRecord.Category.choices],
            total=sum(counts.values()),
        )
        return ctx


def public_profile(request, username):
    profile = get_object_or_404(StudentProfile.objects.select_related("user"), user__username=username)
    if not (profile.is_public or (request.user.is_authenticated and request.user.pk == profile.user_id)):
        raise Http404
    records = list(profile.achievements.all())
    groups = [(label, [r for r in records if r.category == value]) for value, label in AchievementRecord.Category.choices]
    return render(request, "public_profile.html", {
        "profile": profile,
        "groups": [(label, rs) for label, rs in groups if rs],
        "skills": profile.student_skills.select_related("skill").order_by("skill__category", "skill__name"),
        "links": profile.links.all(),
        "is_owner": request.user.is_authenticated and request.user.pk == profile.user_id,
    })


def _back_to_post(request, post_pk):
    page = request.POST.get("page", "")
    query = f"?page={page}" if page.isdigit() else ""  # only digits: no open redirect
    return redirect(f"{reverse('records:feed')}{query}#post-{post_pk}")


@login_required
@require_POST
def comment_add(request, pk):
    me = getattr(request.user, "studentprofile", None)
    if me is None:
        return redirect("accounts:profile")
    post = get_object_or_404(AchievementRecord.objects.select_related("student"), pk=pk)
    if not (post.student.is_public or post.student_id == me.pk):
        raise Http404
    form = CommentForm(request.POST, instance=Comment(post=post, author=me))
    if form.is_valid():
        form.save()
    else:
        messages.error(request, "Comment not posted: " + " ".join(form.errors.get("text", ["invalid."])))
    return _back_to_post(request, post.pk)


@login_required
@require_POST
def comment_delete(request, pk):
    me = getattr(request.user, "studentprofile", None)
    if me is None:
        raise Http404
    comment = get_object_or_404(Comment.objects.select_related("post"), pk=pk)
    if me.pk not in (comment.author_id, comment.post.student_id):  # commenter or post owner only
        raise Http404
    post_pk = comment.post_id
    comment.delete()
    messages.success(request, "Comment deleted.")
    return _back_to_post(request, post_pk)
