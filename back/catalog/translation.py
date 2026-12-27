"""django-modeltranslation registrations for PL (default), DE, and UK."""

from modeltranslation.translator import TranslationOptions, register

from .models import Addon, Attraction, Cabin, CabinImage, HeroSlide, SeasonPrice, SiteSettings


@register(Cabin)
class CabinTranslationOptions(TranslationOptions):
    fields = ("name", "short_description", "full_description")


@register(CabinImage)
class CabinImageTranslationOptions(TranslationOptions):
    fields = ("alt_text",)


@register(Addon)
class AddonTranslationOptions(TranslationOptions):
    fields = ("name", "description")


@register(SeasonPrice)
class SeasonPriceTranslationOptions(TranslationOptions):
    fields = ("season_name",)


@register(Attraction)
class AttractionTranslationOptions(TranslationOptions):
    fields = ("tag", "title", "short_description", "full_description")


@register(HeroSlide)
class HeroSlideTranslationOptions(TranslationOptions):
    fields = ("alt_text",)


@register(SiteSettings)
class SiteSettingsTranslationOptions(TranslationOptions):
    fields = ("hero_eyebrow", "hero_title", "hero_description", "address")
