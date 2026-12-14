from django.contrib import admin, messages
from django.contrib.admin.sites import NotRegistered
from django.contrib.auth import admin as auth_admin
from django.contrib.auth.forms import SetPasswordForm
from django.shortcuts import redirect, render
from django.urls import path, reverse
from django.utils.html import format_html
from unfold.admin import ModelAdmin

from .models import ClaimToken, InviteToken, User

# Unregister any existing registration for the User model (prevents duplicate links)
try:
    admin.site.unregister(User)
except NotRegistered:
    pass


@admin.register(User)
class UserAdmin(auth_admin.UserAdmin, ModelAdmin):
    list_display = (
        "username",
        "email",
        "member",
        "is_active",
        "is_staff",
        "is_superuser",
        "change_password_link",
    )
    autocomplete_fields = ("member",)
    search_fields = ("username", "email", "member__name")
    list_filter = ("is_active", "is_staff", "is_superuser")
    ordering = ("username",)

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                "<int:user_id>/set-password/",
                self.admin_site.admin_view(self.user_set_password_view),
                name="accounts_user_set_password",
            ),
        ]
        return custom_urls + urls

    def user_set_password_view(self, request, user_id):
        user = User.objects.filter(pk=user_id).first()
        if not user:
            messages.error(request, "User not found.")
            return redirect("..")

        if request.method == "POST":
            form = SetPasswordForm(user, request.POST)
            if form.is_valid():
                form.save()
                messages.success(request, f"Password updated for {user.username}.")
                return redirect("admin:accounts_user_changelist")
        else:
            form = SetPasswordForm(user)

        context = {
            **self.admin_site.each_context(request),
            "title": f"Set password for {user.username}",
            "form": form,
            "opts": self.model._meta,
            "original": user,
        }
        return render(request, "admin/auth/user/change_password.html", context)

    @admin.display(description="Password")
    def change_password_link(self, obj):
        try:
            url = reverse("admin:accounts_user_set_password", args=[obj.pk])
            return format_html(
                '<a class="inline-flex items-center rounded-md bg-primary-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-primary-700" href="{}">Set password</a>',
                url,
            )
        except Exception:
            return ""


@admin.register(InviteToken)
class InviteTokenAdmin(ModelAdmin):
    list_display = ("token", "member", "is_used", "created_at")
    list_filter = ("is_used", "created_at")
    search_fields = ("token", "member__name")
    autocomplete_fields = ("member",)
    readonly_fields = ("token", "created_at")


@admin.register(ClaimToken)
class ClaimTokenAdmin(ModelAdmin):
    list_display = ("token", "profile", "username", "created_by", "is_claimed", "created_at")
    list_filter = ("is_claimed", "created_at")
    readonly_fields = ("token", "created_at")
    autocomplete_fields = ("profile",)
    search_fields = ("username", "profile__name", "token")
