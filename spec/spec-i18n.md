# 🌍 SPECS: Multilingual Support — PL / DE / UK (`spec-i18n.md`)

> **Sub-phase of Phase 2 (Django Core):** Full native Django internationalization (`PL` default, `DE` on `/de/`, `UK` on `/uk/`).

---

## 1. Architecture

1. **URL Routing (`i18n_patterns`):**
   * Polish (`pl`, default): `/` (`prefix_default_language=False`)
   * German (`de`): `/de/`
   * Ukrainian (`uk`): `/uk/`
   * Language switcher endpoint: `POST /i18n/setlang/` (`django.views.i18n.set_language`) with CSRF token and `next` redirect.
2. **Static UI Translations (`LOCALE_PATHS = [BASE_DIR / "locale"]`):**
   * All template strings wrapped in `{% trans "..." %}` (`{% load i18n %}`).
   * Compiled binary catalogs committed in `back/locale/de/LC_MESSAGES/django.mo` and `back/locale/uk/LC_MESSAGES/django.mo` (zero runtime GNU `gettext` dependency in Docker/Windows).
3. **Dynamic DB Content (`django-modeltranslation`):**
   * All dynamic models (`Cabin`, `Addon`, `SeasonPrice`, `Attraction`, `HeroSlide`, `SiteSettings`) expose `[pl]`, `[de]`, `[uk]` fields in `/backstage/` with automatic fallback to Polish (`pl`).
