from django.contrib import admin
from django.db.models import Count
from django.utils.html import format_html
from unfold.admin import ModelAdmin

from .models import CommunityRole, Gallery


@admin.register(Gallery)
class GalleryAdmin(ModelAdmin):
    list_display = ("media_thumb", "id", "media_type", "date", "description", "created_at")
    list_display_links = ("media_thumb", "id")
    list_filter = ("media_type", "date")
    search_fields = ("description",)
    ordering = ("-date", "-created_at")

    @admin.display(description="Preview")
    def media_thumb(self, obj):
        if obj.media_type == "image" and obj.image and getattr(obj.image, "name", None):
            try:
                if obj.image.storage.exists(obj.image.name):
                    return format_html(
                        '<img src="{}" alt="Gallery {}" style="width:44px;height:44px;object-fit:cover;border-radius:8px;border:1px solid #cbd5e1;" />',
                        obj.image.url,
                        obj.id,
                    )
            except Exception:
                pass
        return obj.media_type.upper()


@admin.register(CommunityRole)
class CommunityRoleAdmin(ModelAdmin):
    list_display = ("name", "priority", "can_manage_all", "assigned_members", "is_active", "created_at")
    list_filter = ("is_active", "can_manage_all")
    search_fields = ("name",)
    filter_horizontal = ("members",)
    ordering = ("priority", "name")

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_member_count=Count("members"))

    @admin.display(description="Members", ordering="_member_count")
    def assigned_members(self, obj):
        return obj._member_count
