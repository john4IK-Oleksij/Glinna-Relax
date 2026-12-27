# 🗄️ SPECS: Dynamic Data Models (`spec-models.md`)

> **Design Principle:** Maximum dynamism. Cabins, amenities, seasonal prices, attractions, gallery slides, and site contacts are stored in PostgreSQL with `django-modeltranslation` (`pl` default, `de`, `uk`) so the Owner can manage and expand the property (initially 4 cabins, 1 shared sauna, 1 private balia) without code edits.

---

## 1. Core Content Models (`catalog` app)

### 1.1. `Cabin` (Dynamic Accommodation Units)
* `public_id`: `UUIDField(default=uuid.uuid4, unique=True, editable=False)`
* `slug`: `SlugField(max_length=160, unique=True)` — public URL `/domki/<slug>/`
* `name` *(translated: `pl`, `de`, `uk`)*: e.g., `"Domek 1 — Sosnowy"`
* `short_description`, `full_description` *(translated)*
* `rooms_count`: `PositiveSmallIntegerField(default=2)`
* `max_guests`: `PositiveSmallIntegerField(default=4)`
* `base_price_per_night`: `DecimalField(max_digits=10, decimal_places=2)` (`MinValueValidator(Decimal("0.01"))`)
* `has_private_balia`: `BooleanField(default=False)` — marks cabins that include/support a private heated hot tub
* `map_pin_id`: `CharField(max_length=64, unique=True, blank=True)` — links this cabin to its interactive SVG/HTML pin on the territory map
* `cover_image`: `ImageField(upload_to="cabins/%Y/%m/")` (JPEG/PNG/WebP, max 5 MB)
* `is_active`: `BooleanField(default=True)` — allows Owner to add Cabin #5, #6, etc. or temporarily hide a cabin
* `sort_order`: `PositiveSmallIntegerField(default=0)`
* **DB Constraints:** `base_price_per_night > 0`, `max_guests >= 1`, `rooms_count >= 1`.

### 1.2. `CabinImage`
* `cabin`: `ForeignKey(Cabin, on_delete=models.CASCADE, related_name="images")`
* `image`: `ImageField(upload_to="cabins/gallery/%Y/%m/")`
* `alt_text` *(translated)*
* `sort_order`: `PositiveSmallIntegerField(default=0)`

### 1.3. `Addon` (Bookable Extras: Balia, Sauna, Kajaki, Katamarany)
* `slug`: `SlugField(unique=True)`
* `name`, `description` *(translated)*
* `scope`: `TextChoices` — `TERRITORY_SHARED` (e.g., 1 shared sauna, kayaks, catamarans) or `CABIN_SPECIFIC` (e.g., heated balia available only at specific cabins)
* `allowed_cabins`: `ManyToManyField(Cabin, blank=True)` — used when `scope == CABIN_SPECIFIC`
* `pricing_type`: `TextChoices` — `PER_STAY`, `PER_NIGHT`, `PER_HOUR`
* `price`: `DecimalField(max_digits=10, decimal_places=2)` (`>= 0`)
* `is_active`: `BooleanField(default=True)`

### 1.4. `SeasonPrice` (Dynamic Seasonal Pricing)
* `cabin`: `ForeignKey(Cabin, on_delete=models.CASCADE, related_name="season_prices")`
* `season_name` *(translated)*: e.g., `"Sezon wysoki"`, `"Weekend majowy"`
* `start_date`, `end_date`: `DateField`
* `price_per_night`: `DecimalField(max_digits=10, decimal_places=2)` (`> 0`)
* **DB Constraint:** `end_date >= start_date`, `price_per_night > 0`.

### 1.5. `Attraction` & `HeroSlide` & `SiteSettings`
* **`Attraction`**: Dynamic cards for sticky sections (`01–04`) and detail pages (`slug`, `section_number`, `title`, `short_description`, `full_description`, `cover_image`, `is_active`, `sort_order`).
* **`HeroSlide`**: Dynamic fullscreen Hero slides (`image`, `alt_text`, `sort_order`, `is_active`) — title/description stay unified via `SiteSettings`.
* **`SiteSettings`** (singleton model): Hero `h1` & subtitle *(translated)*, contact phone, email, address, Google Maps embed coordinates, Instagram handle/feed URL.

---

## 2. Reservation & Outbox Models (`reservations` & `notifications` apps)

### 2.1. `Reservation`
* `public_id`: `UUIDField(default=uuid.uuid4, unique=True, editable=False)` — never expose sequential integer IDs in URLs.
* `reference_code`: `CharField(max_length=20, unique=True)` — human-readable booking code (e.g., `GLN-2026-8F4A`).
* `cabin`: `ForeignKey(Cabin, on_delete=models.PROTECT, related_name="reservations")`
* `guest`: `ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)` — linked registered guest (nullable for manual Owner bookings).
* `guest_name`, `guest_email`, `guest_phone`: snapshot of guest contact details.
* `check_in`, `check_out`: `DateField` (`CheckConstraint`: `check_out > check_in`).
* `guests_count`: `PositiveSmallIntegerField` (`>= 1`).
* `addons`: `ManyToManyField(Addon, blank=True)`
* `status`: `TextChoices` — `PENDING`, `CONFIRMED`, `CANCELLED`, `EXPIRED`, `BLOCKED_BY_OWNER`
* `payment_status`: `TextChoices` — `UNPAID`, `DEPOSIT_PAID`, `FULLY_PAID`, `REFUNDED`
* `total_price`, `deposit_amount`: `DecimalField(max_digits=10, decimal_places=2)`
* `stripe_session_id`: `CharField(max_length=255, blank=True)`
* `expires_at`: `DateTimeField(null=True, blank=True)` — auto-expiration timestamp for unconfirmed/unpaid holds.
* `created_by_owner`: `BooleanField(default=False)` — distinguishes manual Owner/Manager bookings.
* `notes`: `TextField(blank=True)`
* `created_at`, `updated_at`: `DateTimeField(auto_now_add=True / auto_now=True)`.

### 2.2. `EmailOutbox`
* Reliable transactional email queue (adapted from `Savoure`): `recipient_email`, `subject`, `template_name`, `context_json`, `attachment_type` (e.g., `booking_voucher_pdf`), `reservation_id`, `status` (`PENDING`, `SENT`, `FAILED`), `attempts`, `last_error`, `created_at`, `sent_at`.
