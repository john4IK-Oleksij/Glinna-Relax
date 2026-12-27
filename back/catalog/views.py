"""Class-Based Views for public catalog pages."""

from __future__ import annotations

from typing import Any

from django.views.generic import DetailView, TemplateView

from .models import Addon, Attraction, Cabin, HeroSlide, SiteSettings


class HomeView(TemplateView):
    template_name = "catalog/home.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["site_settings"] = SiteSettings.objects.first()
        context["hero_slides"] = HeroSlide.objects.filter(is_active=True)
        context["attractions"] = Attraction.objects.filter(is_active=True)
        context["cabins"] = Cabin.objects.filter(is_active=True)
        context["addons"] = Addon.objects.filter(is_active=True)
        return context


class CabinDetailView(DetailView):
    model = Cabin
    template_name = "catalog/cabin_detail.html"
    context_object_name = "cabin"

    def get_queryset(self) -> Any:
        return Cabin.objects.filter(is_active=True)


class AttractionDetailView(DetailView):
    model = Attraction
    template_name = "catalog/attraction_detail.html"
    context_object_name = "attraction"

    def get_queryset(self) -> Any:
        return Attraction.objects.filter(is_active=True)
