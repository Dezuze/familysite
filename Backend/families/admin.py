from django.contrib import admin
from django.db.models import Count
from django.utils.html import format_html
from unfold.admin import ModelAdmin

from . import models


def _render_avatar(file_field, label="Photo"):
    if file_field and getattr(file_field, "name", None):
        try:
            if file_field.storage.exists(file_field.name):
                return format_html(
                    '<img src="{}" alt="{}" style="width:36px;height:36px;object-fit:cover;border-radius:9999px;border:1px solid #cbd5e1;" />',
                    file_field.url,
                    label,
                )
        except Exception:
            pass
    return format_html(
        '<span style="display:inline-flex;align-items:center;justify-content:center;width:36px;height:36px;border-radius:9999px;background:#e2e8f0;color:#475569;font-size:12px;font-weight:700;">{}</span>',
        (label or "?")[0].upper(),
    )


@admin.register(models.Family)
class FamilyAdmin(ModelAdmin):
    list_display = ("member_no", "sl_no", "branch", "member_count", "phone", "created_at")
    list_filter = ("branch",)
    search_fields = ("member_no", "sl_no", "branch", "address", "phone", "email")
    ordering = ("branch", "member_no")

    fieldsets = (
        ("Family Identity", {"fields": (("member_no", "sl_no"), "branch")}),
        ("Contact & Notes", {"fields": (("phone", "email"), "address", "notes")}),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_member_count=Count("members"))

    @admin.display(description="Members", ordering="_member_count")
    def member_count(self, obj):
        return obj._member_count


@admin.register(models.FamilyMember)
class FamilyMemberAdmin(ModelAdmin):
    list_display = (
        "avatar_thumb",
        "name",
        "member_id",
        "branch",
        "family",
        "gender",
        "date_of_birth",
        "is_deceased",
        "is_independent",
    )
    list_display_links = ("avatar_thumb", "name")
    list_filter = ("branch", "gender", "is_deceased", "is_independent", "blood_group", "family")
    search_fields = ("name", "name_ml", "nickname", "member_id", "temp_member_id", "family_name", "phone_no", "email_id", "branch")
    filter_horizontal = ("parents",)
    readonly_fields = ("photo_preview",)
    ordering = ("name",)

    tabs = [
        ("Identity & Family", ["identity_tab"]),
        ("Dates & Milestones", ["dates_tab"]),
        ("Contact & Career", ["contact_tab"]),
        ("Tree Links & Media", ["links_tab"]),
    ]

    fieldsets = (
        (
            "Identity & Family",
            {
                "classes": ["unfold-tab", "unfold-identity_tab"],
                "fields": (
                    ("name", "name_ml"),
                    ("nickname", "gender"),
                    ("member_id", "generation"),
                    ("family", "branch"),
                    ("family_name", "relation"),
                    "committee_role",
                ),
            },
        ),
        (
            "Dates & Milestones (Used for Automated Celebration Posters)",
            {
                "classes": ["unfold-tab", "unfold-dates_tab"],
                "description": "Date of Birth, Wedding Anniversary, and Date of Death automatically trigger daily 00:05 IST celebration & remembrance posters.",
                "fields": (
                    ("date_of_birth", "age"),
                    ("wedding_anniversary", "blood_group"),
                    ("is_deceased", "date_of_death"),
                ),
            },
        ),
        (
            "Contact, Career & Bio",
            {
                "classes": ["unfold-tab", "unfold-contact_tab"],
                "fields": (
                    ("phone_no", "email_id"),
                    "church_parish",
                    "address_if_different",
                    ("education", "occupation"),
                    "place_of_work",
                    "bio",
                ),
            },
        ),
        (
            "Tree Links & Media",
            {
                "classes": ["unfold-tab", "unfold-links_tab"],
                "fields": (
                    "photo_preview",
                    "photo",
                    "parents",
                    ("is_independent", "created_by"),
                    "temp_member_id",
                ),
            },
        ),
    )

    @admin.display(description="Photo")
    def avatar_thumb(self, obj):
        return _render_avatar(obj.photo, obj.name)

    @admin.display(description="Current Photo Preview")
    def photo_preview(self, obj):
        if obj and obj.photo and getattr(obj.photo, "name", None):
            try:
                if obj.photo.storage.exists(obj.photo.name):
                    return format_html(
                        '<img src="{}" alt="{}" style="max-height:140px;border-radius:12px;border:1px solid #cbd5e1;" />',
                        obj.photo.url,
                        obj.name,
                    )
            except Exception:
                pass
        return "No photo uploaded yet."

    def formfield_for_dbfield(self, db_field, **kwargs):
        from profiles.models import CommunityRole

        if db_field.name == "committee_role":
            roles = CommunityRole.objects.filter(is_active=True).order_by("priority", "name")
            choices = [(role.name, role.name) for role in roles]
            from django.forms import Select

            kwargs["widget"] = Select(choices=[("", "---------")] + choices)
            kwargs["required"] = False
        return super().formfield_for_dbfield(db_field, **kwargs)


@admin.register(models.Relationship)
class RelationshipAdmin(ModelAdmin):
    list_display = ("id", "from_member", "relation_type", "to_member", "is_inferred")
    list_filter = ("relation_type", "is_inferred")
    search_fields = ("from_member__name", "to_member__name", "from_member__member_id", "to_member__member_id")
    autocomplete_fields = ("from_member", "to_member")
    ordering = ("-id",)


@admin.register(models.DeceasedMember)
class DeceasedMemberAdmin(ModelAdmin):
    list_display = ("name", "family", "relation", "age_at_death", "date_of_death")
    list_filter = ("family",)
    search_fields = ("name",)


@admin.register(models.FamilyCommitteeMember)
class FamilyCommitteeMemberAdmin(ModelAdmin):
    list_display = (
        "synced_photo_thumb",
        "name",
        "role_title",
        "category",
        "term_label",
        "member",
        "display_order",
        "is_active",
    )
    list_display_links = ("synced_photo_thumb", "name")
    list_filter = ("term_label", "category", "is_active")
    search_fields = ("name", "role_title", "member_code", "phone_no", "email_id", "member__name")
    autocomplete_fields = ("member",)
    ordering = ("term_label", "category", "display_order", "name")

    fieldsets = (
        (
            "Role & Term",
            {
                "fields": (
                    ("term_label", "category"),
                    ("role_title", "display_order"),
                    "is_active",
                )
            },
        ),
        (
            "Member Identity & Tree Photo Sync",
            {
                "description": "Select a matching Family Tree Member below to automatically sync their Family Tree profile photo and contact details onto /committee.",
                "fields": (
                    ("name", "member"),
                    ("member_code", "house_name"),
                    ("phone_no", "email_id"),
                    "photo",
                ),
            },
        ),
    )

    @admin.display(description="Photo")
    def synced_photo_thumb(self, obj):
        if obj.member and obj.member.photo:
            return _render_avatar(obj.member.photo, obj.name)
        return _render_avatar(obj.photo, obj.name)
