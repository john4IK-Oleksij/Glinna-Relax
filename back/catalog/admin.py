"""Backstage admin registrations for dynamic catalog models."""

from django.contrib import admin
from modeltranslation.admin import TranslationAdmin

from .models import Addon, Attraction, Cabin, CabinImage, HeroSlide, SeasonPrice, SiteSettings


class CabinImageInline(admin.TabularInline):
    model = CabinImage
    extra = 1


class SeasonPriceInline(admin.TabularInline):
    model = SeasonPrice
    extra = 1


@admin.register(Cabin)
class CabinAdmin(TranslationAdmin):
    list_display = (
        "name",
        "rooms_count",
        "max_guests",
        "base_price_per_night",
        "has_private_balia",
        "is_active",
    )
    list_filter = ("is_active", "has_private_balia")
    prepopulated_fields = {"slug": ("name",)}
    inlines = [CabinImageInline, SeasonPriceInline]


@admin.register(Addon)
class AddonAdmin(TranslationAdmin):
    list_display = ("name", "scope", "pricing_type", "price", "is_active")
    list_filter = ("scope", "pricing_type", "is_active")
    prepopulated_fields = {"slug": ("name",)}
    filter_horizontal = ("allowed_cabins",)


@admin.register(Attraction)
class AttractionAdmin(TranslationAdmin):
    list_display = ("section_number", "title", "is_active", "sort_order")
    list_filter = ("is_active",)
    prepopulated_fields = {"slug": ("title",)}


@admin.register(HeroSlide)
class HeroSlideAdmin(TranslationAdmin):
    list_display = ("alt_text", "is_active", "sort_order")
    list_filter = ("is_active",)


@admin.register(SiteSettings)
class SiteSettingsAdmin(TranslationAdmin):
    list_display = ("hero_title", "contact_phone", "contact_email")
