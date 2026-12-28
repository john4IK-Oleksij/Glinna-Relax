"""Dynamic content models for Glinna przy Puszczy Bukowej."""

from __future__ import annotations

import uuid
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Q

MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024


def validate_image_size(value: object) -> None:
    size = getattr(value, "size", 0)
    if size and size > MAX_IMAGE_SIZE_BYTES:
        raise ValidationError("Maksymalny rozmiar obrazu to 5 MB.")


class Cabin(models.Model):
    """Dynamic accommodation unit (initially 5 cabins, expandable without code edits)."""

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    slug = models.SlugField(max_length=160, unique=True)
    name = models.CharField(max_length=160)
    short_description = models.CharField(max_length=320)
    full_description = models.TextField(blank=True)
    rooms_count = models.PositiveSmallIntegerField(default=2, validators=[MinValueValidator(1)])
    max_guests = models.PositiveSmallIntegerField(default=4, validators=[MinValueValidator(1)])
    base_price_per_night = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    has_private_balia = models.BooleanField(default=False)
    map_pin_id = models.CharField(max_length=64, unique=True, null=True, blank=True)
    cover_image = models.ImageField(
        upload_to="cabins/%Y/%m/",
        blank=True,
        validators=[validate_image_size],
    )
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name = "Domek"
        verbose_name_plural = "Domki"
        constraints = [
            models.CheckConstraint(
                condition=Q(base_price_per_night__gt=Decimal("0.00")),
                name="cabin_price_positive",
            ),
            models.CheckConstraint(condition=Q(rooms_count__gte=1), name="cabin_rooms_gte_1"),
            models.CheckConstraint(condition=Q(max_guests__gte=1), name="cabin_guests_gte_1"),
        ]

    def __str__(self) -> str:
        return self.name


class CabinImage(models.Model):
    """Gallery images attached to a specific cabin."""

    cabin = models.ForeignKey(Cabin, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="cabins/gallery/%Y/%m/", validators=[validate_image_size])
    alt_text = models.CharField(max_length=200, blank=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "id"]
        verbose_name = "Slajd Hero"
        verbose_name_plural = "Slajdy Hero"

    def __str__(self) -> str:
        return f"{self.cabin.name} — #{self.pk}"


class Addon(models.Model):
    """Bookable extras: territory-shared (Sauna, Kajaki) or cabin-specific (Private Balia)."""

    class Scope(models.TextChoices):
        TERRITORY_SHARED = "territory_shared", "Wspólny na terenie"
        CABIN_SPECIFIC = "cabin_specific", "Przypisany do wybranych domków"

    class PricingType(models.TextChoices):
        PER_STAY = "per_stay", "Za pobyt"
        PER_NIGHT = "per_night", "Za dobę"
        PER_HOUR = "per_hour", "Za godzinę"

    slug = models.SlugField(max_length=120, unique=True)
    name = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    scope = models.CharField(max_length=32, choices=Scope.choices, default=Scope.TERRITORY_SHARED)
    allowed_cabins = models.ManyToManyField(Cabin, blank=True, related_name="specific_addons")
    pricing_type = models.CharField(
        max_length=20,
        choices=PricingType.choices,
        default=PricingType.PER_STAY,
    )
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Dodatek"
        verbose_name_plural = "Dodatki"
        constraints = [
            models.CheckConstraint(
                condition=Q(price__gte=Decimal("0.00")),
                name="addon_price_non_negative",
            ),
        ]

    def is_available_for_cabin(self, cabin: Cabin) -> bool:
        if not self.is_active:
            return False
        if self.scope == self.Scope.TERRITORY_SHARED:
            return True
        return self.allowed_cabins.filter(pk=cabin.pk).exists()

    def __str__(self) -> str:
        return self.name


class SeasonPrice(models.Model):
    """Dynamic seasonal price overrides per cabin."""

    cabin = models.ForeignKey(Cabin, on_delete=models.CASCADE, related_name="season_prices")
    season_name = models.CharField(max_length=120)
    start_date = models.DateField()
    end_date = models.DateField()
    price_per_night = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )

    class Meta:
        ordering = ["start_date"]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__gte=F("start_date")),
                name="season_end_gte_start",
            ),
            models.CheckConstraint(
                condition=Q(price_per_night__gt=Decimal("0.00")),
                name="season_price_positive",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.cabin.name}: {self.season_name} ({self.price_per_night} PLN)"


class Attraction(models.Model):
    """Dynamic sticky sections (01–05) and their detail pages."""

    slug = models.SlugField(max_length=160, unique=True)
    section_number = models.CharField(max_length=8)
    tag = models.CharField(max_length=80, blank=True)
    title = models.CharField(max_length=200)
    short_description = models.TextField()
    full_description = models.TextField(blank=True)
    cover_image = models.ImageField(
        upload_to="attractions/%Y/%m/",
        blank=True,
        validators=[validate_image_size],
    )
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "section_number"]
        verbose_name = "Atrakcja"
        verbose_name_plural = "Atrakcje"

    def __str__(self) -> str:
        return f"{self.section_number} — {self.title}"


class HeroSlide(models.Model):
    """Dynamic fullscreen Hero background slides."""

    image = models.ImageField(upload_to="hero/%Y/%m/", validators=[validate_image_size])
    alt_text = models.CharField(max_length=200)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "id"]
        verbose_name = "Slajd Hero"
        verbose_name_plural = "Slajdy Hero"

    def __str__(self) -> str:
        return self.alt_text


class SiteSettings(models.Model):
    """Singleton-style dynamic site settings managed by the Owner."""

    hero_eyebrow = models.CharField(max_length=120, default="Natura 2000 • Jezioro Glinna")
    hero_title = models.CharField(max_length=200, default="Glinna przy Puszczy Bukowej")
    hero_description = models.TextField(
        default=(
            "Kameralne domki z dwoma pokojami tuż nad jeziorem. "
            "Podgrzewana balia, sauna, ognisko oraz kajaki i katamarany."
        ),
    )
    contact_phone = models.CharField(max_length=40, default="+48 501 067 881")
    contact_email = models.EmailField(default="kontakt@glinna-relax.pl")
    address = models.CharField(
        max_length=240,
        default="Glinna, gmina Stare Czarnowo, woj. zachodniopomorskie",
    )
    instagram_url = models.URLField(blank=True)
    maps_embed_url = models.URLField(blank=True)

    class Meta:
        verbose_name = "Ustawienia strony"
        verbose_name_plural = "Ustawienia strony"

    def __str__(self) -> str:
        return self.hero_title
