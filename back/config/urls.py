"""Root URL configuration for Glinna przy Puszczy Bukowej."""

from __future__ import annotations

from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("i18n/", include("django.conf.urls.i18n")),
    path("backstage/", admin.site.urls),
]

urlpatterns += i18n_patterns(
    path("", include("catalog.urls")),
    path("", include("accounts.urls")),
    path("", include("reservations.urls")),
    prefix_default_language=False,
)

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

handler400 = "config.errors.custom_400"
handler403 = "config.errors.custom_403"
handler404 = "config.errors.custom_404"
handler500 = "config.errors.custom_500"
