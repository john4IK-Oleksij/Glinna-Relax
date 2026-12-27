"""Unified user-friendly error handlers & middleware for all HTTP 4xx/5xx errors."""

from __future__ import annotations

from collections.abc import Callable

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

ERROR_MESSAGES: dict[int, tuple[str, str]] = {
    400: (
        "Nieprawidłowe zapytanie",
        "Wygląda na to, że link lub formularz zawiera niepoprawne dane. Spróbuj ponownie.",
    ),
    401: (
        "Wymagane logowanie",
        "Aby przejść dalej, zaloguj się na swoje konto gościa.",
    ),
    403: (
        "Brak dostępu do tej strefy",
        "Ta część strony jest zarezerwowana. Zaloguj się lub wróć na stronę główną.",
    ),
    404: (
        "Zgubiłeś szlak w Puszczy Bukowej",
        "Strona, której szukasz, nie istnieje lub została przeniesiona.",
    ),
    405: (
        "Ta akcja nie jest dostępna",
        "Użyto nieprawidłowego sposobu wywołania tej strony. Wróć na stronę główną.",
    ),
    408: (
        "Przekroczono czas oczekiwania",
        "Połączenie trwało zbyt długo. Odśwież stronę i spróbuj ponownie.",
    ),
    409: (
        "Wybrany termin jest już zajęty",
        "Ktoś właśnie zarezerwował ten domek. Wybierz inny termin lub domek na mapie.",
    ),
    410: (
        "Ta oferta nie jest już dostępna",
        "Strona lub oferta została trwale usunięta. Sprawdź aktualną ofertę na stronie głównej.",
    ),
    413: (
        "Plik jest zbyt duży",
        "Przesyłany plik przekracza dozwolony rozmiar. Wybierz mniejszy plik i spróbuj ponownie.",
    ),
    415: (
        "Nieobsługiwany format pliku",
        "Ten format pliku nie jest obsługiwany. Użyj standardowego formatu (np. JPG, PNG, WebP).",
    ),
    422: (
        "Nie udało się przetworzyć danych",
        "Sprawdź poprawność wprowadzonych informacji w formularzu i spróbuj ponownie.",
    ),
    429: (
        "Zbyt wiele zapytań w krótkim czasie",
        "Prosimy o chwilę cierpliwości. Odczekaj moment i spróbuj ponownie.",
    ),
    500: (
        "Chwilowy problem z działaniem strony",
        "Przepraszamy za niedogodności. Już nad tym pracujemy — spróbuj ponownie za chwilę.",
    ),
    502: (
        "Chwilowy problem z połączeniem",
        "Serwer nie odpowiedział na czas. Odśwież stronę za kilka chwil.",
    ),
    503: (
        "Strona jest chwilowo niedostępna",
        "Trwają krótkie prace konserwacyjne. Zapraszamy ponownie za kilka minut.",
    ),
    504: (
        "Zbyt długi czas odpowiedzi",
        "Serwer potrzebował zbyt wiele czasu na odpowiedź. Spróbuj ponownie za chwilę.",
    ),
}

FALLBACK_ERROR = (
    "Wystąpił nieoczekiwany problem",
    "Przepraszamy za utrudnienia. Wróć na stronę główną i spróbuj ponownie.",
)

SKIP_PREFIXES = ("/api/", "/payments/stripe/webhook/", "/backstage/")


def render_error_page(request: HttpRequest, status_code: int) -> HttpResponse:
    title, desc = ERROR_MESSAGES.get(status_code, FALLBACK_ERROR)
    response = render(
        request,
        "error.html",
        {"error_code": status_code, "error_title": title, "error_desc": desc},
        status=status_code,
    )
    response["X-Glinna-Error-Rendered"] = "1"
    return response


def custom_400(request: HttpRequest, exception: Exception | None = None) -> HttpResponse:
    return render_error_page(request, 400)


def custom_403(request: HttpRequest, exception: Exception | None = None) -> HttpResponse:
    return render_error_page(request, 403)


def custom_404(request: HttpRequest, exception: Exception | None = None) -> HttpResponse:
    return render_error_page(request, 404)


def custom_500(request: HttpRequest) -> HttpResponse:
    return render_error_page(request, 500)


def custom_csrf_failure(request: HttpRequest, reason: str = "") -> HttpResponse:
    """User-friendly CSRF failure page (never leaks technical reason string)."""
    return render_error_page(request, 403)


class UnifiedErrorMiddleware:
    """Renders branded error.html for all HTML 4xx/5xx responses (401, 405, 429, 503, etc.)."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        response = self.get_response(request)
        if (
            response.status_code >= 400
            and not response.get("X-Glinna-Error-Rendered")
            and not request.path.startswith(SKIP_PREFIXES)
            and "application/json" not in response.get("Content-Type", "")
        ):
            return render_error_page(request, response.status_code)
        return response
