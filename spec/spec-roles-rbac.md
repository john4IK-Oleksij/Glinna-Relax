# 🔐 SPECS: Roles, RBAC & Account Access (`spec-roles-rbac.md`)

---

## 1. Four-Actor Model

| Role | Access Level | Capabilities |
| :--- | :--- | :--- |
| **1. Anonymous Visitor** | Public | Browse landing page, sticky sections `01–04`, detail pages, seasonal prices, Instagram feed, territory map availability (read-only), contact info. |
| **2. Guest (`GUEST`)** | `/account/` | Register & login (Google Password Manager friendly), book cabins + add-ons, view own reservation history, download own PDF Vouchers, cancel own pending/eligible reservations, GDPR account deletion (anonymization preserving financial records). |
| **3. Owner / Manager (`OWNER`)** | `/owner/` | Dedicated Owner Portal (never needs raw Django admin): view interactive territory map, confirm/cancel reservations, create manual phone bookings, block dates, manage dynamic `Cabin`, `Addon`, `SeasonPrice`, `Attraction`, and `HeroSlide` content. |
| **4. Superadmin (`SUPERADMIN`)** | `/backstage/` | Technical administrator (developer only). Created strictly via `createsuperuser`. Full Django admin access at non-standard `/backstage/` URL, including territory map overview, `EmailOutbox` monitoring, and system audit. |

---

## 2. Authorization & Anti-IDOR Rules

1. **Non-standard admin path:** Django Admin is mounted at `/backstage/` (never `/admin/`). Only `is_superuser=True` (`SUPERADMIN`) can access `/backstage/`.
2. **Object-level ownership checks (IDOR/BOLA prevention):**
   * Every `/account/reservations/<public_id>/` and `/voucher/` view filters strictly by `guest=request.user` (unless `request.user` is `OWNER` or `SUPERADMIN`).
   * Direct URL guessing with another guest's `public_id` must return `404` or `403`.
3. **Mass Assignment protection:**
   * Registration and profile forms explicitly whitelist editable fields (`first_name`, `last_name`, `email`, `phone`). `role`, `is_staff`, `is_superuser`, `is_active` are never bindable from user input.
4. **Logout safety:** Logout is strictly `POST`-only with CSRF protection.
5. **Login rate limiting:** Brute-force protection on `/accounts/login/` and `/backstage/login/`.
6. **Role-aware Header & Post-Login Routing:**
   * `Anonymous` ➔ `Zaloguj` (`/accounts/login/`)
   * `Guest` ➔ `Moje Konto` (`/account/`)
   * `Owner` ➔ `Panel Właściciela` (`/owner/`)
   * `Superadmin` ➔ `Backstage` (`/backstage/`)
