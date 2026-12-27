# 🗺️ ROADMAP: Glinna przy Puszczy Bukowej (`spec-roadmap.md`)

> **Methodology:** Iterative development with mandatory **STOP-gate** and user approval between every iteration.

---

## 📌 Progress Overview

- [ ] **Phase 1 (Frontend):** Raw static pages in `front/` (`index.html`, detail pages `01–04`, `login.html`, `404/500`), pure SCSS (True BEM, `px`), Dark/Light theme, Hero vertical slider, modern CSS Scroll-Driven animations.
- [ ] **Phase 2 (Django Core & Dynamic Models):** Initialize `back/` with Pure Django 5.2+ (`uv`, `Ruff`, PostgreSQL-ready), integrate `front/` templates, implement dynamic models (`Cabin`, `Addon`, `SeasonPrice`, `Attraction`, `HeroSlide`, `SiteSettings`) + `django-modeltranslation` (`pl`/`de`/`uk`).
- [ ] **Phase 3 (Auth & RBAC):** 4-actor RBAC (`Visitor`, `Guest`, `Owner`, `Superadmin` at `/backstage/`), Guest cabinet (`/account/`), Google Password Manager ready forms, GDPR account deletion.
- [ ] **Phase 4 (Interactive Territory Map & Reservations):** Integrate user-provided territory map, availability JSON endpoint, manual selection, `select_for_update()` anti-overbooking, add-on validation, `expire_reservations`.
- [ ] **Phase 5 (Owner Portal, EmailOutbox & PDF Vouchers):** Owner portal (`/owner/`) with territory map & manual bookings/blocks, `EmailOutbox` (Brevo/Gmail SMTP), ReportLab Platypus PDF Booking Voucher attached to confirmation emails.
- [ ] **Phase 6 (Online Payments — Stripe BLIK & Przelewy24):** Stripe Checkout integration for deposits/full payments (`card`, `blik`, `p24`), verified idempotent webhooks, automatic confirmation + voucher dispatch.
- [ ] **Phase 7 (Instagram Feed, Google Integrations & Production Deploy):** Live Instagram feed integration, Google Maps / Analytics / Search Console hooks, full security audit (`manage.py check --deploy`), Railway PostgreSQL + Volume deployment.
