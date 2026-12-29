# 📜 SPECS: Glinna przy Puszczy Bukowej — Specification Index

> **Project:** Official website, interactive territory map, and online booking platform for **Glinna przy Puszczy Bukowej** (Lake Glinna, Puszcza Bukowa, West Pomeranian Voivodeship, Poland).
> **Backend Stack:** Python 3.12+, **Pure Django 5.2+** (Class-Based Views + lightweight JSON endpoints for map/calendar availability), `psycopg[binary]`, `django-modeltranslation`, `ReportLab Platypus` (PDF Vouchers), `Stripe` (BLIK / Przelewy24 / Cards), `dj-database-url`, `whitenoise`, `uv`, `Ruff`.
> **Database & Media:** PostgreSQL + Railway Volume (`/app/media`) in production; portable to any external VPS/hosting. SQLite allowed strictly for local development.
> **Frontend Stack:** Semantic HTML5, Pure SCSS (True BEM Nesting, `px` only, zero UI/animation libraries), Native Vanilla JS. See `../front/FRONTEND_SPECS.md`.
> **Languages:** Polish (`pl`, default) + German (`de`) + Ukrainian (`uk`) via Django `locale` & `django-modeltranslation`.

---

## 🗂️ Specification Map (`spec/`)

Agents must read **only** the specifications relevant to the current task:

| File | When to Read |
| :--- | :--- |
| [../front/FRONTEND_SPECS.md](../front/FRONTEND_SPECS.md) | Frontend layout, SCSS/BEM rules, Dark/Light theme, `<head>`, Hero slider, CSS Scroll-Driven animations |
| [spec-models.md](spec-models.md) | Dynamic DB models (`Cabin`, `Addon`, `SeasonPrice`, `Attraction`, `HeroSlide`, `Reservation`, `EmailOutbox`), migrations, `django-modeltranslation` |
| [spec-reservations.md](spec-reservations.md) | Interactive territory map booking, manual selection, anti-overbooking (`select_for_update()`), add-ons, lifecycle, PDF Voucher, Stripe (BLIK/P24) |
| [spec-roles-rbac.md](spec-roles-rbac.md) | 4-actor RBAC (`Visitor`, `Guest`, `Owner/Manager`, `Superadmin`), `/owner/` portal, `/backstage/`, GDPR account deletion |
| [spec-mail.md](spec-mail.md) | Brevo HTTPS email transport, `EmailOutbox`, all email triggers (Site, Manager, Admin, Stripe, 15-min OTP) |
| [spec-i18n.md](spec-i18n.md) | Multilingual PL / DE / UK (`i18n_patterns`, `/i18n/setlang/`, `.po`/`.mo`, `django-modeltranslation`) |
| [spec-security-infra.md](spec-security-infra.md) | Security controls, Google Password Manager compatibility, EmailOutbox, Railway + external hosting portability, deployment checks |
| [spec-roadmap.md](spec-roadmap.md) | Phased iterative plan from raw frontend to production launch |

---

## ⚙️ Core Workflow Rules

1. **Frontend-first, then Django integration:** Build and approve raw static pages with modern CSS animations in `front/` first, then integrate seamlessly into `back/` Django templates.
2. **100% Dynamic Content:** Cabins, prices, add-ons, attractions, and hero slides are database-driven so the owner can expand (e.g., beyond the initial 4 cabins) and update content without touching code.
3. **Mandatory STOP-gate:** Every iteration ends with tests + linter (`uv run ruff check .`) + Pre-PR self-review, followed by **STOP** awaiting explicit user approval.
