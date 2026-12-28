# 🔐 SPECS: Roles, RBAC, Cabinets & Post-Login Routing (`spec-roles-rbac.md`)

---

## 1. Three Authenticated Roles (+ Anonymous Visitor)

Role assignment is performed exclusively by `ADMIN` via Django `/backstage/`. Neither `USER` nor `MANAGER` can elevate, demote, or assign roles.

| Role | Internal Code | Header Display | Post-Login Redirect | Capabilities |
| :--- | :--- | :--- | :--- | :--- |
| **Anonymous Visitor** | — | `Zaloguj / Rejestracja` | — | Browse public site, pricing, Instagram feed, territory map availability (read-only), register or log in. |
| **User** | `user` *(default)* | **`<First Name>`** *(e.g. `Petro`, no role word)* | Home page (`/`) | Own cabinet (`/account/`): active bookings + full history (`Oczekuje`, `Potwierdzono`, `Zrealizowano`, `Anulowano`), cancel own booking, download PDF Voucher (also sent to registration email on confirmation), view login/profile details, **change password**, GDPR account deletion (`RODO`). |
| **Manager** | `manager` | **`Manager <First Name>`** *(e.g. `Manager Marina`)* | Home page (`/`) | Manager cabinet (`/manager/`): view interactive territory map & calendar of free/occupied cabins, create & confirm phone bookings, edit occupied bookings for guest needs, block dates, change booking statuses (`PENDING`, `CONFIRMED`, `COMPLETED`, `CANCELLED`, `BLOCKED`). **Read-only** view of guests who made bookings (who is on the territory / who booked) — cannot edit guest personal data, cannot assign/change roles, cannot block/deactivate self. |
| **Admin (Tech-Admin)** | `admin` (`is_superuser`) | **`Backstage`** | `/backstage/` | Everything `MANAGER` can do + role assignment in `/backstage/` + technical diagnostics, `EmailOutbox` monitoring, error logs, and full two-way navigation (`/backstage/` ⇄ `/`). |

---

## 2. Registration, Login & Navigation Rules

1. **No `"Gość"` / `"Owner"` / `"Guest"` labels in UI:** Use neutral terms (`Zaloguj się`, `Rejestracja`, `<First Name>`, `Manager <First Name>`, `Backstage`).
2. **Visible Registration Link:** `/accounts/login/` always includes a clear link/button to `/accounts/register/`, and `/accounts/register/` links back to `/accounts/login/`.
3. **Post-Registration Flow:** Register ➔ browser/Google Password Manager offers to save credentials ➔ redirect to **Home page (`/`)** with `<First Name>` displayed in the sticky header.
4. **Two-Way Admin Navigation:** Logging in as `ADMIN` (via `/accounts/login/` or `/backstage/login/`) redirects directly to `/backstage/`. From `/backstage/`, `"Pokaż stronę"` opens `/` where the header shows **`Backstage`** linking back to `/backstage/`.

---

## 3. Security & Anti-IDOR Rules

1. **Non-standard admin path:** Django Admin is mounted strictly at `/backstage/` (never `/admin/`). Only `is_superuser=True` (`ADMIN`) can access `/backstage/`.
2. **Object-level ownership (IDOR/BOLA prevention):**
   * `/account/reservations/<public_id>/`, `/voucher/`, and `/cancel/` strictly filter by `guest=request.user` (unless `MANAGER` or `ADMIN`).
   * Direct access to another user's reservation returns `404`.
3. **Manager boundaries:**
   * `MANAGER` can read booking-guest contact info (`guest_name`, `guest_email`, `guest_phone`, dates) but has **zero write access** to `User` / `UserProfile` records or roles.
   * `MANAGER` cannot block, deactivate, or delete their own account.
4. **Mass Assignment protection:** Registration and profile forms explicitly whitelist editable fields; `role`, `is_staff`, `is_superuser`, `is_active` are never bindable from user input.
5. **Logout, Password Change & 15-min OTP Reset:**
   * Logout is strictly `POST`-only with CSRF.
   * Password change uses Django's `PasswordChangeView`.
   * Forgot Password uses a **6-digit single-use OTP** sent via email (`EmailOutbox`), valid for **15 minutes**, stored hashed in DB.
6. **Session Lifetime (8 Hours):** `SESSION_COOKIE_AGE = 28800` (8 hours) for `USER`, `MANAGER`, and `ADMIN` — expired sessions redirect to login.
7. **User Self-Cancellation & Popup Communication:**
   * `PENDING` (`Oczekuje`): user can cancel anytime.
   * `CONFIRMED` (`Potwierdzono`): user can cancel only up to **48 hours** before `check_in`; otherwise a popup banner directs them to contact the Manager.
   * All user feedback is rendered via sleek dismissible **popup/toast banners** (never native `alert()`).
   * **Mandatory Custom Confirmation Modal (No Silent Deletes):** Every destructive action (`Usuń konto (RODO)`, `Anuluj rezerwację`) MUST require explicit confirmation in a custom glassmorphic modal dialog warning the user about data/history loss (never native `confirm()`).
   * Header unauthenticated CTA: **`Login / Sign up`**. Unauthenticated booking saves draft dates/cabin in session and restores them after login/registration.
