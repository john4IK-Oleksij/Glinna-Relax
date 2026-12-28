# 📅 SPECS: Reservations, Territory Map, Vouchers & Payments (`spec-reservations.md`)

> **Reference Pattern:** Interactive territory map selection inspired by `Savoure` (floor/territory map + manual selection by Guest + manual selection by Owner + Admin map view in `/backstage/`), combined with `Wine Vault`'s in-memory PDF certificate generation.

---

## 1. Interactive Territory Map & Selection Modes

The territory map asset (reference satellite & hand-drawn sketch archived in `spec/assets/territory-satellite.jpg` and `spec/assets/territory-sketch.jpg` — rotated 90° clockwise so Lake Glinna, pier, and boat are at the top/left; featuring 5 cabins connected by paths, shared sauna, grill zone, technical building, office, and parking `P`) displays all active cabins (`map_pin_id`) and key territory landmarks.

1. **Guest Mode (Public / Authenticated):**
   * Guest selects `check_in` and `check_out` dates.
   * Lightweight JSON endpoint (`GET /api/availability/?check_in=YYYY-MM-DD&check_out=YYYY-MM-DD`) returns each active cabin's status (`available` / `occupied`) and applicable add-ons.
   * Guest can click an available cabin directly on the **territory map** OR pick it from a **manual dropdown/list**.
   * Selecting a cabin dynamically enables/disables cabin-specific add-ons (e.g., private `Balia` is selectable only for cabins with `has_private_balia=True`; shared `Sauna` / `Kajaki` are selectable for all cabins).
2. **Manager Mode (`/manager/` cabinet):**
   * Views the interactive territory map and calendar of free & occupied cabins for any selected date range.
   * Can create **manual phone bookings**, **edit occupied bookings** for guest needs, **block dates** (`BLOCKED_BY_MANAGER`), and change reservation statuses (`PENDING`, `CONFIRMED`, `COMPLETED`, `CANCELLED`).
   * Can view a **read-only** list of guests who made bookings (to see who is on the territory / who booked), without permission to edit guest personal data, change roles, or block themselves.
3. **Admin / Tech-Admin Mode (`/backstage/`):**
   * Full read/write access to reservations, territory map overview, `EmailOutbox`, technical logs, and role assignment.

---

## 2. Anti-Overbooking & Concurrency Safety

All reservation creation and confirmation logic must live exclusively in `reservations/services.py`:
* Wrapped in `transaction.atomic()`.
* Acquires a row-level lock on the target cabin: `Cabin.objects.select_for_update().get(pk=cabin_id, is_active=True)`.
* Checks for any overlapping active reservation (`status__in=[PENDING, CONFIRMED, BLOCKED_BY_OWNER]` where `check_in < new_check_out` AND `check_out > new_check_in`).
* If overlap exists, raises a domain `CabinUnavailableError` (HTTP `409 Conflict` / clean form error) — never a raw 500 error.
* Validates `guests_count <= cabin.max_guests` and validates that every selected `Addon` is permitted for the chosen `Cabin`.

---

## 3. Reservation Lifecycle

```text
Guest submits booking
        │
        ▼
   [ PENDING ]  ──── (expires_at reached without confirmation/payment) ────► [ EXPIRED ]
        │
        ├── Owner confirms OR Stripe deposit webhook succeeds ──► [ CONFIRMED ]
        │                                                              │
        │                                                              ▼
        │                                                 EmailOutbox queues:
        │                                                 1. Guest confirmation + PDF Voucher
        │                                                 2. Owner notification
        │
        └── Guest or Owner cancels ──► [ CANCELLED ] (EmailOutbox notifies both parties)
```

* Management command `python manage.py expire_reservations` transitions expired `PENDING` bookings to `EXPIRED`, freeing the dates.

---

## 4. Branded PDF Booking Voucher (`ReportLab Platypus`)

* Generated on-the-fly in memory (`io.BytesIO`) — never persisted as clutter on disk.
* Includes:
  * Glinna przy Puszczy Bukowej logo & branding.
  * `reference_code`, Guest name, Cabin name, `check_in` / `check_out` dates, number of guests, selected add-ons (`Balia`, `Sauna`, `Kajaki`), total price, payment status.
  * Arrival instructions, address (Glinna, Puszcza Bukowa), and Owner contact phone.
* Automatically attached to the confirmation email via `EmailOutbox` and downloadable from the Guest's account (`/account/reservations/<public_id>/voucher/` — strictly IDOR-protected so only the owning Guest, Owner, or Superadmin can download it).

---

## 5. Online Payments — Stripe (BLIK / Przelewy24 / Cards)

Planned as a dedicated iteration (first-time payment integration):
* **Provider:** **Stripe Checkout** (native Polish support for **BLIK**, **Przelewy24 (P24)**, and Visa/Mastercard under one unified API).
* **Flow:**
  1. Server calculates `deposit_amount` (or full `total_price`) in `Decimal` PLN — never trust client-submitted amounts.
  2. Creates a Stripe Checkout Session with `payment_method_types=["card", "blik", "p24"]`, `client_reference_id=str(reservation.public_id)`, and `idempotency_key`.
  3. **Webhook (`POST /payments/stripe/webhook/`):**
     * Verifies `Stripe-Signature` header using `STRIPE_WEBHOOK_SECRET`.
     * Handles `checkout.session.completed` idempotently inside `transaction.atomic()` with `select_for_update()`.
     * Updates `payment_status = DEPOSIT_PAID` (or `FULLY_PAID`), sets `status = CONFIRMED`, and enqueues the PDF Voucher email via `transaction.on_commit()`.
* **Security:** All Stripe keys live strictly in environment variables (`STRIPE_PUBLIC_KEY`, `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`).
