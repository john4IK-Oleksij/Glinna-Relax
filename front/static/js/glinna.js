/**
 * Glinna przy Puszczy Bukowej — Native Vanilla JS (Zero external libraries)
 * Features: Theme (system + manual localStorage), Mobile Burger, Hero Vertical Slider,
 * Pricing Tabs, IntersectionObserver fallback for reveal animations, Form demo handler.
 */
(() => {
  "use strict";

  const root = document.documentElement;
  const THEME_KEY = "glinna-theme";

  // 1. Dark / Light Theme (system default + manual toggle)
  const savedTheme = localStorage.getItem(THEME_KEY);
  if (savedTheme === "dark" || savedTheme === "light") {
    root.setAttribute("data-theme", savedTheme);
  }

  const themeBtn = document.querySelector("[data-theme-toggle]");
  if (themeBtn) {
    themeBtn.addEventListener("click", () => {
      const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
      const current = root.getAttribute("data-theme") || (prefersDark ? "dark" : "light");
      const next = current === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      localStorage.setItem(THEME_KEY, next);
    });
  }

  // 2. Mobile Burger Menu
  const header = document.querySelector("[data-header]");
  const burger = document.querySelector("[data-burger]");
  if (header && burger) {
    burger.addEventListener("click", () => {
      const isOpen = header.classList.toggle("glinna-header--menu-open");
      burger.setAttribute("aria-expanded", String(isOpen));
    });

    header.querySelectorAll(".glinna-header__link").forEach((link) => {
      link.addEventListener("click", () => {
        header.classList.remove("glinna-header--menu-open");
        burger.setAttribute("aria-expanded", "false");
      });
    });
  }

  // 3. Hero Vertical Thumbnail Slider (30s autoplay + arrows, independent from page scroll)
  const slides = Array.from(document.querySelectorAll(".glinna-hero__slide"));
  const thumbs = Array.from(document.querySelectorAll("[data-hero-thumb]"));
  const thumbsWrap = document.querySelector(".glinna-hero__thumbs");
  const prevBtn = document.querySelector("[data-hero-prev]");
  const nextBtn = document.querySelector("[data-hero-next]");
  if (slides.length && thumbs.length) {
    let activeIdx = 0;
    const AUTOPLAY_MS = 30000;

    const setSlide = (idx) => {
      const prevIdx = activeIdx;
      activeIdx = (idx + slides.length) % slides.length;
      if (prevIdx === activeIdx) return;

      slides.forEach((s, i) => {
        s.classList.toggle("glinna-hero__slide--prev", i === prevIdx);
        s.classList.toggle("glinna-hero__slide--active", i === activeIdx);
      });
      thumbs.forEach((t, i) => {
        const isActive = i === activeIdx;
        t.classList.toggle("glinna-hero__thumb--active", isActive);
        if (isActive && thumbsWrap) {
          const targetTop = t.offsetTop - thumbsWrap.clientHeight / 2 + t.clientHeight / 2;
          thumbsWrap.scrollTo({ top: Math.max(0, targetTop), behavior: "smooth" });
        }
      });
    };

    const resetTimer = () => {
      window.clearInterval(timer);
      timer = window.setInterval(() => setSlide(activeIdx + 1), AUTOPLAY_MS);
    };

    thumbs.forEach((thumb) => {
      thumb.addEventListener("click", () => {
        const idx = Number(thumb.getAttribute("data-hero-thumb"));
        if (!Number.isNaN(idx)) {
          setSlide(idx);
          resetTimer();
        }
      });
    });

    if (prevBtn) {
      prevBtn.addEventListener("click", () => {
        setSlide(activeIdx - 1);
        resetTimer();
      });
    }

    if (nextBtn) {
      nextBtn.addEventListener("click", () => {
        setSlide(activeIdx + 1);
        resetTimer();
      });
    }

    let timer = window.setInterval(() => setSlide(activeIdx + 1), AUTOPLAY_MS);
    const heroEl = document.querySelector(".glinna-hero");
    if (heroEl) {
      heroEl.addEventListener("mouseenter", () => window.clearInterval(timer));
      heroEl.addEventListener("mouseleave", resetTimer);
    }
  }

  // 4. Pricing Tabs
  const tabsRoot = document.querySelector("[data-tabs]");
  if (tabsRoot) {
    const buttons = Array.from(tabsRoot.querySelectorAll("[data-tab-btn]"));
    const panels = Array.from(tabsRoot.querySelectorAll("[data-tab-panel]"));

    buttons.forEach((btn) => {
      btn.addEventListener("click", () => {
        const target = btn.getAttribute("data-tab-btn");
        buttons.forEach((b) => {
          const isActive = b === btn;
          b.classList.toggle("glinna-tabs__btn--active", isActive);
          b.setAttribute("aria-selected", String(isActive));
        });
        panels.forEach((p) => {
          p.classList.toggle("glinna-tabs__panel--active", p.getAttribute("data-tab-panel") === target);
        });
      });
    });
  }

  // 5. Fallback IntersectionObserver for browsers without CSS animation-timeline: view()
  if (!CSS.supports("animation-timeline: view()")) {
    const revealEls = document.querySelectorAll(".glinna-reveal");
    if (revealEls.length && "IntersectionObserver" in window) {
      const observer = new IntersectionObserver(
        (entries) => {
          entries.forEach((entry) => {
            if (entry.isIntersecting) {
              entry.target.classList.add("glinna-reveal--visible");
              observer.unobserve(entry.target);
            }
          });
        },
        { threshold: 0.15 }
      );
      revealEls.forEach((el) => observer.observe(el));
    }
  }

  // 6. Interactive Territory Map Pin Selection (numeric-ready: "1".."15" + legacy slugs)
  const mapPins = Array.from(document.querySelectorAll("[data-map-cabin]"));
  const cabinSelect = document.getElementById("cabin-select");
  if (mapPins.length && cabinSelect) {
    const normalizePin = (raw) => String(raw || "").replace(/^(pin-cabin-|domek-)/i, "").trim();

    const syncPins = (selectedVal) => {
      const norm = normalizePin(selectedVal);
      mapPins.forEach((pin) => {
        pin.classList.toggle(
          "glinna-territory-map__pin--selected",
          normalizePin(pin.getAttribute("data-map-cabin")) === norm
        );
      });
    };

    mapPins.forEach((pin) => {
      pin.addEventListener("click", () => {
        const val = pin.getAttribute("data-map-cabin");
        if (!val) return;
        const norm = normalizePin(val);
        const matchOpt = Array.from(cabinSelect.options).find((opt) => {
          const optPin = opt.getAttribute("data-map-pin");
          return (
            opt.value === val ||
            normalizePin(optPin) === norm ||
            normalizePin(opt.value) === norm
          );
        });
        if (matchOpt) {
          cabinSelect.value = matchOpt.value;
        }
        syncPins(norm);
      });
    });

    cabinSelect.addEventListener("change", () => {
      const opt = cabinSelect.selectedOptions[0];
      const pinKey = (opt && opt.getAttribute("data-map-pin")) || cabinSelect.value;
      syncPins(pinKey);
    });
  }

  // 7. Raw Frontend Form Demo Feedback (replaced by Django POST in Phase 2+)
  document.querySelectorAll("[data-booking-form], [data-auth-form]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      const status = form.querySelector("[data-form-status]");
      if (status) {
        status.textContent = "Podgląd frontendu: formularz gotowy do podpięcia pod backend Django.";
      }
    });
  });

  // 7. Unified Error Page (dynamic user-friendly messages, zero technical details)
  const errorPage = document.querySelector("[data-error-page]");
  if (errorPage) {
    const ERROR_MAP = {
      "400": { title: "Nieprawidłowe zapytanie", desc: "Wygląda na to, że link lub formularz zawiera niepoprawne dane. Spróbuj ponownie." },
      "401": { title: "Wymagane logowanie", desc: "Aby przejść dalej, zaloguj się na swoje konto gościa." },
      "403": { title: "Brak dostępu do tej strefy", desc: "Ta część strony jest zarezerwowana. Zaloguj się lub wróć na stronę główną." },
      "404": { title: "Zgubiłeś szlak w Puszczy Bukowej", desc: "Strona, której szukasz, nie istnieje lub została przeniesiona." },
      "405": { title: "Ta akcja nie jest dostępna", desc: "Użyto nieprawidłowego sposobu wywołania tej strony. Wróć na stronę główną." },
      "408": { title: "Przekroczono czas oczekiwania", desc: "Połączenie trwało zbyt długo. Odśwież stronę i spróbuj ponownie." },
      "409": { title: "Wybrany termin jest już zajęty", desc: "Ktoś właśnie zarezerwował ten domek. Wybierz inny termin lub domek na mapie." },
      "410": { title: "Ta oferta nie jest już dostępna", desc: "Strona lub oferta została trwale usunięta. Sprawdź aktualną ofertę na stronie głównej." },
      "413": { title: "Plik jest zbyt duży", desc: "Przesyłany plik przekracza dozwolony rozmiar. Wybierz mniejszy plik." },
      "415": { title: "Nieobsługiwany format pliku", desc: "Użyj standardowego formatu pliku (np. JPG, PNG, WebP)." },
      "422": { title: "Nie udało się przetworzyć danych", desc: "Sprawdź poprawność wprowadzonych informacji w formularzu." },
      "429": { title: "Zbyt wiele zapytań w krótkim czasie", desc: "Prosimy o chwilę cierpliwości. Odczekaj moment i spróbuj ponownie." },
      "500": { title: "Chwilowy problem z działaniem strony", desc: "Przepraszamy za niedogodności. Już nad tym pracujemy — spróbuj za kilka minut." },
      "502": { title: "Chwilowy problem z połączeniem", desc: "Serwer nie odpowiedział na czas. Odśwież stronę za kilka chwil." },
      "503": { title: "Strona jest chwilowo niedostępna", desc: "Trwają krótkie prace konserwacyjne. Zapraszamy ponownie za kilka minut." },
      "504": { title: "Zbyt długi czas odpowiedzi", desc: "Serwer potrzebował zbyt wiele czasu na odpowiedź. Spróbuj ponownie za chwilę." }
    };

    const params = new URLSearchParams(window.location.search);
    const rawCode = params.get("code") || "404";
    const safeCode = Object.prototype.hasOwnProperty.call(ERROR_MAP, rawCode) ? rawCode : "404";
    const info = ERROR_MAP[safeCode];

    const codeEl = errorPage.querySelector("[data-error-code]");
    const titleEl = errorPage.querySelector("[data-error-title]");
    const descEl = errorPage.querySelector("[data-error-desc]");
    if (codeEl) codeEl.textContent = safeCode;
    if (titleEl) titleEl.textContent = info.title;
    if (descEl) descEl.textContent = info.desc;
    document.title = `${safeCode} — ${info.title} | Glinna`;
  }
  // 8. Password visibility toggle (eye on/off)
  document.querySelectorAll("[data-pass-toggle]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const wrap = btn.closest(".glinna-form__pass-wrap");
      const input = wrap ? wrap.querySelector("input") : null;
      if (!input) return;
      const isHidden = input.type === "password";
      input.type = isHidden ? "text" : "password";
      btn.setAttribute("aria-pressed", String(isHidden));
    });
  });
  // 9. Dismissible popup toast banners
  document.querySelectorAll("[data-toast-close]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const toast = btn.closest("[data-toast]");
      if (toast) toast.remove();
    });
  });
  // 9. Auto-dismiss toast banners after 10 seconds
  document.querySelectorAll("[data-toasts] .glinna-toasts__item").forEach((toast) => {
    window.setTimeout(() => {
      toast.remove();
    }, 10000);
  });

  // 10. Custom Confirmation Modal for destructive actions (GDPR delete, cancel reservation)
  const modal = document.querySelector("[data-confirm-modal]");
  if (modal) {
    const titleEl = modal.querySelector("[data-confirm-title]");
    const textEl = modal.querySelector("[data-confirm-text]");
    const okBtn = modal.querySelector("[data-confirm-ok]");
    let pendingForm = null;

    const closeModal = () => {
      modal.hidden = true;
      pendingForm = null;
    };

    modal.querySelectorAll("[data-confirm-cancel]").forEach((el) => {
      el.addEventListener("click", closeModal);
    });

    if (okBtn) {
      okBtn.addEventListener("click", () => {
        if (pendingForm) {
          const formToSubmit = pendingForm;
          pendingForm = null;
          modal.hidden = true;
          formToSubmit.submit();
        }
      });
    }

    document.querySelectorAll("form[data-confirm-message]").forEach((form) => {
      form.addEventListener("submit", (event) => {
        event.preventDefault();
        pendingForm = form;
        if (titleEl) titleEl.textContent = form.getAttribute("data-confirm-title") || "Potwierdź działanie";
        if (textEl) textEl.textContent = form.getAttribute("data-confirm-message") || "";
        modal.hidden = false;
      });
    });
  }
  // 11. Language Switcher (submits Django /i18n/setlang/ form cleanly)
  document.querySelectorAll("[data-lang-select]").forEach((sel) => {
    sel.addEventListener("change", () => {
      const form = sel.closest("form");
      if (form) form.submit();
    });
  });

  // 12. Booking date auto-sync: selecting check-in sets check-out min & default value
  document.querySelectorAll('input[name="check_in"]').forEach((checkInEl) => {
    const form = checkInEl.closest("form");
    const checkOutEl = form ? form.querySelector('input[name="check_out"]') : null;
    if (!checkOutEl) return;
    const syncDates = () => {
      if (!checkInEl.value) return;
      checkOutEl.min = checkInEl.value;
      if (!checkOutEl.value || checkOutEl.value < checkInEl.value) {
        checkOutEl.value = checkInEl.value;
      }
    };
    checkInEl.addEventListener("change", syncDates);
    checkInEl.addEventListener("input", syncDates);
  });
})();
