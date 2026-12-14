from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline

from .models import Media, Post


class MediaInline(TabularInline):
    model = Media
    extra = 1
    fields = ("media_type", "media_url", "caption", "uploader")
    autocomplete_fields = ("uploader",)


@admin.register(Post)
class PostAdmin(ModelAdmin):
    list_display = ("title", "post_type", "creator", "visibility", "is_auto_generated", "is_kudumbayogam", "event_date", "created_at")
    list_filter = ("post_type", "visibility", "is_auto_generated", "is_kudumbayogam", "created_at")
    search_fields = ("title", "description", "location", "creator__name")
    autocomplete_fields = ("creator",)
    ordering = ("-created_at",)
    inlines = [MediaInline]

    fieldsets = (
        ("Article Content", {"fields": ("creator", "title", "description", ("post_type", "visibility"))}),
        ("Event & Flags", {"fields": (("location", "event_date"), ("is_kudumbayogam", "is_auto_generated"))}),
    )


@admin.register(Media)
class MediaAdmin(ModelAdmin):
    list_display = ("id", "uploader", "post", "media_type", "caption", "uploaded_at")
    list_filter = ("media_type", "is_personal_gallery", "uploaded_at")
    search_fields = ("media_type", "caption", "post__title", "uploader__name")
    autocomplete_fields = ("uploader",)
    readonly_fields = ("uploaded_at",)

    fieldsets = (
        (None, {"fields": (("uploader", "post"), ("media_type", "media_url"), "caption", "is_personal_gallery", "uploaded_at")}),
    )
